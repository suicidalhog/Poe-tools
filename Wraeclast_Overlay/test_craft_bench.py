import unittest
from fractions import Fraction as F
from test_craft_pool import mod
from craft_target import compare
from craft_adaptive import solve,report

class Bench(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Bow',item_class='Bow',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={k:mod('prefix' if k in 'ac' else 'suffix',k,100) for k in 'abcd'}
        self.m['bench']=mod('suffix','bench',0);self.m['bench'].update(domain='crafted',stats=[{'id':'target','min':10,'max':12}],adds_tags=[])
        self.spec={'mod':'bench','price':2,'confirmed':True}
        self.args=dict(bases=self.b,mods=self.m,base='B',ilvl=70,existing=['a'],required=['bench'],forbidden=[],protected=[],actions=[],costs={},budget=8,game='PoE 1',confirmed=True,horizon=2,bench=self.spec)
    def go(self,**kw):return solve(**(self.args|kw))
    def test_terminal(self):
        p=self.go();self.assertEqual(p.first,'bench');self.assertEqual(p.recipe.probability,1);self.assertEqual(p.recipe.expected_spend,2);self.assertEqual(len(p.decisions),1);self.assertIn('Bancada',report(p,'Chaos'))
    def test_budget(self):self.assertEqual(self.go(budget=1).recipe.probability,0)
    def test_conflict(self):
        self.m['bench']['groups']=['a'];self.assertEqual(self.go().recipe.probability,0)
    def test_game(self):self.assertRaises(ValueError,self.go,game='PoE 2')
    def test_unsupported(self):
        self.assertRaises(ValueError,self.go,bench=self.spec|{'confirmed':False});self.m['bench']['adds_tags']=['x'];self.assertRaises(ValueError,self.go)
    def test_goal_integration(self):
        r,_,issues=compare(self.b,self.m,[dict(base='B',ilvl=70,existing=['a'],price=1,bench=self.spec)],[('target',10)],{},5,game='PoE 1',confirmed=True,horizon=1);self.assertFalse(issues);self.assertEqual(r[0].chance,1);self.assertEqual(r[0].attempt,3)
    def test_roll_minimum(self):
        r,_,issues=compare(self.b,self.m,[dict(base='B',ilvl=70,existing=['a'],price=1,bench=self.spec)],[('target',11)],{},5,game='PoE 1',confirmed=True,horizon=1);self.assertFalse(r);self.assertTrue(issues)
    def test_adaptive(self):
        p=self.go(required=['c','bench'],actions=['add'],costs={'add':1});self.assertEqual(p.first,'add');self.assertEqual(p.recipe.probability,F(1,3));self.assertTrue(any(r[-1]=='bench' for r in p.decisions))
