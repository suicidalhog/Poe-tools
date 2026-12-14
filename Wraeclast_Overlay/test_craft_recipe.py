import unittest,threading
from fractions import Fraction as F
from craft_recipe import solve,SearchLimit,economics
from test_craft_pool import mod

class Recipes(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={k:mod('prefix' if k in 'ac' else 'suffix',k,100) for k in 'abcd'}
    def go(self,**kw):
        args=dict(bases=self.b,mods=self.m,base='B',ilvl=70,existing=['a','b'],required=['c'],forbidden=['b'],protected=['a'],actions=['remove','add'],costs={'remove':2,'add':3,'replace':4},budget=5,game='PoE 2',confirmed=True)
        return solve(**(args|kw))
    def test_remove_add(self):
        p=self.go();self.assertEqual(p.probability,F(1,6));self.assertEqual(p.protected_loss,F(1,2));self.assertEqual(p.expected_spend,F(7,2));self.assertEqual(p.max_spend,5)
    def test_chaos(self):
        p=self.go(actions=['replace']);self.assertEqual(p.probability,F(1,6));self.assertEqual(p.protected_loss,F(1,2));self.assertEqual(p.expected_spend,4)
    def test_remove_only(self):
        p=self.go(required=[],actions=['remove']);self.assertEqual(p.probability,F(1,2))
    def test_budget(self):
        p=self.go(budget=2);self.assertEqual(p.probability,0);self.assertEqual(p.expected_spend,2);self.assertEqual(p.max_spend,2)
    def test_no_action_needed(self):
        p=self.go(required=['a'],forbidden=[]);self.assertEqual(p.probability,1);self.assertEqual(p.expected_spend,0)
    def test_full(self):
        self.m.update(e=mod('prefix','e'),f=mod('suffix','f'))
        p=self.go(existing=list('abcdef'),required=[],forbidden=['b'],actions=['remove']);self.assertEqual(p.probability,F(1,6))
        p=self.go(existing=list('abcdef'),required=[],forbidden=['b'],actions=['add']);self.assertEqual(p.expected_spend,0)
    def test_game(self):
        with self.assertRaises(ValueError):self.go(game='PoE 1',actions=['replace'])
    def test_invalid(self):
        for kw in ({'confirmed':False},{'protected':['c']},{'required':['z']},{'forbidden':['a']},{'costs':{}},{'required':['b']},{'existing':['a','a']}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.go(**kw)
    def test_limit(self):
        with self.assertRaises(SearchLimit):self.go(max_states=1)
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
    def test_dynamic(self):
        self.m['a']['adds_tags']=['x'];self.m['c']['generation_weights']=[{'tag':'x','weight':200}]
        self.assertEqual(self.go().probability,F(1,4))
    def test_protected_no_recovery(self):
        p=self.go(actions=['replace','replace'],required=['c'],forbidden=[]);self.assertGreaterEqual(p.protected_loss,F(1,2))
    def test_total_mass(self):
        p=self.go(actions=['remove','add','replace','add'],budget=20)
        self.assertEqual(sum(r[3] for r in p.outcomes),1)

    def test_economics(self):
        p=self.go();e=economics(p,10,30,8,1)
        self.assertEqual(e['profit'],F(-16,3));self.assertEqual(e['risk'],F(5,6));self.assertEqual(e['capital'],15)
    def test_economics_no_action(self):
        p=self.go(required=['a'],forbidden=[]);e=economics(p,10,30,8,1);self.assertEqual(e['profit'],0);self.assertEqual(e['risk'],0)
