import unittest,xml.etree.ElementTree as ET,tempfile,zipfile,json
import build_mix as bm,build_variants as bv,intelligence as bi
from engine import pob_load
import test_build_variants as fixtures
import test_batch_engine as engine_fixture
import batch_engine


def fixture():
    r=ET.fromstring(fixtures.fixture());items=r.find('Items');ET.SubElement(items,'Item',id='3').text='Old Ring';ET.SubElement(items,'Item',id='4').text='New Ring'
    for i,s in enumerate(items.findall('ItemSet')):ET.SubElement(s,'Slot',name='Ring 1',itemId=str(3+i))
    for i,s in enumerate(r.findall('./Skills/SkillSet')):
        group=s.find('Skill');group.set('slot','Weapon 1');ET.SubElement(group,'Gem',nameSpec=['Support A','Support B'][i]);g=ET.SubElement(s,'Skill',slot='Helmet');ET.SubElement(g,'Gem',nameSpec='Aura')
    return ET.tostring(r,encoding='unicode')


class Mix(unittest.TestCase):
    def rows(self,raw=None,**kwargs):
        raw=raw or fixture();return bm.generate(raw,[x['id'] for x in bm.inspect(raw)],True,**kwargs)
    def test_three_independent_components(self):
        raw=fixture();rows=self.rows(raw);self.assertEqual(len(rows),8);self.assertEqual(len({r['fingerprint'] for r in rows}),8);self.assertTrue(rows[0]['is_baseline']);self.assertFalse(any(bi.snapshot(r['raw_pob'])['stats'] for r in rows))
        self.assertEqual(pob_load(rows[-1]['raw_pob'])['slots'],{'Weapon 1':'New Wand','Ring 1':'New Ring'});self.assertEqual(pob_load(rows[-1]['raw_pob'])['groups'],['Frostbolt + Support B','Aura']);self.assertEqual(bi.snapshot(raw)['stats']['FullDPS'],100)
        self.assertEqual(bv.fingerprint(raw),rows[0]['fingerprint'])
    def test_isolated_slot(self):
        raw=fixture();opt=next(x for x in bm.inspect(raw) if x['target']=='Ring 1');r=bm.generate(raw,[opt['id']],True)[1];self.assertEqual(pob_load(r['raw_pob'])['slots'],{'Weapon 1':'Old Wand','Ring 1':'New Ring'});self.assertEqual(pob_load(raw)['groups'],pob_load(r['raw_pob'])['groups'])
    def test_donor_sets_preserved(self):
        raw=fixture();r=ET.fromstring(self.rows(raw)[-1]['raw_pob']);old=ET.fromstring(raw);self.assertEqual(ET.tostring(r.find('./Items/ItemSet[@id="2"]')),ET.tostring(old.find('./Items/ItemSet[@id="2"]')));self.assertEqual(r.find('Items').get('activeItemSet'),'1');self.assertEqual(r.find('Skills').get('activeSkillSet'),'1');self.assertEqual(ET.tostring(r.find('Tree')),ET.tostring(old.find('Tree')))
    def test_context_filters(self):
        raw=fixture().replace('itemId="4"','itemId="4" active="false"').replace('<Skill slot="Weapon 1"><Gem nameSpec="Frostbolt"','<Skill slot="Gloves"><Gem nameSpec="Frostbolt"');self.assertEqual([x['target'] for x in bm.inspect(raw)],['Weapon 1'])
    def test_unequal_group_sizes(self):
        raw=fixture().replace('<Gem nameSpec="Support B" />','');self.assertFalse(any(x['kind']=='gem' for x in bm.inspect(raw)))
    def test_invalid(self):
        raw=fixture();opts=bm.inspect(raw);ident=opts[0]['id']
        for ids,confirm in (([ident],False),([],True),(['999'],True),([ident,ident],True)):
            with self.assertRaises(ValueError):bm.generate(raw,ids,confirm)
    def test_limit(self):
        r=ET.fromstring(fixture());items=r.find('Items');ET.SubElement(items,'Item',id='5').text='Third Wand';ET.SubElement(items,'Item',id='6').text='Third Ring';s=ET.SubElement(items,'ItemSet',id='3');ET.SubElement(s,'Slot',name='Weapon 1',itemId='5');ET.SubElement(s,'Slot',name='Ring 1',itemId='6')
        with self.assertRaises(ValueError):self.rows(ET.tostring(r,encoding='unicode'))
    def test_alternatives_mutually_exclusive(self):
        r=ET.fromstring(fixtures.fixture());items=r.find('Items');ET.SubElement(items,'Item',id='3').text='Third Wand';s=ET.SubElement(items,'ItemSet',id='3');ET.SubElement(s,'Slot',name='Weapon 1',itemId='3');raw=ET.tostring(r,encoding='unicode');opts=[o['id'] for o in bm.inspect(raw) if o['kind']=='item'];rows=bm.generate(raw,opts,True);self.assertEqual(len(rows),3);self.assertEqual([pob_load(x['raw_pob'])['slots']['Weapon 1'] for x in rows],['Old Wand','New Wand','Third Wand'])
    def test_library_excludes_baseline(self):
        rows=self.rows();p=bv.library({},'PoE 2','Test',rows);self.assertEqual(len(p),7);self.assertTrue(all(x['experimental_origin']['mix_edits'] for x in p.values()));self.assertEqual(len(bv.library({},'PoE 2','Test',[rows[0]])),0)
    def test_no_baseline(self):self.assertEqual(len(self.rows(include_baseline=False)),7)
    def test_cli_deltas(self):
        rows=self.rows();run,_=engine_fixture.Batch().fake();batch=batch_engine.evaluate('PoE 2',rows,run,True);d=bm.deltas(batch,rows);self.assertEqual(len(d),7);self.assertTrue(all(a>0 and b==0 for a,b in d.values()));self.assertEqual(bm.deltas(dict(batch,complete=False),rows),{})
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            from pathlib import Path
            p=Path(d)/'batch.zip';bv.export_batch(p,'PoE 2','Test',self.rows());
            with zipfile.ZipFile(p) as z:self.assertIsNone(z.testzip());r=json.loads(z.read('manifest.json'))['candidates'];self.assertTrue(r[0]['is_baseline']);self.assertEqual(len(r[-1]['mix_edits']),3)
