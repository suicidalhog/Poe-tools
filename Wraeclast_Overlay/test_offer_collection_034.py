import json,tempfile,unittest
from pathlib import Path
from test_market_comparables import RAW,NOW,fixture
from test_valuation_recipe import BASE
from test_stash_review import doc,exchange,item
from market_history import History
from offer_session import Session,ready_price
import market_comparables as mc
import stash_review as sr

class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'offers.json';self.s=Session()
        self.d=fixture();self.d['offers'] += [dict(id='b'+str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)]
    def load(self,profile='a',confirmed=True):
        self.path.write_text(json.dumps(self.d));return self.s.import_snapshot(profile,'PoE 2','Test',self.path,confirmed,NOW)
    def get(self,raw=RAW,profile='a',now=NOW):return self.s.get(profile,'PoE 2','Test',raw,now)
    def test_many_items_one_collection(self):
        self.load();self.assertEqual(mc.evaluate(self.get(),RAW,True,NOW)['median'],3);self.assertEqual(mc.evaluate(self.get(BASE),BASE,True,NOW)['median'],1)
    def test_no_consent_and_scope(self):
        with self.assertRaises(ValueError):self.load(confirmed=False)
        self.load()
        for p,g,l in [('b','PoE 2','Test'),('a','PoE 1','Test'),('a','PoE 2','Other')]:
            with self.assertRaises(ValueError):self.s.get(p,g,l,RAW,NOW)
    def test_expired_and_clear(self):
        self.load()
        with self.assertRaises(ValueError):self.get(now=NOW+3600)
        self.load();self.s.clear_import('a','PoE 2','Test')
        with self.assertRaises(ValueError):self.get()
    def test_reject_bad_replacement(self):
        self.load();self.d['observed_at']-=1
        with self.assertRaises(ValueError):self.load()
        self.d['observed_at']=NOW;self.d['offers'].append(self.d['offers'][0])
        with self.assertRaises(ValueError):self.load()
        self.assertEqual(mc.evaluate(self.get(),RAW,True,NOW)['median'],3)
    def test_copy_and_bound(self):
        self.load()['rows'].clear();self.get()['rows'].clear();self.assertEqual(len(self.get()['rows']),10)
        for i in range(5):self.load(str(i))
        self.assertEqual(len(self.s.imports),4)
        with self.assertRaises(ValueError):self.get()
    def test_unknown_not_estimated(self):
        self.load();raw=RAW.replace('+100','+101');self.assertIsNone(mc.evaluate(self.get(raw),raw,True,NOW)['median'])
    def test_latest_no_merging(self):
        self.load();d=fixture();d['observed_at']=NOW;d['offers']=d['offers'][:1];self.s.put('a','PoE 2','Test',RAW,mc.parse_snapshot(d,'PoE 2','Test',NOW),NOW)
        self.assertEqual(mc.evaluate(self.get(),RAW,True,NOW)['count'],1)
        self.d['observed_at']=NOW;self.load();self.assertEqual(mc.evaluate(self.get(),RAW,True,NOW)['count'],1)
    def test_ready_price_compatibility(self):
        s=self.load();q=dict(unit='Divine',oldest=NOW-100,latest=NOW-50)
        self.assertEqual(ready_price(s,RAW,'Divine',True,q,NOW)['median'],3)
        for unit,consent,quote,raw in [('Chaos',True,q,RAW),('Divine',False,q,RAW),('Divine',True,dict(q,oldest=NOW-400),RAW),('Divine',True,q,RAW.replace('+100','+101'))]:
            with self.assertRaises(ValueError):ready_price(s,raw,unit,consent,quote,NOW)
    def test_stash_separate(self):
        s=self.load();db=History(Path(self.tmp.name)/'db.sqlite');db.record('PoE 2','Test','x','exchange',[dict(name='Divine Orb',category='Currency',price=2,unit='Divine',fetched=NOW-10)],NOW)
        r=sr.analyze(db,doc(exchange(),item('b',RAW),item('c',RAW.replace('+100','+101')),league='Test'),'PoE 2','Test',True,now=NOW,offer_snapshot=s)
        self.assertEqual((r['priced'],r['unpriced']),(2,1));self.assertEqual(r['asking_subtotal']['total'],3);self.assertEqual(r['subtotals'][0]['total'],6);self.assertNotIn('total',r)
        self.assertEqual(r['rows'][1]['status'],'ASKING');self.assertIsNone(r['rows'][2]['value'])
    def test_stash_wrong_scope(self):
        s=self.load();db=History(Path(self.tmp.name)/'db.sqlite')
        for bad in (dict(s,league='Other'),dict(s,observed_at=NOW-3601)):
            with self.assertRaises(ValueError):sr.analyze(db,doc(item('b',RAW),league='Test'),'PoE 2','Test',True,now=NOW,offer_snapshot=bad)
if __name__=='__main__':unittest.main()
