import unittest,threading,itertools
from fractions import Fraction as F
from craft_adaptive import solve, SearchLimit, report, sensitivity
from craft_recipe import solve as fixed
from test_craft_pool import mod
class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.args=dict(bases={'B':dict(name='Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')},mods={k:mod('prefix' if k in 'ac' else 'suffix',k,100) for k in 'abcd'},base='B',ilvl=70,existing=['a','b'],required=['c'],forbidden=['b'],protected=['a'],actions=['remove','add','replace'],costs={'remove':2,'add':3,'replace':4},budget=8,game='PoE 2',confirmed=True,horizon=3)
    def go(self,**kw):return solve(**(self.args|kw))
    def test_exact_and_dominates_fixed(self):
        p=self.go();self.assertEqual(sum(r[3] for r in p.recipe.outcomes),1)
        f=fixed(**({k:v for k,v in self.args.items() if k!='horizon'}|{'actions':['remove','add']}))
        self.assertGreaterEqual(p.recipe.probability,f.probability);self.assertLessEqual(p.recipe.max_spend,8)
    def test_stop_on_success(self):
        p=self.go(required=['a'],forbidden=[]);self.assertEqual(p.first,'stop');self.assertEqual(p.recipe.probability,1);self.assertEqual(p.recipe.expected_spend,0)
    def test_stop_no_budget(self):
        p=self.go(budget=0);self.assertEqual(p.first,'stop');self.assertEqual(p.recipe.probability,0)
    def test_profit_can_stop(self):
        p=self.go(objective='profit',resale=[100,1,1,1]);self.assertEqual(p.first,'stop');self.assertEqual(p.recipe.expected_spend,0)
    def test_profit_can_act(self):
        p=self.go(objective='profit',resale=[10,1000,8,1]);self.assertNotEqual(p.first,'stop');self.assertGreater(p.recipe.probability,0);self.assertIn('Lucro incremental',report(p,'Chaos',[10,1000,8,1]))
    def test_protected_replace(self):
        p=self.go(actions=['replace'],horizon=1);self.assertEqual(p.recipe.protected_loss,F(1,2));self.assertEqual(p.recipe.probability,F(1,6))
    def test_add_only(self):
        p=self.go(actions=['add'],forbidden=[],horizon=1);self.assertEqual(p.recipe.probability,F(1,2));self.assertEqual(p.first,'add')
    def test_cancel_limits(self):
        e=threading.Event();e.set()
        for kw in ({'cancel':e},{'max_states':1},{'max_edges':1}):
            with self.assertRaises(SearchLimit):self.go(**kw)
    def test_invalid(self):
        for kw in ({'confirmed':False},{'game':'PoE 1'},{'objective':'profit'},{'protected':['c']},{'horizon':5},{'costs':{}}):
            with self.assertRaises(ValueError):self.go(**kw)
    def test_no_renormalizing(self):
        self.args['mods']={'a':mod('prefix','a',0),'b':mod('suffix','b',0),'c':mod('prefix','c',0)}
        p=self.go(actions=['replace']);self.assertEqual(p.first,'stop');self.assertEqual(p.recipe.probability,0)

    def test_strict_adaptive_improvement(self):
        p=self.go();kw={k:v for k,v in self.args.items() if k!='horizon'}
        all_fixed=[fixed(**(kw|{'actions':a})).probability for n in range(1,4) for a in itertools.product(self.args['actions'],repeat=n)]
        self.assertEqual(p.recipe.probability,F(7,24));self.assertEqual(max(all_fixed),F(1,4));self.assertGreater(p.recipe.probability,max(all_fixed))
    def test_sensitivity(self):
        p=self.go(actions=['replace'],horizon=1);rows=sensitivity(p,[10,30,8,1]);self.assertEqual(rows[1][1],F(-35,6));self.assertLess(rows[0][1],rows[2][1]);self.assertGreaterEqual(rows[0][2],rows[2][2])
    def test_stop_sensitivity(self):
        p=self.go(budget=0);self.assertEqual(sensitivity(p,[10,20,3,0]),((-20,0,0),(0,0,0),(20,0,0)))
