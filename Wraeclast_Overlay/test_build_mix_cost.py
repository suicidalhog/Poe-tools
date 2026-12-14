import unittest,xml.etree.ElementTree as ET
import build_mix as bm,build_mix_cost as c,market_comparables as mc
from test_build_mix import fixture
import test_market_comparables as fm

class Costs(unittest.TestCase):
    def setUp(self):
        root=ET.fromstring(fixture());root.find('./Items/Item[@id="4"]').text=fm.RAW;self.raw=ET.tostring(root,encoding='unicode');self.rows=bm.generate(self.raw,[o['id'] for o in bm.inspect(self.raw)],True);self.snap=mc.parse_snapshot(fm.fixture(),'PoE 2','Test',fm.NOW)
    def go(self,**kw):return c.estimate(**(dict(raw=self.raw,rows=self.rows,snapshot=self.snap,game='PoE 2',league='Test',confirmed=True,now=fm.NOW)|kw))
    def test_incremental_and_missing(self):
        r=self.go()['rows'];self.assertEqual(len(r),8);self.assertEqual(r[0]['subtotal'],'0');self.assertTrue(r[0]['complete']);self.assertEqual(r[-1]['subtotal'],'3');self.assertFalse(r[-1]['complete']);self.assertEqual(r[-1]['unknown'][0][0],'Weapon 1');self.assertIn('NÃO é custo total',c.report(self.go()))
    def test_ring_only(self):
        idx=next(i for i,r in enumerate(self.rows) if len(r['mix_edits'])==1 and r['mix_edits'][0]['target']=='Ring 1');r=self.go()['rows'][idx];self.assertTrue(r['complete']);self.assertEqual(r['subtotal'],'3')
    def test_gem_only(self):
        idx=next(i for i,r in enumerate(self.rows) if len(r['mix_edits'])==1 and r['mix_edits'][0]['kind']=='gem');self.assertEqual(self.go()['rows'][idx]['subtotal'],'0');self.assertIn('Sem gemas',c.report(self.go()))
    def test_invalid_scope(self):
        for kw in ({'league':'Other'},{'game':'PoE 1'},{'now':fm.NOW+3600},{'confirmed':False}):
            with self.assertRaises(ValueError):self.go(**kw)
    def test_tamper(self):
        for rows in ([dict(self.rows[0],base_hash='bad')],[dict(self.rows[0],raw_pob=self.rows[1]['raw_pob'])],[self.rows[0]]*2):
            with self.assertRaises(ValueError):self.go(rows=rows)
    def test_missing_price(self):
        d=fm.fixture();d['offers'].pop();r=self.go(snapshot=mc.parse_snapshot(d,'PoE 2','Test',fm.NOW))['rows'][-1];self.assertEqual(r['subtotal'],'0');self.assertFalse(r['complete']);self.assertEqual(len(r['unknown']),2)
