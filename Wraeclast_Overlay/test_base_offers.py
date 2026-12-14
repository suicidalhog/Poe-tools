import unittest
from test_market_comparables import fixture,NOW,RAW
import market_comparables as mc
from base_offers import search

class BaseOffers(unittest.TestCase):
    def setup(self):return mc.parse_snapshot(fixture(),'PoE 2','Test',NOW)
    def run_search(self,s=None,rows=None,ilvl=100,unit='Divine',now=NOW):return search(s or self.setup(),'PoE 2','Test',rows if rows is not None else [('ring','Iron Ring',70,())],ilvl,unit,True,now)
    def test_cheapest_identical(self):
        r=self.run_search();self.assertEqual(r['count'],1);self.assertEqual(r['rows'][0]['price'],1);self.assertEqual(r['rows'][0]['base'],'ring')
    def test_ilvl(self):self.assertFalse(self.run_search(ilvl=79)['rows'])
    def test_ambiguous_base(self):self.assertFalse(self.run_search(rows=[('a','Iron Ring',1,()),('b','Iron Ring',1,())])['rows'])
    def test_wrong_unit(self):self.assertRaises(ValueError,self.run_search,unit='Chaos')
    def test_stale(self):self.assertRaises(ValueError,self.run_search,now=NOW+4000)
    def test_special_excluded(self):
        d=fixture();d['offers'][0]['item_text']=RAW+'\nCorrupted';s=mc.parse_snapshot(d,'PoE 2','Test',NOW);self.assertEqual(self.run_search(s)['rows'][0]['price'],2)
