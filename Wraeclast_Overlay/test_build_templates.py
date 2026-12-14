import unittest,copy,xml.etree.ElementTree as ET
import build_templates as bt,build_variants as bv,build_mix as bm,intelligence as bi
from test_build_mix import fixture
from engine import pob_load

class Templates(unittest.TestCase):
    def setUp(self):
        root=ET.fromstring(fixture());root.find('Tree').set('activeSpec','1');ET.SubElement(root.find('Tree'),'Spec',treeVersion='0_5',title='Alternate',nodes='123');self.raw=ET.tostring(root,encoding='unicode');self.doc=bt.draft(self.raw,'PoE 2','Test')
    def go(self,doc=None,raw=None,confirmed=True):return bt.generate(raw or self.raw,doc or self.doc,'PoE 2','Test',confirmed)
    def test_named_recipes_and_tree(self):
        self.doc['recipes']=[{'name':'A','options':['001','003'],'tree':'2'},{'name':'B','options':['002'],'tree':None}];rows=self.go();self.assertEqual(len(rows),3);self.assertTrue(rows[0]['is_baseline']);self.assertEqual(rows[1]['tree_spec'],'2');self.assertEqual(rows[1]['template_name'],'A');self.assertEqual(len(rows[1]['mix_edits']),2);self.assertTrue(all(not bi.snapshot(r['raw_pob'])['stats'] for r in rows));self.assertEqual(bi.snapshot(self.raw)['stats']['FullDPS'],100);self.assertEqual(len(bv.library({},'PoE 2','Test',rows)),2)
    def test_scope_and_confirm(self):
        for key,val in [('league','Other'),('patch','old'),('source_fingerprint','bad'),('schema_version',True)]:
            with self.subTest(key=key),self.assertRaises(ValueError):self.go(self.doc|{key:val})
        with self.assertRaises(ValueError):self.go(confirmed=False)
        with self.assertRaises(ValueError):self.go(raw=self.raw.replace('Old Wand','Changed Wand'))
    def test_bad_recipe(self):
        for r in [{'name':'A','options':[],'tree':None},{'name':'A','options':['999'],'tree':None},{'name':'A','options':['001','001'],'tree':None},{'name':'A','options':[],'tree':'99'}]:
            with self.subTest(r=r),self.assertRaises(ValueError):self.go(self.doc|{'recipes':[r]})
    def test_duplicate_recipe(self):
        r=self.doc['recipes'][0];self.doc['recipes']=[r,r|{'name':'different'}];self.assertRaises(ValueError,self.go)
    def test_tree_only(self):
        self.doc['recipes']=[{'name':'Tree','options':[],'tree':'2'}];r=self.go()[1];self.assertEqual(r['tree_spec'],'2');self.assertFalse(r['mix_edits']);self.assertFalse(r['is_baseline'])
    def test_conflicting_same_slot(self):
        root=ET.fromstring(self.raw);ip=root.find('Items');ET.SubElement(ip,'Item',id='5').text='Third Wand';s=ET.SubElement(ip,'ItemSet',id='3');ET.SubElement(s,'Slot',name='Weapon 1',itemId='5');raw=ET.tostring(root,encoding='unicode');doc=bt.draft(raw,'PoE 2','Test');doc['recipes'][0]['options']=[o['id'] for o in bm.inspect(raw) if o['target']=='Weapon 1'];self.assertRaises(ValueError,self.go,doc,raw)
