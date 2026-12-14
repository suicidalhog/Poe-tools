import unittest,xml.etree.ElementTree as ET,copy,tempfile,zipfile,json
from pathlib import Path
import build_composition as bc,build_variants as bv,build_mix as bm
import gem_planner as gp,passive_expansion as pe,craft_item_generation as cg
import test_craft_target as ct
from test_craft_goal_import import rule
from test_gem_planner import fixture,rules as gr
from test_passive_expansion import rules as tr
from engine import active_set


def reference():
    return fixture().replace('Old Wand','Rarity: Rare\nOld Bow\nB\nImplicits: 0\n1 increased x').replace('<Tree><Spec treeVersion="0_5" /></Tree>','<Tree activeSpec="1"><Spec treeVersion="0_5" classId="1" ascendClassId="2" nodes="10,11"/></Tree>')


def crafted(raw):
    t=ct.TargetTests();t.setUp()
    return cg.generate(raw=raw,slot='Weapon 1',bases=t.b,mods=t.m,base='B',ilvl=70,goals=[('x',1),('y',1)],rules=[rule(['x'],'{0} increased x'),rule(['y'],'{0} y',['+#'])],digest='a'*64,confirmed=True)['rows']

class Composition(unittest.TestCase):
    def setUp(self):
        self.raw=reference();self.items=crafted(self.raw);self.gems=gp.generate(self.raw,gr(self.raw),'PoE 2','Test',True)[0];self.trees=pe.generate(self.raw,tr(self.raw),'PoE 2','Test',True)[0]
        self.selected=[bc.collect(self.raw,r)[k][0] for r,k in zip((self.items,self.gems,self.trees),('equipment','support','tree'))]
    def test_factorial(self):
        rows=bc.compose(self.raw,self.selected,True);self.assertEqual(len(rows),8);self.assertEqual([len(r['composition_components']) for r in rows],[0,1,1,1,2,2,2,3]);self.assertEqual(rows[0]['fingerprint'],bv.fingerprint(self.raw));self.assertEqual(len({r['fingerprint'] for r in rows}),8)
        r=ET.fromstring(rows[-1]['raw_pob']);self.assertIsNone(r.find('./Build/PlayerStat'));self.assertEqual(r.find('./Tree/Spec').get('nodes'),ET.fromstring(self.trees[1]['raw_pob']).find('./Tree/Spec').get('nodes'));self.assertEqual(bm._gems(r.find('./Skills/SkillSet/Skill')),bm._gems(ET.fromstring(self.gems[1]['raw_pob']).find('./Skills/SkillSet/Skill')));iid=r.find('./Items/ItemSet/Slot').get('itemId');self.assertIn('Wraeclast Experimental',r.find(f'./Items/Item[@id="{iid}"]').text)
    def test_two_dimensions(self):self.assertEqual(len(bc.compose(self.raw,self.selected[1:],True)),4)
    def test_existing_item(self):self.assertEqual(len(bc.compose(self.raw,[bc.ordinary_items(self.raw)[0],self.selected[1]],True)),4)
    def test_no_confirmation_or_same_dimension(self):
        for opts,confirmed in [(self.selected,False),([self.selected[0]],True),([self.selected[0]]*2,True)]:
            with self.assertRaises(ValueError):bc.compose(self.raw,opts,confirmed)
    def test_stale_reference(self):
        with self.assertRaises(ValueError):bc.collect(self.raw.replace('Old Ring','Altered Ring'),self.items)
        with self.assertRaises(ValueError):bc.compose(self.raw.replace('Old Ring','Altered Ring'),self.selected,True)
    def test_collateral_change(self):
        rows=copy.deepcopy(self.items);r=rows[1];r['raw_pob']=r['raw_pob'].replace('Old Ring','Changed Ring');r['fingerprint']=bv.fingerprint(r['raw_pob'])
        with self.assertRaises(ValueError):bc.collect(self.raw,rows)
    def test_changed_component(self):
        selected=copy.deepcopy(self.selected);selected[0]['payload']+='\n+1 z'
        with self.assertRaises(ValueError):bc.compose(self.raw,selected,True)
    def test_not_recollect_multi(self):
        rows=bc.compose(self.raw,self.selected,True);r=bc.collect(self.raw,[rows[-1]]);self.assertFalse(any(r.values()))
    def test_library_export(self):
        rows=bc.compose(self.raw,self.selected,True);p=bv.library({},'PoE 2','Test',rows);self.assertEqual(len(p),7);self.assertTrue(any(len(x['experimental_origin']['composition_components'])==3 for x in p.values()))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'lot.zip';bv.export_batch(path,'PoE 2','Test',rows)
            with zipfile.ZipFile(path) as z:self.assertIsNone(z.testzip());self.assertEqual(len(json.loads(z.read('manifest.json'))['candidates'][-1]['composition_components']),3)
    def test_untouched_donor_sets(self):
        r=ET.fromstring(bc.compose(self.raw,self.selected,True)[-1]['raw_pob']);a=ET.fromstring(self.raw)
        for path in ('./Items/ItemSet[@id="2"]','./Skills/SkillSet[@id="2"]','./Config'):
            self.assertEqual(ET.tostring(r.find(path)),ET.tostring(a.find(path)))

    def test_interaction_report(self):
        import batch_engine
        from test_batch_engine import Batch
        rows=bc.compose(self.raw,self.selected,True);run,_=Batch().fake();batch=batch_engine.evaluate('PoE 2',rows,run,True);report=bc.interaction_report(rows,batch);self.assertIn('equipment + support + tree',report);self.assertIn('p.p.',report)
        for bad in (dict(batch,complete=False),dict(batch,results=batch['results'][:-1])):
            with self.assertRaises(ValueError):bc.interaction_report(rows,bad)
    def test_exact_interaction(self):
        rows=bc.compose(self.raw,self.selected[:2],True);batch=dict(complete=True,status='CLI_JSON_ONLY_NOT_SEMANTICALLY_VERIFIED',results=[dict(fingerprint=r['fingerprint'],dps=d,ehp=100) for r,d in zip(rows,[100,120,130,160])]);self.assertIn('DPS +10.00 p.p. | EHP +0.00 p.p.',bc.interaction_report(rows,batch))
