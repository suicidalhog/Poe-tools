import unittest, threading
from fractions import Fraction as F
from craft_sequence import solve, SearchLimit, money
from test_craft_pool import mod

class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={'a':mod('prefix','a',100),'b':mod('suffix','b',100),'c':mod('prefix','c',100),'d':mod('suffix','d',100)}
    def plan(self,targets=('a','b'),existing=(),**kwargs):
        return solve(self.b,self.m,'B',70,existing,targets,**({'game':'PoE 2','action_cost':'2','budget':'4'}|kwargs))
    def test_two_targets_without_replacement(self):
        p=self.plan();self.assertEqual(p.probability,F(1,6));self.assertEqual(p.success[2],F(1,6))
        self.assertEqual(sum(p.success)+sum(p.failure),1)
    def test_any_early_stop(self):
        p=self.plan(mode='any');self.assertEqual(p.probability,F(5,6));self.assertEqual(p.expected_actions,F(3,2));self.assertEqual(p.expected_spend,3)
    def test_budget_caps(self):
        p=self.plan(mode='any',budget='2');self.assertEqual(p.probability,F(1,2));self.assertEqual(p.maximum_spend,2)
    def test_impossible_with_budget(self):
        p=self.plan(budget='2');self.assertEqual(p.probability,0);self.assertEqual(p.expected_spend,0)
    def test_conflicting_targets(self):
        self.m['b']['groups']=['a'];p=self.plan();self.assertEqual(p.probability,0);self.assertEqual(p.expected_actions,0)
    def test_group_block_after_bad_roll(self):
        self.m['c']['groups']=['a'];p=self.plan(targets=('a',),steps=3,budget=6)
        self.assertEqual(p.probability,F(1,2));self.assertEqual(p.expected_actions,F(5,3))
    def test_dynamic_weights(self):
        self.m['a']['adds_tags']=['flag'];self.m['b']['generation_weights']=[{'tag':'flag','weight':200}]
        p=self.plan();self.assertEqual(p.probability,F(5,24))
    def test_initial_target_already_satisfied(self):
        p=self.plan(targets=('a',),existing=('a',));self.assertEqual(p.probability,1);self.assertEqual(p.expected_spend,0)
    def test_slot_cap(self):
        self.m['e']=mod('prefix','e');self.m['f']=mod('prefix','f')
        p=self.plan(targets=('a','c'),existing=('e','f'));self.assertEqual(p.probability,0)
    def test_invalid_target(self):
        with self.assertRaises(ValueError):self.plan(targets=('missing',))
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.plan(cancel=e)
    def test_state_limit(self):
        with self.assertRaises(SearchLimit):self.plan(mode='any',max_states=1)
    def test_exact_decimal(self):
        p=self.plan(mode='any',action_cost='0,1',budget='0.3',steps=3,trade='0.25')
        self.assertEqual(p.trade,F(1,4));self.assertEqual(p.max_actions,3)
        self.assertLessEqual(p.maximum_spend,F(3,10))
        for x in ('NaN','Infinity','-1','1e-1000000',True):
            with self.assertRaises(ValueError):money(x)
    def test_catalog_error_not_zero_chance(self):
        self.m['c']['spawn_weights']=[{'tag':'ring','weight':-1}]
        with self.assertRaises(ValueError):self.plan()
    def test_no_budget(self):
        p=self.plan(mode='any',budget=0);self.assertEqual(p.probability,0);self.assertEqual(p.expected_spend,0)

if __name__=='__main__':unittest.main()
