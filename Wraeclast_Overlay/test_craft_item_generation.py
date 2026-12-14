import unittest,threading,xml.etree.ElementTree as ET,tempfile,zipfile
from pathlib import Path
import craft_item_generation as g
import build_variants as bv
import intelligence as bi
from craft_sequence import SearchLimit
from test_craft_goal_import import rule
import test_craft_target as fixtures
from test_build_mix import fixture


def reference():return fixture().replace('Old Wand','Rarity: Rare\nOld Bow\nB\nImplicits: 0\n1 increased x')

class Generation(unittest.TestCase):
    def setUp(self):
        t=fixtures.TargetTests();t.setUp();self.b,self.m=t.b,t.m;self.raw=reference();self.rules=[rule(['x'],'{0} increased x'),rule(['y'],'{0} y',['+#'])]
    def go(self,**kw):return g.generate(**(dict(raw=self.raw,slot='Weapon 1',bases=self.b,mods=self.m,base='B',ilvl=70,goals=[('x',1),('y',1)],rules=self.rules,digest='a'*64,confirmed=True)|kw))
    def test_minimum_and_no_saved_stats(self):
        r=self.go();self.assertEqual(len(r['rows']),3);self.assertEqual(len(r['accepted']),2);self.assertIn('2 increased x',r['accepted'][1]['text']);self.assertIn('+1 y',r['accepted'][0]['text']);self.assertTrue(r['rows'][0]['is_baseline']);self.assertEqual(bv.fingerprint(self.raw),r['rows'][0]['fingerprint']);self.assertFalse(any(bi.snapshot(v['raw_pob'])['stats'] for v in r['rows']))
    def test_reference_and_other_sets(self):
        r=self.go();a=ET.fromstring(self.raw);b=ET.fromstring(r['rows'][1]['raw_pob']);self.assertEqual(ET.tostring(a.find('./Items/ItemSet[@id="2"]')),ET.tostring(b.find('./Items/ItemSet[@id="2"]')));self.assertEqual(a.find('./Items/Item[@id="1"]').text,b.find('./Items/Item[@id="1"]').text);self.assertNotEqual(b.find('./Items/ItemSet[@id="1"]/Slot').get('itemId'),'1');self.assertEqual(ET.tostring(a.find('Tree')),ET.tostring(b.find('Tree')))
    def test_reject_unsupported(self):
        for rules in (self.rules[:1],[self.rules[0],rule(['y'],'{0} y',['+#'],handlers=[['negate']])],[self.rules[0],rule(['y'],'{0} y',['+#'],conds=[{'min':5}])]):
            r=self.go(rules=rules);self.assertFalse(r['rows']);self.assertEqual(len(r['rejected']),2)
    def test_reverse_collision(self):
        r=self.go(rules=self.rules+[rule(['unrelated'],'{0} increased x')]);self.assertFalse(r['rows']);self.assertIn('ambígua',r['rejected'][0][1])
    def test_forward_ambiguity(self):
        self.assertFalse(self.go(rules=self.rules+[rule(['x'],'{0} extra x')])['rows'])
    def test_hybrid_translation(self):
        self.m['x2']['stats'].append(dict(id='y',min=1,max=2));r=self.go(rules=[*self.rules,rule(['x','y'],'Adds {0} to {1}')]);self.assertEqual(len(r['accepted']),1);self.assertEqual(len(r['rejected']),1)
        r=self.go(goals=[('x',2),('y',1)],rules=[rule(['x','y'],'Adds {0} to {1}')]);self.assertIn('Adds 2 to 1',r['accepted'][0]['text'])
    def test_duplicate_stats(self):
        self.m['y']['stats'].append(dict(id='x',min=1,max=1));r=self.go(goals=[('x',2),('y',1)]);self.assertFalse(r['rows']);self.assertIn('repetidos',r['rejected'][0][1])
    def test_reject_scope(self):
        for kw in ({'confirmed':False},{'base':'C'},{'slot':'Ring 1'},{'raw':self.raw.replace('Implicits: 0','Implicits: 1\n+1 y')},{'raw':self.raw+'x'},{'digest':'bad'}):
            with self.assertRaises((ValueError,ET.ParseError)):self.go(**kw)
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
    def test_export_library(self):
        r=self.go();self.assertEqual(len(bv.library({},'PoE 2','Test',r['rows'])),2)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'batch.zip';bv.export_batch(p,'PoE 2','Test',r['rows']);self.assertIsNone(zipfile.ZipFile(p).testzip())
    def test_no_implicit_catalog(self):
        self.b['B']['implicits']=['a']
        with self.assertRaises(ValueError):self.go()
    def test_no_zero_roll(self):
        self.m['y']['stats'].append(dict(id='unrelated',min=0,max=3));self.assertFalse(self.go()['rows'])
