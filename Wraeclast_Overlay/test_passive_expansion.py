import unittest,xml.etree.ElementTree as ET
import passive_expansion as pe,build_variants as bv
from test_tree_budget_037 import tree_fixture


def rules(raw):
    d=pe.draft(raw,'PoE 2','Test');d.update(source='Synthetic graph',root='9',nodes=['9','10','11','12','13','14','15','16'],edges=[['9','10'],['10','11'],['11','12'],['12','13'],['11','14'],['14','15']],targets=['13','15','16'],additional_points=4);return d

class PassiveTests(unittest.TestCase):
    def setUp(self):self.raw=tree_fixture();self.doc=rules(self.raw)
    def go(self,confirmed=True):return pe.generate(self.raw,self.doc,'PoE 2','Test',confirmed)
    def test_individual_and_joint(self):
        rows,m=self.go();self.assertEqual(len(rows),4);self.assertEqual(m['excluded_single_targets'],['16']);self.assertEqual(bv.fingerprint(self.raw),rows[0]['fingerprint'])
        self.assertEqual(ET.fromstring(rows[-1]['raw_pob']).find('./Tree/Spec').get('nodes'),'10,11,12,13,14,15');self.assertIsNone(ET.fromstring(rows[-1]['raw_pob']).find('./Build/PlayerStat'))
    def test_budget(self):
        self.doc['additional_points']=2;rows,m=self.go();self.assertEqual(len(rows),3);self.assertTrue(all(len(ET.fromstring(r['raw_pob']).find('./Tree/Spec').get('nodes').split(','))<=4 for r in rows))
    def test_shortcut(self):
        self.doc['edges'].append(['10','13']);self.doc['additional_points']=1;rows,m=self.go();self.assertEqual(len(rows),2);self.assertEqual(ET.fromstring(rows[1]['raw_pob']).find('./Tree/Spec').get('nodes'),'10,11,13')
    def test_disconnected_reference(self):
        self.doc['edges'].remove(['9','10']);self.assertRaises(ValueError,self.go)
    def test_invalid_edge(self):
        self.doc['edges'].append(['10','11']);self.assertRaises(ValueError,self.go)
    def test_scope(self):
        self.doc['league']='Other';self.assertRaises(ValueError,self.go)
    def test_confirm(self):self.assertRaises(ValueError,self.go,False)
    def test_complex_spec_rejected(self):
        raw=self.raw.replace('nodes="10,11"','nodes="10,11" masteryEffects="{1,2}"');self.assertRaises(ValueError,pe.draft,raw,'PoE 2','Test')
    def test_library(self):
        rows,_=self.go();self.assertEqual(len(bv.library({},'PoE 2','Test',rows)),3)
    def test_root_not_added(self):
        rows,_=self.go();self.assertTrue(all('9' not in ET.fromstring(r['raw_pob']).find('./Tree/Spec').get('nodes').split(',') for r in rows))
