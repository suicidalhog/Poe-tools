import unittest
from resource_planner import plan
from resource_planner_ui import EXAMPLE

class Resources(unittest.TestCase):
    def test_example(self):
        r=plan(**EXAMPLE,confirmed=True);self.assertEqual(r['net_now'],8);self.assertEqual(r['remaining']['Tribute atual'],10);self.assertEqual(r['reserved'],['Reservar B'])
    def test_consent(self):self.assertRaises(ValueError,plan,**EXAMPLE)
    def test_exclusions(self):
        rows=[dict(name='A',group='a',costs={'x':1},net_value=4),dict(name='B',group='a',costs={'x':1},net_value=5),dict(name='C',costs={'y':2},net_value=7)]
        self.assertEqual(plan({'x':2,'y':1},rows,True)['selected'],['B'])
    def test_required_negative(self):
        self.assertEqual(plan({'x':1},[dict(name='a',required=True,costs={'x':1},net_value=-2)],True)['net_now'],-2)
    def test_infeasible(self):self.assertRaises(ValueError,plan,{'x':1},[dict(name='a',required=True,costs={'x':2},net_value=1)],True)
    def test_reserve_no_value(self):self.assertRaises(ValueError,plan,{'x':1},[dict(name='a',kind='reserve',required=True,costs={},net_value=2)],True)
    def test_bad_resource(self):self.assertRaises(ValueError,plan,{'x':1},[dict(name='a',costs={'y':2},net_value=1)],True)
    def test_nonfinite(self):self.assertRaises(ValueError,plan,{'x':1},[dict(name='a',costs={},net_value='NaN')],True)
    def test_multidimensional(self):
        opts=[dict(name='A',costs={'a':2,'b':2},net_value=9),dict(name='B',costs={'a':2},net_value=6),dict(name='C',costs={'b':2},net_value=6)]
        self.assertEqual(plan({'a':2,'b':2},opts,True)['selected'],['B','C'])
