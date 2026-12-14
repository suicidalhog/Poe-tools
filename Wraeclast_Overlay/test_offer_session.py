import unittest,copy
from offer_session import Session
from test_market_comparables import fixture,RAW,NOW
from test_valuation_recipe import BASE
from test_upgrade_market import build
import market_comparables as mc,valuation_recipe as vr,upgrade_market as um

class SessionTests(unittest.TestCase):
    def setUp(self):self.s=Session();self.snap=mc.parse_snapshot(fixture(),'PoE 2','Test',NOW)
    def test_reuse_and_copy(self):
        self.s.put('a','PoE 2','Test',RAW,self.snap,NOW);x=self.s.get('a','PoE 2','Test',RAW,NOW);x['rows'].clear();self.assertEqual(mc.evaluate(self.s.get('a','PoE 2','Test',RAW,NOW),RAW,True,NOW)['median'],3)
    def test_scope_expiry(self):
        self.s.put('a','PoE 2','Test',RAW,self.snap,NOW)
        for p,g,l,r,n in [('b','PoE 2','Test',RAW,NOW),('a','PoE 1','Test',RAW,NOW),('a','PoE 2','Other',RAW,NOW),('a','PoE 2','Test',RAW.replace('+100','+101'),NOW),('a','PoE 2','Test',RAW,NOW+4000)]:
            with self.assertRaises(ValueError):self.s.get(p,g,l,r,n)
    def test_bound(self):
        for i in range(9):self.s.put(str(i),'PoE 2','Test',RAW,self.snap,NOW)
        self.assertEqual(len(self.s.rows),8)
        with self.assertRaises(ValueError):self.s.get('0','PoE 2','Test',RAW,NOW)
    def test_invalid_scope(self):
        with self.assertRaises(ValueError):self.s.put('a','PoE 1','Test',RAW,self.snap,NOW)
    def test_split_recipe(self):
        import tempfile
        from pathlib import Path
        from market_history import History
        with tempfile.TemporaryDirectory() as d:
            db=History(Path(d)/'h.db');db.record('PoE 2','Test','id','history',[dict(name='Exalted Orb',category='Currency',price=.2,unit='Divine',fetched=NOW-10)],NOW)
            doc=fixture();doc['offers']=[dict(id=str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)];b=mc.parse_snapshot(doc,'PoE 2','Test',NOW)
            def calc(t):return vr.scenario(db,b,BASE,RAW,'Exalted Orb; 2',2,True,'history',NOW,target_snapshot=t)
            self.assertAlmostEqual(calc(self.snap)['total'],1.4)
            for t in (dict(self.snap,source='other'),dict(self.snap,unit='Chaos'),dict(self.snap,observed_at=NOW-600)):
                with self.assertRaises(ValueError):calc(t)
    def test_session_rank(self):
        a=um.audit(build(),build(130,220,RAW),'Ring 1');x=um.price_candidate(a,self.snap,RAW,True,NOW);h=a['base']['hash'];y=dict(x,candidate='second',stamp=x['stamp']-10,price=4)
        self.assertEqual(len(um.rank_session([x,y],h,'PoE 2','Test',5,now=NOW)),2)
        for z in (dict(y,unit='Chaos'),dict(y,league='Other'),dict(y,stamp=NOW-600),dict(y,baseline='other')):
            with self.assertRaises(ValueError):um.rank_session([x,z],h,'PoE 2','Test',5,now=NOW)
