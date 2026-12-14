import copy,tempfile,unittest
from pathlib import Path
from market_history import History
import stash_review as sr
NOW=1800000000
RAW='Rarity: Rare\nTest Ring\nIron Ring\n--------\nItem Level: 80\n--------\n+80 to maximum Life'
def exchange(id='a',name='Divine Orb',qty=3,category='Currency'):
    return dict(id=id,tab='Currency',kind='exchange',quantity=qty,name=name,category=category)
def item(id='b',raw=RAW):return dict(id=id,tab='Gear',kind='item',quantity=1,item_text=raw)
def doc(*items,league='Standard'):return dict(schema_version=1,game='PoE 2',league=league,source='Fixture',items=list(items))
class Stash(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=History(Path(self.tmp.name)/'h.db')
    def record(self,name='Divine Orb',price=5,stamp=NOW-60,source='fixture',category='Currency',unit='Chaos',league='Standard',game='PoE 2',**extra):
        self.db.record(game,league,'collection',source,[dict(name=name,price=price,fetched=stamp,category=category,unit=unit,**extra)],NOW)
    def analyze(self,d,**kw):return sr.analyze(self.db,d,'PoE 2',d['league'],now=NOW,confirmed=True,**kw)
    def test_partial_total_and_rules(self):
        self.record();r=self.analyze(doc(exchange(),item()),rules={'Vida':70},min_ilvl=70)
        self.assertEqual((r['priced'],r['unpriced'],r['subtotals'][0]['total']),(1,1,15));self.assertIsNone(r['rows'][1]['value']);self.assertIn('Vida',r['rows'][1]['hits'])
    def test_missing_stale_wrong_scope(self):
        self.record(stamp=NOW-3601);self.record(game='PoE 1');self.record(league='Hardcore');r=self.analyze(doc(exchange()));self.assertFalse(r['subtotals']);self.assertIsNone(r['rows'][0]['value'])
    def test_ambiguous_source(self):
        self.record();self.record(source='other',price=8);self.assertEqual(self.analyze(doc(exchange()))['priced'],0);self.assertEqual(self.analyze(doc(exchange()),source='other')['subtotals'][0]['total'],24)
    def test_subtotals_never_mix(self):
        self.record();self.record(name='Orb of Annulment',stamp=NOW-50);self.record(name='Exalted Orb',unit='Divine');r=self.analyze(doc(exchange(),exchange('b','Orb of Annulment'),exchange('c','Exalted Orb')));self.assertEqual(len(r['subtotals']),3);self.assertNotIn('total',r)
    def test_same_collection_aggregates(self):
        self.record();self.record(name='Exalted Orb',price=2);r=self.analyze(doc(exchange(),exchange('b','Exalted Orb',4)));self.assertEqual(len(r['subtotals']),1);self.assertEqual(r['subtotals'][0]['total'],23)
    def test_material_and_variant(self):
        self.record(name='Example Essence',category='Essences');self.record(name='Divine Orb',variant='special');r=self.analyze(doc(exchange(),exchange('b','Example Essence',2,'Essences')));self.assertEqual(r['priced'],1);self.assertEqual(r['subtotals'][0]['total'],10)
    def test_duplicate_scope_invalid(self):
        for d in [doc(exchange(),exchange()),doc(exchange(qty=True)),doc(exchange(qty=0)),doc(exchange(category='UniqueAccessories')),doc(dict(item(),quantity=2)),doc(exchange(),league='Other')]:
            with self.assertRaises(ValueError):sr.parse(d,'PoE 2','Standard')
    def test_consent(self):
        with self.assertRaises(ValueError):sr.analyze(self.db,doc(exchange()),'PoE 2','Standard')
    def test_ssf(self):
        self.record(league='SSF Standard');self.assertEqual(self.analyze(doc(exchange(),league='SSF Standard'))['priced'],0)
    def test_unrecognized_not_discard(self):
        r=self.analyze(doc(item(raw='unknown')));self.assertEqual(r['rows'][0]['status'],'UNRECOGNIZED');self.assertIsNone(r['rows'][0]['value'])
    def test_limit_and_bad_json(self):
        p=Path(self.tmp.name)/'x.json';p.write_bytes(b'x'*(sr.MAX_BYTES+1));
        with self.assertRaises(ValueError):sr.read(p)
        p.write_text('{');
        with self.assertRaises(ValueError):sr.read(p)
        with self.assertRaises(ValueError):sr.parse(doc(*[exchange(str(i)) for i in range(501)]),'PoE 2','Standard')
if __name__=='__main__':unittest.main()
