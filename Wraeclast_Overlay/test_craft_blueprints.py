import unittest,threading
import craft_blueprints as cb
from craft_sequence import SearchLimit
import test_craft_target as ft

class Blueprints(unittest.TestCase):
    def setUp(self):
        t=ft.TargetTests();t.setUp();self.b,self.m=t.b,t.m
    def go(self,**kw):return cb.design(**(dict(bases=self.b,mods=self.m,base='B',ilvl=70,goals=[('x',1),('y',1)],confirmed=True)|kw))
    def test_alternative_tiers(self):
        r=self.go();self.assertEqual(r['count'],2);self.assertEqual({frozenset(d['order']) for d in r['designs']},{frozenset(('x','y')),frozenset(('x2','y'))});self.assertIn('Não cole',cb.report(r))
    def test_minimum_roll_not_max(self):
        self.assertEqual(self.go(goals=[('x',2)])['designs'][0]['order'],('x2',))
        with self.assertRaises(ValueError):self.go(ilvl=40,goals=[('x',2)])
    def test_hybrid_irredundant(self):
        self.m['x2']['stats'].append(dict(id='y',min=1,max=2));r=self.go();self.assertEqual(r['count'],2);self.assertEqual(r['designs'][0]['order'],('x2',))
    def test_group_conflict(self):
        self.m['y']['groups']=['x'];self.assertFalse(self.go()['designs'])
    def test_sequential_weight(self):
        self.m['x']['adds_tags']=['disable_y'];self.m['x2']['adds_tags']=['disable_y'];self.m['y']['generation_weights']=[dict(tag='disable_y',weight=0)]
        r=self.go();self.assertEqual(r['count'],2);self.assertTrue(all(d['order'][0]=='y' for d in r['designs']))
        self.m['y']['adds_tags']=['disable_x'];self.m['x']['generation_weights']=[dict(tag='disable_x',weight=0)];self.m['x2']['generation_weights']=[dict(tag='disable_x',weight=0)];self.assertEqual(self.go()['count'],0)
    def test_confirmation_cancel(self):
        with self.assertRaises(ValueError):self.go(confirmed=False)
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
    def test_cap_and_missing(self):
        for k in range(20):self.m[str(k)]=self.m['x'].copy()
        with self.assertRaises(ValueError):self.go()
        with self.assertRaises(ValueError):self.go(base='missing')
