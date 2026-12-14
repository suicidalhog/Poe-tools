import unittest,copy,time,tempfile,json
from pathlib import Path
import market_comparables as m
RAW='Rarity: Rare\nDoom Spiral\nIron Ring\n--------\nItem Level: 80\n--------\n+100 to maximum Life'
NOW=10000

def fixture():
    return dict(schema_version=1,game='PoE 2',league='Test',source='fixture',unit='Divine',observed_at=NOW-10,price_type='asking',complete_item_text=True,offers=[dict(id=str(i),item_text=RAW.replace('Doom Spiral','Other Name'),unit='Divine',price=i,quantity=1,available=True) for i in range(1,6)])

class Comparables(unittest.TestCase):
    def result(self,d,raw=RAW):return m.evaluate(m.parse_snapshot(d,'PoE 2','Test',NOW),raw,True,NOW)
    def test_rare_names_and_percentiles(self):
        x=self.result(fixture());self.assertEqual((x['count'],x['median'],x['lower'],x['upper']),(5,3,2,4))
    def test_roll_and_state(self):
        for raw in (RAW.replace('+100','+101'),RAW+'\nCorrupted',RAW.replace('80','81')):self.assertEqual(self.result(fixture(),raw)['count'],0)
    def test_small_sample(self):
        d=fixture();d['offers'].pop();self.assertIsNone(self.result(d)['median'])
    def test_bad_scope_and_stale(self):
        for k,v in [('game','PoE 1'),('league','Other'),('observed_at',NOW-3601),('observed_at',NOW+1),('complete_item_text',False),('price_type','sold')]:
            d=fixture();d[k]=v
            with self.assertRaises(ValueError):self.result(d)
    def test_duplicates(self):
        d=fixture();d['offers'].append(d['offers'][0]);
        with self.assertRaises(ValueError):self.result(d)
    def test_skip_nonunit_and_unavailable(self):
        d=fixture();d['offers'][0]['quantity']=3;d['offers'][1]['available']=False;d['offers'][2]['unit']='Chaos';x=self.result(d);self.assertEqual((x['count'],x['skipped']),(2,3))
    def test_invalid_price(self):
        for v in (True,float('nan'),0,-1):
            d=fixture();d['offers'][0]['price']=v
            with self.assertRaises(ValueError):self.result(d)
    def test_confirmation_and_age_after_load(self):
        s=m.parse_snapshot(fixture(),'PoE 2','Test',NOW)
        with self.assertRaises(ValueError):m.evaluate(s,RAW,False,NOW)
        with self.assertRaises(ValueError):m.evaluate(s,RAW,True,NOW+4000)
    def test_missing_and_unidentified(self):
        for raw in (RAW.replace('Item Level: 80',''),RAW+'\nUnidentified'):
            with self.assertRaises(ValueError):self.result(fixture(),raw)
    def test_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'offers.json';p.write_text(json.dumps(fixture()));self.assertEqual(m.evaluate(m.load(p,'PoE 2','Test',NOW),RAW,True,NOW)['median'],3)
    def test_pt_literal(self):
        pt='Raridade: Raro\nEspiral\nAnel de Ferro\n--------\nNível do Item: 80\n--------\n+100 de Vida máxima';d=fixture()
        for r in d['offers']:r['item_text']=pt.replace('Espiral','Outro')
        self.assertEqual(self.result(d,pt)['count'],5)
