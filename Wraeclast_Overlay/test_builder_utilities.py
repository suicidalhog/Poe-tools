import unittest
from fractions import Fraction
from builder_utilities import reservation_plan,chromatic_plan,simplified_reservation

class BuilderUtilities(unittest.TestCase):
    def test_reserve_optimal(self):
        r=reservation_plan('PoE 2','Spirit',100,10,[{'name':'A','cost':40,'priority':3,'required':True},{'name':'B','cost':30,'priority':2},{'name':'C','cost':30,'priority':1}]);self.assertEqual(r['selected'],['A','B']);self.assertEqual(r['free'],30);self.assertFalse(r['all_fit'])
    def test_required_infeasible(self):
        self.assertFalse(reservation_plan('PoE 1','Mana',100,30,[{'name':'A','cost':80,'required':True}])['feasible'])
    def test_knapsack_not_greedy(self):
        r=reservation_plan('PoE 1','Mana',10,0,[{'name':'A','cost':6,'priority':7},{'name':'B','cost':5,'priority':6},{'name':'C','cost':5,'priority':6}]);self.assertEqual(r['selected'],['B','C'])
    def test_invalid(self):
        for row in ([{'name':'A','cost':True}],[{'name':'A','cost':1},{'name':'a','cost':2}]):
            with self.assertRaises(ValueError):reservation_plan('PoE 1','Mana',100,0,row)
        with self.assertRaises(ValueError):reservation_plan('PoE 1','Spirit',100,0,[])
    def test_formula(self):
        self.assertEqual(simplified_reservation(50,25),Fraction(40))
        with self.assertRaises(ValueError):simplified_reservation(50,-100)
    def test_rgb(self):
        r=chromatic_plan('PoE 1',[1,1,0],['0.5','0.5',0],[{'name':'free','forced':[0,0,0],'cost':1}])[0];self.assertEqual(r['probability'],0.5);self.assertEqual(r['expected_cost'],2);self.assertEqual(r['attempts_90'],4)
    def test_forced(self):
        r=chromatic_plan('PoE 1',[2,0,0],[1,0,0],[{'name':'wrong','forced':[0,1,0],'cost':1},{'name':'sure','forced':[2,0,0],'cost':5}]);self.assertEqual(r[0]['attempts_90'],1);self.assertIsNone(r[1]['expected_cost'])
    def test_rgb_invalid(self):
        for game,p in [('PoE 2',[1,0,0]),('PoE 1',[0.2,0.2,0.5])]:
            with self.assertRaises(ValueError):chromatic_plan(game,[1,0,0],p,[{'name':'x','forced':[0,0,0],'cost':1}])
