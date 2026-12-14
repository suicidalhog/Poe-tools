import unittest,xml.etree.ElementTree as ET
import build_external as be,build_variants as bv,intelligence as bi
import test_build_mix as fx
from engine import pob_load


def donor(raw=None):
    r=ET.fromstring(raw or fx.fixture());r.find('./Items/Item[@id="1"]').text='Imported Wand';r.find('./Items/Item[@id="3"]').text='Imported Ring';g=r.find('./Skills/SkillSet/Skill/Gem');g.set('nameSpec','Imported Gem');g.set('gemId','GemX');r.find('./Skills/SkillSet/Skill/Gem[2]').set('gemId','SupportX');r.find('Config').set('donor','true');return ET.tostring(r,encoding='unicode')

class External(unittest.TestCase):
    def setUp(self):self.raw=fx.fixture();self.donor=donor(self.raw)
    def go(self,ids=None):return be.generate(self.raw,self.donor,ids or [x['id'] for x in be.inspect(self.raw,self.donor)],True)
    def test_components(self):
        opts=be.inspect(self.raw,self.donor);self.assertEqual(len(opts),3);rows=self.go();self.assertEqual(len(rows),8);self.assertEqual(bv.fingerprint(self.raw),rows[0]['fingerprint']);r=rows[-1];self.assertEqual(pob_load(r['raw_pob'])['slots'],{'Weapon 1':'Imported Wand','Ring 1':'Imported Ring'});self.assertIn('Imported Gem',pob_load(r['raw_pob'])['groups'][0]);self.assertTrue(all(not bi.snapshot(x['raw_pob'])['stats'] for x in rows))
    def test_new_ids_and_context(self):
        r=ET.fromstring(self.go()[-1]['raw_pob']);old=ET.fromstring(self.raw);ids=[e.get('id') for e in r.findall('./Items/Item')];self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),6);self.assertEqual(ET.tostring(r.find('Config')),ET.tostring(old.find('Config')));self.assertEqual(ET.tostring(r.find('Tree')),ET.tostring(old.find('Tree')));self.assertEqual(ET.tostring(r.find('./Items/ItemSet[@id="2"]')),ET.tostring(old.find('./Items/ItemSet[@id="2"]')))
    def test_different_class_patch(self):
        for key in ('className','ascendClassName'):
            r=ET.fromstring(self.donor);r.find('Build').set(key,'Other')
            with self.assertRaises(ValueError):be.inspect(self.raw,ET.tostring(r,encoding='unicode'))
        r=ET.fromstring(self.donor);r.find('./Tree/Spec').set('treeVersion','999')
        with self.assertRaises(ValueError):be.inspect(self.raw,ET.tostring(r,encoding='unicode'))
    def test_no_hidden_metadata(self):
        r=ET.fromstring(self.donor);r.find('./Items/Item[@id="1"]').set('extra','1');r.find('./Skills/SkillSet/Skill/Gem').set('unknownRef','2');opts=be.inspect(self.raw,ET.tostring(r,encoding='unicode'));self.assertEqual([o['target'] for o in opts],['Ring 1'])
    def test_slot_context(self):
        r=ET.fromstring(self.donor);r.find('./Items/ItemSet/Slot').set('active','false');self.assertFalse(any(o['target']=='Weapon 1' for o in be.inspect(self.raw,ET.tostring(r,encoding='unicode'))))
    def test_confirmation_and_duplicate(self):
        for ids,conf in ((['001'],False),(['001','001'],True),(['999'],True),([],True)):
            with self.assertRaises(ValueError):be.generate(self.raw,self.donor,ids,conf)
    def test_library_provenance(self):
        rows=self.go();p=bv.library({},'PoE 2','Test',rows);self.assertEqual(len(p),7);self.assertTrue(all(x['experimental_origin']['mix_edits'][0]['source'].startswith('PoB externo ') for x in p.values()))
    def test_no_diff(self):
        self.assertFalse(be.inspect(self.raw,self.raw))
