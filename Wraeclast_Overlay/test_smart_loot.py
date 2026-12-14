import unittest,tempfile,time
from pathlib import Path
import smart_loot as sl
from market_history import History

UNIQUE='Rarity: Unique\nTest Unique\nIron Ring\n--------\nItem Level: 80'
RARE='Rarity: Rare\nTest Rare\nIron Ring\n--------\nItem Level: 80'
CURRENCY='Raridade: Moeda\nDivine Orb\n--------\nStack Size: 2/10'
NOW=1800000000

def quote(**kw):
    return dict(dict(game='PoE 2',league='Standard',name='Test Unique',base='Iron Ring',category='UniqueAccessories',price=5,unit='Divine',stamp=NOW-60,corrupted='False',variant='',source='fixture'),**kw)

class Loot(unittest.TestCase):
    def test_currency(self):
        it=sl.identity(CURRENCY);self.assertEqual(it['rarity'],'Currency')
        rows=sl.references('PoE 2','Standard',it,[quote(name='Divine Orb',category='Currency')],NOW);self.assertEqual(len(rows),1)
    def test_rare_does_not_inherit_base_price(self):
        self.assertFalse(sl.references('PoE 2','Standard',sl.identity(RARE),[quote(name='Test Rare')],NOW))
    def test_scope_and_identity(self):
        rows=[quote(),quote(game='PoE 1'),quote(league='Hardcore'),quote(base='Gold Ring'),quote(name='Test Unique Other'),quote(category='Currency')]
        self.assertEqual(len(sl.references('PoE 2','Standard',sl.identity(UNIQUE),rows,NOW)),1)
    def test_variant_and_corruption(self):
        rows=[quote(variant='A'),quote(variant='B'),quote(corrupted='True'),quote(corrupted='None')]
        self.assertEqual(len(sl.references('PoE 2','Standard',sl.identity(UNIQUE),rows,NOW)),3)
        self.assertEqual(len(sl.references('PoE 2','Standard',sl.identity(UNIQUE+'\nCorrupted'),rows,NOW)),2)
    def test_unidentified_and_mirrored(self):
        for flag in ('Unidentified','Não identificado','Mirrored'):
            self.assertFalse(sl.references('PoE 2','Standard',sl.identity(UNIQUE+'\n'+flag),[quote()],NOW))
    def test_freshness(self):
        rows=[quote(stamp=NOW-3601),quote(stamp=NOW-5),quote(stamp=NOW+1),quote(price=float('nan')),quote(price=0)]
        self.assertEqual([r['recent'] for r in sl.references('PoE 2','Standard',sl.identity(UNIQUE),rows,NOW)],[True,False])
    def test_ssf(self):
        self.assertFalse(sl.references('PoE 2','SSF Standard',sl.identity(UNIQUE),[quote(league='SSF Standard')],NOW))
        with self.assertRaises(ValueError):sl.offers('1',3,'Divine','PoE 2','SSF Standard',True)
    def test_offers(self):
        d=sl.offers('1\n10\n12\n20\n30',12,'Divine','PoE 2','Standard',True)
        self.assertEqual((d['median'],d['within'],d['low'],d['small']),(12,3,[1],False))
        with self.assertRaises(ValueError):sl.offers('1',3,'Divine','PoE 2','Standard')
        with self.assertRaises(ValueError):sl.offers('nan',3,'Divine','PoE 2','Standard',True)
    def test_same_base_delta_only(self):
        raw=RARE+'\n--------\n+80 to maximum Life';old=raw.replace('Iron Ring','Gold Ring').replace('+80','+60')
        result=sl.review(raw,{'Vida':70},0,old,'PoE 2','Standard',[],NOW)
        self.assertFalse(result['delta']);self.assertIn('Vida',result['hits'])
        same=old.replace('Gold Ring','Iron Ring');self.assertEqual(sl.review(raw,{},0,same,'PoE 2','Standard',[],NOW)['delta']['Vida'],20)
    def test_history_exact(self):
        with tempfile.TemporaryDirectory() as d:
            h=History(Path(d)/'h.sqlite3');r=dict(name='Test Unique',category='UniqueAccessories',base='Iron Ring',variant='',corrupted=False,price=5,unit='Divine',fetched=NOW-60)
            h.record('PoE 2','Standard','s','fixture',[r,dict(r,name='Test Unique Other')],NOW)
            h.record('PoE 1','Standard','s','fixture',[r],NOW)
            h.record('PoE 2','Standard','s','fixture',[dict(r,price=7,fetched=NOW-1)],NOW)
            rows=h.exact('PoE 2','Standard','Test Unique');self.assertEqual(len(rows),1);self.assertEqual(rows[0]['price'],7)
            self.assertEqual(len(sl.references('PoE 2','Standard',sl.identity(UNIQUE),rows,NOW)),1)

if __name__=='__main__':unittest.main()
