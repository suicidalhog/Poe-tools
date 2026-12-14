import unittest,threading
from test_market_comparables import fixture,NOW
from test_craft_pool import mod
from test_craft_intelligence import RAW
import market_comparables as mc
import craft_candidate_import as ci
from craft_sequence import SearchLimit

class CandidateImport(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={'a':mod('prefix','life'),'b':mod('suffix','res'),'c':mod('prefix','mana')}
        self.doc=fixture()
        for r in self.doc['offers']:r['item_text']=RAW
    def go(self,**kw):
        return ci.propose(**dict(dict(snapshot=mc.parse_snapshot(self.doc,'PoE 2','Test',NOW),bases=self.b,mods=self.m,compatible=[('B','Iron Ring',1,())],game='PoE 2',league='Test',unit='Divine',budget=5,max_ilvl=100,confirmed=True,now=NOW),**kw))
    def test_candidate_from_cheapest_text(self):
        p=self.go();self.assertEqual(p.lines(),'B;70;a,b;1');self.assertEqual(p.reviewed,1);self.assertIn('REVISÃO OBRIGATÓRIA',ci.report(p))
    def test_ambiguous(self):
        self.m['a2']=mod('prefix','life');p=self.go();self.assertFalse(p.rows);self.assertEqual(p.excluded,1)
    def test_missing_or_special(self):
        for raw in (RAW.replace('"life"','"unknown"'),RAW+'\nCorrupted',RAW.split('{ Prefix')[0],RAW.replace('+30% to Fire Resistance','')):
            for r in self.doc['offers']:r['item_text']=raw
            self.assertFalse(self.go().rows,raw)
    def test_level_budget_base(self):
        for kw in ({'max_ilvl':69},{'budget':0},{'compatible':[('B','Iron Ring',71,())]},{'compatible':[]}):self.assertFalse(self.go(**kw).rows)
    def test_confirm_scope_and_expiration(self):
        for kw in ({'confirmed':False},{'unit':'Chaos'},{'league':'Other'},{'now':NOW+3600}):
            with self.assertRaises(ValueError):self.go(**kw)
    def test_cancellation(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
