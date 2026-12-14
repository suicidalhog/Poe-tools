import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import market_history as mh

NOW=1_800_000_000

def row(name='Chaos Orb',price=1,stamp=NOW-100,**kw):return dict(name=name,price=price,unit='chaos',category='Currency',fetched=stamp,**kw)

class MarketHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=mh.History(Path(self.tmp.name)/'history.sqlite3')
    def add(self,rows,game='PoE 2',league='Test',ident='test',source='source'):
        return self.db.record(game,league,ident,source,rows,NOW)
    def latest(self,**kw):return self.db.latest('PoE 2','Test',**kw)
    def test_dedup_and_origin(self):
        self.assertEqual(self.add([row()]),(1,0));self.assertEqual(self.add([row()]),(0,0));self.add([row(price=2,stamp=NOW-50)])
        r=self.latest()[0];self.assertEqual(r['price'],2);self.assertEqual([x['stamp'] for x in self.db.points('PoE 2','Test',r['id'])],[NOW-50,NOW-100])
    def test_scope_source_variants(self):
        for game,league,ident,source in [('PoE 1','Test','test','source'),('PoE 2','Other','other','source'),('PoE 2','Test','test','source'),('PoE 2','Test','test','other'),('PoE 2','Test','other','source')]:self.add([row()],game,league,ident,source)
        self.assertEqual(len(self.latest()),3);self.assertEqual(len(self.db.latest('PoE 1','Test')),1)
        self.add([row('Unique',base='A',variant='v1',corrupted=False),row('Unique',base='A',variant='v2',corrupted=True)])
        self.assertEqual(len(self.latest(query='Unique')),2)
    def test_invalid_and_ambiguous(self):
        self.assertEqual(self.add([row(price=float('nan')),row(stamp=NOW+1),row(stamp=NOW-mh.RETENTION-1),row(),row(price=4)]),(0,4));self.assertFalse(self.latest())
    def test_watch_threshold_and_stale(self):
        self.add([row(price=2)]);sid=self.latest()[0]['id'];self.db.watch('PoE 2','Test',sid,'below',2)
        r=self.latest(watch_only=True)[0];self.assertEqual(mh.alert(r,NOW),'Limite atingido');self.assertEqual(mh.alert(r,NOW+4000),'Sem cotação recente')
        with self.assertRaises(ValueError):self.db.watch('PoE 1','Test',sid,'above',1)
        self.db.unwatch('PoE 1','Test',sid);self.assertTrue(self.latest(watch_only=True));self.db.unwatch('PoE 2','Test',sid);self.assertFalse(self.latest(watch_only=True))
    def test_conversion(self):
        self.add([row(),row('Divine Orb',200)]);a,b=self.latest();self.assertEqual(mh.convert_snapshot(b,a,2,NOW),400)
        for key,value in [('stamp',NOW-101),('source','other'),('ident','other'),('unit','divine'),('game','PoE 1'),('category','Essences')]:
            with self.subTest(key=key),self.assertRaises(ValueError):mh.convert_snapshot(b,{**a,key:value},2,NOW)
        with self.assertRaises(ValueError):mh.convert_snapshot(a,b,1,NOW+4000)
    def test_retention_cap_and_watch_survival(self):
        self.add([row()]);sid=self.latest()[0]['id'];self.db.watch('PoE 2','Test',sid,'favorite',None)
        with patch.object(mh,'MAX_ROWS',2):self.add([row('X',stamp=NOW-20),row('Y',stamp=NOW-10)])
        self.assertEqual(len(self.latest()),3);self.assertIsNone(self.latest(watch_only=True)[0]['stamp']);self.assertEqual(len(self.db.points('PoE 2','Test',sid)),0)
    def test_scope_filter_and_injection(self):
        self.add([row('A'),row("B' OR 1=1 --")]);self.assertEqual(len(self.latest(query="' OR 1=1 --")),1);self.assertEqual(self.latest(category='Essences'),[])
    def test_no_source_secret(self):
        self.assertEqual(mh.source_id('https://example.org/'),mh.source_id('https://example.org'));self.assertNotIn('example',mh.source_id('https://example.org'))
