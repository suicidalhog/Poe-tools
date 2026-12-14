import unittest,tempfile,json
from pathlib import Path
from offer_session import Session
from overlay_item import inspect,price_valid,report
from test_market_comparables import RAW,NOW,fixture

class OverlayItem(unittest.TestCase):
    def setUp(self):self.s=Session();self.scope=('profile','PoE 2','Test')
    def load(self,d=None):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'offers.json';p.write_text(json.dumps(d or fixture()));self.s.import_snapshot(*self.scope,p,True,NOW)
    def read(self,raw=RAW,scope=None):return inspect(self.s,*(scope or self.scope),raw,NOW)
    def test_price(self):
        self.load();r=self.read();self.assertTrue(price_valid(r,self.s,*self.scope,NOW));self.assertIn('Mediana: 3 Divine',report(r,True));self.assertIn('não são vendas',report(r,True))
    def test_small(self):
        d=fixture();d['offers'].pop();self.load(d);r=self.read();self.assertIsNone(r.quote['median']);self.assertIn('menos de 5',report(r,True))
    def test_missing(self):
        r=self.read();self.assertIsNone(r.quote);self.assertIn('Preço desconhecido',report(r));self.assertFalse(price_valid(r,self.s,*self.scope,NOW))
    def test_scope(self):
        self.load();r=self.read();self.assertFalse(price_valid(r,self.s,'another',*self.scope[1:],NOW));self.assertIsNone(self.read(scope=('another',*self.scope[1:])).quote)
    def test_expiry(self):
        self.load();r=self.read();self.assertFalse(price_valid(r,self.s,*self.scope,NOW+3600));self.assertNotIn('3 Divine',report(r,False))
    def test_removal(self):
        self.load();r=self.read();self.s.clear_import(*self.scope);self.assertFalse(price_valid(r,self.s,*self.scope,NOW));self.assertNotIn('3 Divine',report(r,False))
    def test_replace(self):
        self.load();r=self.read();d=fixture();d['observed_at']=NOW;self.load(d);self.assertFalse(price_valid(r,self.s,*self.scope,NOW));self.assertTrue(price_valid(self.read(),self.s,*self.scope,NOW))
    def test_bad_raw(self):
        for raw in ('not an item','x'*30001):
            with self.assertRaises(ValueError):self.read(raw)
    def test_incomplete(self):
        self.load();r=self.read(RAW.replace('Item Level: 80',''));self.assertIsNone(r.quote);self.assertIn('Preço desconhecido',report(r))
    def test_rollback_time(self):
        self.load();r=self.read();self.assertFalse(price_valid(r,self.s,*self.scope,NOW-100))

class SimilarOverlay(unittest.TestCase):
    def test_near_separate_and_expiry(self):
        d=fixture()
        for r in d['offers']:r['item_text']=RAW.replace('+100','+105')
        import market_comparables as mc
        from offer_session import Session
        s=Session();s.put('p','PoE 2','Test',RAW,mc.parse_snapshot(d,'PoE 2','Test',NOW),NOW)
        r=inspect(s,'p','PoE 2','Test',RAW,NOW);self.assertIsNone(r.quote['median']);self.assertEqual(r.similar['median'],3);self.assertIn('Preço desconhecido',report(r,True));self.assertIn('não é avaliação do item',report(r,True));self.assertNotIn('3 Divine',report(r,False))
