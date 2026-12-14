"""Synthetic tree candidates and cost-aware CLI cohort tests."""
import unittest
import xml.etree.ElementTree as ET
import build_variants as v
import batch_engine as b
import intelligence as bi
from test_build_variants import fixture,generate
import test_batch_engine as tb


def tree_fixture():
    return fixture().replace('<Tree><Spec treeVersion="0_5"/></Tree>','<Tree activeSpec="1"><Spec treeVersion="0_5" classId="1" ascendClassId="2" nodes="10,11" title="Attack"/><Spec treeVersion="0_5" classId="1" ascendClassId="2" nodes="10,12" title="Defense"/></Tree>')


class TreeBudget(unittest.TestCase):
    def test_three_dimensions(self):
        raw=tree_fixture();rows=v.generate(raw,['1','2'],['1','2'],True,tree_ids=['1','2'])
        self.assertEqual(len(rows),7);self.assertEqual(len({r['fingerprint'] for r in rows}),7)
        self.assertEqual(sum(r['tree_spec']=='2' for r in rows),4)
        for r in rows:
            self.assertFalse(bi.snapshot(r['raw_pob'])['stats']);self.assertEqual(r['patch'],'0_5')
            self.assertEqual(ET.fromstring(r['raw_pob']).find('Tree').get('activeSpec'),r['tree_spec'])
        self.assertEqual(ET.fromstring(raw).find('Tree').get('activeSpec'),'1')
    def test_tree_only_and_default(self):
        raw=tree_fixture();rows=v.generate(raw,['1'],['1'],True,tree_ids=['2'])
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['tree_spec'],'2')
        self.assertRaises(ValueError,v.generate,raw,['1'],['1'],True)
    def test_patch_and_class(self):
        for raw in (tree_fixture().replace('treeVersion="0_5" classId="1" ascendClassId="2" nodes="10,12"','treeVersion="0_6" classId="1" ascendClassId="2" nodes="10,12"'),tree_fixture().replace('classId="1" ascendClassId="2" nodes="10,12"','classId="3" ascendClassId="2" nodes="10,12"'),tree_fixture().replace('ascendClassId="2" nodes="10,12"','ascendClassId="3" nodes="10,12"')):
            self.assertEqual([x['id'] for x in v.inspect(raw)['trees']],['1'])
            self.assertRaises(ValueError,v.generate,raw,['1'],['1'],True,tree_ids=['2'])
    def test_legacy_conflict(self):
        raw=tree_fixture().replace('nodes="10,11"','id="2" nodes="10,11"')
        self.assertEqual([x['id'] for x in v.inspect(raw)['trees']],['1'])
    def test_max_and_empty(self):
        raw=tree_fixture().replace('</Tree>','<Spec treeVersion="0_5" classId="1" ascendClassId="2"/><Spec treeVersion="0_5" classId="1" ascendClassId="2"/></Tree>')
        self.assertRaises(ValueError,v.generate,raw,['1','2'],['1','2'],True,tree_ids=['1','2','3','4'])
        self.assertRaises(ValueError,v.generate,raw,['1'],['1'],True,tree_ids=[])
    def test_library_tree_origin(self):
        rows=v.generate(tree_fixture(),['1'],['1'],True,tree_ids=['2']);new=v.library({},'PoE 2','Test',rows)
        self.assertEqual(next(iter(new.values()))['experimental_origin']['tree_spec'],'2')
    def test_level_mismatch_before_cli(self):
        rows=generate();r=rows[1];raw=r['raw_pob'].replace('level="80"','level="81"');r.update(raw_pob=raw,hash=bi.snapshot(raw)['hash'],fingerprint=v.fingerprint(raw));run,calls=tb.Batch().fake()
        self.assertRaises(ValueError,b.evaluate,'PoE 2',rows,run,True);self.assertFalse(calls)
    def cohort(self):
        rows=generate();batch=b.evaluate('PoE 2',rows,tb.Batch().fake()[0],True);ids=[r['fingerprint'] for r in rows];return rows,batch,dict(zip(ids,[1,2,2]))
    def test_budget_pareto(self):
        rows,batch,costs=self.cohort();r=b.rank_budget(batch,rows,costs,'Divine',2,True)
        self.assertEqual(len(r['rows']),3);self.assertEqual([x['pareto'] for x in r['rows']],[True,True,False]);self.assertEqual(len(b.rank_budget(batch,rows,costs,'Divine',1,True)['rows']),1)
    def test_budget_incomplete_costs(self):
        rows,batch,costs=self.cohort();costs.pop(next(iter(costs)));self.assertRaises(ValueError,b.rank_budget,batch,rows,costs,'Divine',2,True)
    def test_budget_bad_values(self):
        rows,batch,costs=self.cohort()
        for x in (-1,'nan','',True):
            bad=dict(costs);bad[next(iter(bad))]=x;self.assertRaises(ValueError,b.rank_budget,batch,rows,bad,'Divine',2,True)
        self.assertRaises(ValueError,b.rank_budget,batch,rows,costs,'',2,True)
        self.assertRaises(ValueError,b.rank_budget,batch,rows,costs,'Divine',2)
    def test_budget_partial_and_foreign(self):
        rows,batch,costs=self.cohort();self.assertRaises(ValueError,b.rank_budget,dict(batch,complete=False),rows,costs,'Divine',2,True);self.assertRaises(ValueError,b.rank_budget,batch,rows[:1],costs,'Divine',2,True)
