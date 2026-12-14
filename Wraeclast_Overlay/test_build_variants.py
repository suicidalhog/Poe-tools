import unittest,tempfile,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import build_variants as v, intelligence as bi,build_roulette as br
from test_intelligence import xml
from engine import pob_load

def fixture():
    return xml().replace('</PathOfBuilding>','<Items activeItemSet="1"><Item id="1">Old Wand</Item><Item id="2">New Wand</Item><ItemSet id="1" title="Old"><Slot name="Weapon 1" itemId="1"/></ItemSet><ItemSet id="2" title="New"><Slot name="Weapon 1" itemId="2"/></ItemSet></Items><Skills activeSkillSet="1"><SkillSet id="1" title="Fire"><Skill><Gem nameSpec="Fireball"/></Skill></SkillSet><SkillSet id="2" title="Cold"><Skill><Gem nameSpec="Frostbolt"/></Skill></SkillSet></Skills></PathOfBuilding>')
def generate():return v.generate(fixture(),['1','2'],['1','2'],True)
def returned(row,d,e):
    root=ET.fromstring(row['raw_pob']);b=root.find('Build');ET.SubElement(b,'PlayerStat',stat='FullDPS',value=str(d));ET.SubElement(b,'PlayerStat',stat='TotalEHP',value=str(e));return ET.tostring(root,encoding='unicode')
class Variants(unittest.TestCase):
    def test_inspect(self):self.assertEqual([i['id'] for i in v.inspect(fixture())['items']],['1','2'])
    def test_generate(self):
        rows=generate();self.assertEqual(len(rows),3);self.assertTrue(all(not bi.snapshot(r['raw_pob'])['stats'] for r in rows));self.assertEqual(pob_load(rows[-1]['raw_pob'])['groups'],['Frostbolt']);self.assertEqual(pob_load(rows[-1]['raw_pob'])['slots']['Weapon 1'],'New Wand');self.assertEqual(bi.snapshot(fixture())['stats']['FullDPS'],100)
    def test_confirm(self):self.assertRaises(ValueError,v.generate,fixture(),['1'],['2'])
    def test_no_change(self):self.assertRaises(ValueError,v.generate,fixture(),['1'],['1'],True)
    def test_unknown(self):self.assertRaises(ValueError,v.generate,fixture(),['99'],['1'],True)
    def test_duplicate(self):self.assertRaises(ValueError,v.generate,fixture(),['1','1'],['2'],True)
    def test_ambiguous(self):self.assertRaises(ValueError,v.inspect,fixture().replace('activeItemSet="1"','activeItemSet="9"'))
    def test_dangling(self):self.assertRaises(ValueError,v.generate,fixture().replace('itemId="2"','itemId="9"'),['2'],['1'],True)
    def test_library(self):
        p={};new=v.library(p,'PoE 2','A',generate());self.assertEqual(len(new),3);self.assertFalse(p);self.assertTrue(all(x['experimental_origin']['status']=='EXPERIMENTAL_UNVALIDATED' for x in new.values()));self.assertEqual(len(br.candidates(new,'PoE 2','A')),3);self.assertFalse(br.candidates(new,'PoE 2','A',budget='10'));self.assertFalse(v.library(new,'PoE 2','A',generate()))
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.zip';v.export_batch(p,'PoE 2','A',generate());self.assertRaises(FileExistsError,v.export_batch,p,'PoE 2','A',generate())
            with zipfile.ZipFile(p) as z:self.assertIsNone(z.testzip());self.assertEqual(len(json.loads(z.read('manifest.json'))['candidates']),3)
    def test_returned(self):
        rows=generate();r=v.compare_returned(rows,[returned(rows[0],100,200),returned(rows[1],200,300)],True);self.assertEqual(r['pending'],1);self.assertEqual([x['pareto'] for x in r['results']],[False,True])
    def test_changed(self):
        rows=generate();r=v.compare_returned(rows,[returned(rows[0],100,200).replace('Frostbolt','Changed')],True);self.assertEqual(r['pending'],3);self.assertTrue(r['rejected'])
    def test_conflicting(self):
        rows=generate();r=v.compare_returned(rows,[returned(rows[0],100,200),returned(rows[0],101,200)],True);self.assertEqual(r['pending'],3);self.assertTrue(r['rejected'])
    def test_missing_stats(self):self.assertEqual(v.compare_returned(generate(),[generate()[0]['raw_pob']],True)['pending'],3)
    def test_review(self):self.assertRaises(ValueError,v.compare_returned,generate(),[])
    def test_provenance_activation(self):
        new=v.library({},'PoE 2','A',generate());choice=br.candidates(new,'PoE 2','A')[0];_,p=br.prepare_profile(new,json.dumps(['PoE 2','A','Current']),choice);self.assertEqual(p['experimental_origin']['hash'],choice['id'])
    def test_bad_return(self):self.assertEqual(v.compare_returned(generate(),['not-a-pob'],True)['pending'],3)
