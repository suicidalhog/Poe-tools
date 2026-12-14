import unittest
from fractions import Fraction as F
from craft_adaptive import solve,report
from craft_methods import combined_costs,shopping,allowed
from craft_target import compare
from test_craft_pool import mod

class MethodsTests(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Bow',item_class='Bow',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={k:mod('prefix' if k in 'ac' else 'suffix',k,100) for k in 'abcd'}
        self.args=dict(bases=self.b,mods=self.m,base='B',ilvl=70,existing=['a','b'],required=['c'],forbidden=[],protected=[],actions=['add_prefix'],costs={'add_prefix':3},budget=8,game='PoE 2',confirmed=True,special=True,horizon=1)
    def go(self,**kw):return solve(**(self.args|kw))
    def test_prefix_exalt(self):
        p=self.go();self.assertEqual(p.recipe.probability,1);self.assertEqual(p.recipe.expected_spend,3);self.assertEqual(dict(shopping(p)),{'Exalted Orb':1,'Omen of Sinistral Exaltation':1})
    def test_suffix_exalt(self):
        p=self.go(required=['d'],actions=['add_suffix'],costs={'add_suffix':2});self.assertEqual(p.recipe.probability,1);self.assertEqual(p.first,'add_suffix')
    def test_choose_by_price(self):
        p=self.go(actions=['add','add_prefix'],costs={'add':1,'add_prefix':3});self.assertEqual(p.first,'add_prefix')
        p=self.go(actions=['add','add_prefix'],costs={'add':1,'add_prefix':3},budget=1);self.assertEqual(p.first,'add');self.assertEqual(p.recipe.probability,F(1,2))
    def test_side_annul(self):
        p=self.go(required=['a'],forbidden=['b'],protected=['a'],actions=['remove_suffix'],costs={'remove_suffix':2});self.assertEqual(p.recipe.probability,1);self.assertEqual(p.recipe.protected_loss,0)
    def test_fracture_annul(self):
        p=self.go(required=['a'],forbidden=['b'],fractured=['a'],actions=['remove'],costs={'remove':1});self.assertEqual(p.recipe.probability,1)
    def test_fracture_chaos(self):
        p=self.go(required=['c'],fractured=['a'],actions=['replace'],costs={'replace':1});self.assertEqual(p.recipe.probability,F(1,3))
    def test_fracture_cannot_remove(self):
        p=self.go(required=['c'],forbidden=['a'],fractured=['a'],actions=['remove_prefix'],costs={'remove_prefix':1})
        self.assertEqual(p.first,'stop');self.assertEqual(p.recipe.expected_spend,0)
    def test_gates(self):
        for kw in ({'special':False},{'game':'PoE 1'},{'fractured':['d']},{'fractured':['a','b']}):
            with self.assertRaises(ValueError):self.go(**kw)
    def test_combined_cost(self):
        self.assertEqual(combined_costs({'add':'0.1'},{'add_prefix':'0.2'}),{'add':'0.1','add_prefix':'0.3'})
        with self.assertRaises(ValueError):combined_costs({}, {'add_prefix':1})
    def test_usage_matches_spend(self):
        p=self.go(actions=['add','add_prefix','add_suffix','remove','remove_suffix'],costs={'add':1,'add_prefix':3,'add_suffix':2,'remove':1,'remove_suffix':2},horizon=3,required=['c','d'])
        self.assertEqual(sum(v for _,v in p.usage),sum(i*w for _,i,_,w in p.recipe.outcomes));self.assertIn('Materiais esperados',report(p,'Chaos'))
    def test_compare(self):
        c=[dict(base='B',ilvl=70,existing=['a','b'],price=1,fractured=['a']),dict(base='B',ilvl=70,existing=['a','b'],price=1)]
        rows,_,issues=compare(self.b,self.m,c,[('a',1),('c',1)],{'add_prefix':3},5,game='PoE 2',confirmed=True,special=True,horizon=1)
        self.assertEqual(len(rows),2);self.assertFalse(issues);self.assertTrue(all(r.chance==1 for r in rows));self.assertTrue(any(r.fractured for r in rows))

    def test_magic_preparation(self):
        c=[dict(base='B',ilvl=70,existing=['a'],price=1,preparation=dict(essence='Greater Essence of Example',mod='c',price='2.5'))]
        rows,_,issues=compare(self.b,self.m,c,[('c',1)],{'add':1},5,game='PoE 2',confirmed=True,special=True,horizon=1)
        self.assertFalse(issues);self.assertEqual(rows[0].price,F(7,2));self.assertEqual(rows[0].chance,1);self.assertEqual(rows[0].policy.first,'stop');self.assertEqual(rows[0].preparation[1],'c')
    def test_magic_rejects(self):
        from craft_methods import prepare_magic
        p=dict(essence='Greater Essence of Example',mod='c',price=1)
        for state,prep in [(['a','c'],p),(['a'],p|{'mod':'a'}),(['a'],p|{'essence':'Perfect Essence of Example'}),(['a'],p|{'mod':'unknown'})]:
            with self.assertRaises(ValueError):prepare_magic(self.b,self.m,'B',70,state,prep)
    def test_magic_rejects_special_mod(self):
        from craft_methods import prepare_magic
        self.m['c']['is_essence_only']=True
        with self.assertRaises(ValueError):prepare_magic(self.b,self.m,'B',70,['a'],dict(essence='Essence of Example',mod='c',price=1))

    def test_budget_caps(self):
        from craft_target import compare_caps,cap_report
        c=[dict(base='B',ilvl=70,existing=['a','b'],price=1)]
        rows,front,issues=compare_caps(self.b,self.m,c,[('c',1)],{'add':1,'add_prefix':3},8,game='PoE 2',confirmed=True,special=True,horizon=1)
        self.assertTrue(rows);self.assertTrue(front);self.assertGreaterEqual(len(rows),2)
        self.assertTrue(all(x.max_capital<=cap and ev['expected_spend']<=8 for cap,x,ev in rows))
        self.assertIn('chance acumulada',cap_report(rows,front,issues,'Chaos'))
    def test_caps_cancel(self):
        import threading
        from craft_target import compare_caps
        from craft_sequence import SearchLimit
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):compare_caps(self.b,self.m,[],[('c',1)],{'add':1},8,game='PoE 2',confirmed=True,cancel=e)

    def test_material_reserve_includes_omen_and_orb(self):
        p=self.go(required=['c','d'],actions=['add_prefix','add_suffix'],costs={'add_prefix':3,'add_suffix':2},horizon=2)
        self.assertEqual(p.recipe.probability,1)
        self.assertEqual(dict(p.maximum_materials),{'Exalted Orb':2,'Omen of Sinistral Exaltation':1,'Omen of Dextral Exaltation':1})
        self.assertIn('máximos individuais',report(p,'Divine'))
    def test_material_reserve_branch_bounds(self):
        p=self.go(required=['c','d'],actions=['add','add_prefix','add_suffix','remove','remove_suffix'],costs={'add':1,'add_prefix':3,'add_suffix':2,'remove':1,'remove_suffix':2},horizon=4)
        reserve=dict(p.maximum_materials)
        for name,n in shopping(p):self.assertGreaterEqual(reserve[name],n);self.assertLessEqual(reserve[name],4)
    def test_empty_reserve(self):
        p=self.go(required=['a']);self.assertFalse(p.maximum_materials)
