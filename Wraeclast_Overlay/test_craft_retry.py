import unittest,threading
from fractions import Fraction as F
from craft_recipe import Recipe
from craft_retry import evaluate
from craft_sequence import SearchLimit
class Retry(unittest.TestCase):
    def test_equal_cost(self):
        r=Recipe((('success',1,F(2),F(1,4)),('horizon',1,F(2),F(3,4))),1)
        x=evaluate(r,1,9);self.assertEqual(x['chance'],1-F(3,4)**3);self.assertEqual(x['expected_attempts'],1+F(3,4)+F(3,4)**2);self.assertEqual(x['expected_spend'],3*x['expected_attempts'])
    def test_variable_cost_and_reserve(self):
        r=Recipe((('success',2,F(3),F(1,2)),('horizon',1,F(1),F(1,2))),1)
        x=evaluate(r,1,6);self.assertEqual(x['chance'],F(3,4));self.assertEqual(x['expected_spend'],F(9,2));self.assertEqual(x['reserve'],4)
        self.assertEqual(evaluate(r,1,3)['chance'],0)
    def test_zero_cost_cap(self):
        r=Recipe((('success',1,F(),F(1,2)),('horizon',1,F(),F(1,2))),1);self.assertEqual(evaluate(r,0,0,attempts=3)['chance'],F(7,8))
    def test_cancel(self):
        e=threading.Event();e.set();r=Recipe((('success',1,F(1),F(1)),),1)
        with self.assertRaises(SearchLimit):evaluate(r,0,1,cancel=e)
