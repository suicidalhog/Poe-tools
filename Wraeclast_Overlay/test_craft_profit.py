import unittest
from fractions import Fraction as F
from craft_sequence import Plan,solve
from craft_profit import evaluate,ranking,format_profit
from test_craft_pool import mod

class ProfitTests(unittest.TestCase):
    def plan(self):
        # 1/2 success after one action; 1/4 success and 1/4 failure after two.
        return Plan((F(0),F(1,2),F(1,4)),(F(0),F(0),F(1,4)),F(2),F(4),None,3,2,'any')
    def test_expected_and_risk(self):
        r=evaluate(self.plan(),10,20,5)
        self.assertEqual(r.expected_spend,3)
        self.assertEqual(r.expected_proceeds,F(65,4));self.assertEqual(r.expected_profit,F(13,4))
        self.assertEqual(r.loss_probability,F(1,4));self.assertEqual(r.gain_probability,F(3,4))
        self.assertEqual((r.worst_profit,r.best_profit,r.capital_at_risk),(-9,8,14))
        self.assertEqual(r.break_even_success,F(47,3));self.assertEqual(r.return_on_expected_cost,F(1,4))
    def test_success_can_lose(self):
        r=evaluate(self.plan(),10,13,20)
        self.assertEqual(r.loss_probability,F(1,4));self.assertEqual(r.gain_probability,F(3,4))
    def test_equal_outcome(self):
        r=evaluate(self.plan(),10,12,14)
        self.assertEqual(r.flat_probability,F(3,4));self.assertEqual(r.loss_probability,F(1,4))
    def test_zero_success(self):
        p=Plan((F(0),),(F(1),),F(2),F(4),None,1,0,'all')
        r=evaluate(p,10,100,0);self.assertEqual(r.expected_profit,0);self.assertIsNone(r.break_even_success)
    def test_zero_cost(self):
        p=Plan((F(0),F(1)),(F(0),F(0)),F(0),F(0),None,1,1,'any')
        r=evaluate(p,0,1,0);self.assertIsNone(r.return_on_expected_cost)
        self.assertEqual(r.gain_probability,1)
    def test_already_satisfied_no_fictitious_profit(self):
        p=Plan((F(1),),(F(0),),F(1),F(4),None,1,0,'all')
        r=evaluate(p,10,100,0);self.assertEqual(r.expected_profit,0);self.assertEqual(r.flat_probability,1);self.assertIsNone(r.break_even_success)
    def test_invalid_prices(self):
        for x in ('','NaN','Infinity','-1',None,True):
            with self.assertRaises(ValueError):evaluate(self.plan(),10,20,x)
    def test_invalid_mass(self):
        p=Plan((F(0),F(1,2)),(F(0),F(0)),F(1),F(1),None,1,1,'any')
        with self.assertRaises(ValueError):evaluate(p,1,2,0)
    def test_ranking(self):
        a=evaluate(self.plan(),10,20,5);b=evaluate(self.plan(),10,21,5)
        self.assertEqual([x[0] for x in ranking([(1,a),(2,b)])],[2,1])
        self.assertIn('cenário informado',format_profit(a,'chaos'))
    def test_real_solver_fixture(self):
        b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
        m={'a':mod('prefix','a',100),'b':mod('suffix','b',100)}
        p=solve(b,m,'B',70,(),('a',),game='PoE 2',steps=2,action_cost=1,budget=2)
        r=evaluate(p,10,15,0)
        self.assertEqual(r.expected_profit,F(7,2));self.assertEqual(r.loss_probability,0)
