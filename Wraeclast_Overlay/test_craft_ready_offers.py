import unittest,threading
import test_craft_candidate_import as fixtures
from test_craft_intelligence import RAW
from craft_sequence import SearchLimit
import market_comparables as mc
import craft_ready_offers as cro
from test_market_comparables import NOW

class ReadyOffers(unittest.TestCase):
    def setUp(self):
        f=fixtures.CandidateImport();f.setUp();self.b,self.m,self.doc=f.b,f.m,f.doc
    def go(self,**kw):
        args=dict(snapshot=mc.parse_snapshot(self.doc,'PoE 2','Test',NOW),bases=self.b,mods=self.m,baseclass='Ring',max_ilvl=100,goals=[('life',1),('res',1)],game='PoE 2',league='Test',unit='Divine',confirmed=True,now=NOW)
        return cro.search(**(args|kw))
    def test_cheapest_deduplicated(self):
        p=self.go();self.assertEqual((p.matched,p.reviewed,p.rows[0].price),(1,1,1));self.assertIn('não avaliação',cro.report(p));self.assertEqual(p.rows[0].ids,('a','b'))
    def test_no_max_roll_or_absent(self):
        for goals in ([('life',2)],[('mana',1)],[('life',1),('mana',1)]):self.assertFalse(self.go(goals=goals).rows)
    def test_hybrid(self):
        self.m['a']['stats'].append(dict(id='mana',min=3,max=4));self.assertTrue(self.go(goals=[('life',1),('mana',3)]).rows)
    def test_no_sum(self):
        self.m['b']['stats'].append(dict(id='life',min=1,max=2));self.assertFalse(self.go(goals=[('life',2)]).rows)
    def test_ambiguous(self):
        self.m['a2']=dict(self.m['a']);self.assertFalse(self.go().rows)
    def test_missing_special_and_scope(self):
        for raw in (RAW+'\nCorrupted',RAW.split('{ Prefix')[0],RAW.replace('+30% to Fire Resistance','')):
            for r in self.doc['offers']:r['item_text']=raw
            self.assertFalse(self.go().rows)
    def test_ilvl_class_and_compatibility(self):
        for kw in ({'baseclass':'Bow'},{'max_ilvl':69}):self.assertFalse(self.go(**kw).rows)
        self.m['b']['groups']=['life'];self.assertFalse(self.go().rows)
    def test_scope_confirmation_expiry(self):
        for kw in ({'unit':'Chaos'},{'league':'Other'},{'confirmed':False},{'now':NOW+3600}):
            with self.assertRaises(ValueError):self.go(**kw)
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
