import unittest,tempfile,time
from pathlib import Path
from market_history import History
from market_quotes import currency,from_history,basket
class Quotes(unittest.TestCase):
    def setUp(self):
        self.now=time.time();self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup);self.h=History(Path(self.d.name)/'prices.sqlite');self.game='PoE 2';self.league='Test'
        self.h.record(self.game,self.league,'id','source',[dict(name=n,category='Currency',price=p,unit='Chaos',fetched=self.now-10) for n,p in [('Exalted Orb',2),('Divine Orb',100)]],self.now)
    def test_fresh_cost(self):self.assertEqual(from_history(self.h,self.game,self.league,'Exalted Orb',now=self.now)['price'],2)
    def test_total(self):self.assertEqual(basket(self.h,self.game,self.league,{'Exalted Orb':3,'Divine Orb':2},now=self.now)['total'],206)
    def test_scope_stale(self):
        for g,l,n in [('PoE 1',self.league,self.now),(self.game,'Other',self.now),(self.game,self.league,self.now+4000)]:self.assertRaises(ValueError,from_history,self.h,g,l,'Exalted Orb',None,n)
    def test_ambiguity(self):
        self.h.record(self.game,self.league,'id','other',[dict(name='Exalted Orb',category='Currency',price=3,unit='Chaos',fetched=self.now-10)],self.now)
        self.assertRaises(ValueError,from_history,self.h,self.game,self.league,'Exalted Orb',None,self.now);self.assertEqual(from_history(self.h,self.game,self.league,'Exalted Orb','source',self.now)['price'],2)
    def test_mixed_time(self):
        self.h.record(self.game,self.league,'id','source',[dict(name='Divine Orb',category='Currency',price=101,unit='Chaos',fetched=self.now-1)],self.now);self.assertRaises(ValueError,basket,self.h,self.game,self.league,{'Exalted Orb':1,'Divine Orb':1},None,self.now)
    def test_ssf(self):self.assertRaises(ValueError,currency,[],self.game,'SSF Test','Exalted Orb',self.now)

class Materials(unittest.TestCase):
    setUp=Quotes.setUp
    def add(self,category='Essences',stamp=None,unit='Chaos',source='source'):
        self.h.record(self.game,self.league,'id',source,[dict(name='Essence A',category=category,price=5,unit=unit,fetched=self.now-15 if stamp is None else stamp)],self.now)
    def test_material_total(self):
        from market_quotes import material_basket
        self.add();x=material_basket(self.h,self.game,self.league,{('Currency','Exalted Orb'):2,('Essences','Essence A'):3},now=self.now);self.assertEqual(x['total'],19);self.assertEqual(x['latest']-x['oldest'],5)
    def test_material_scope(self):
        from market_quotes import material_basket
        self.add(unit='Divine');q={('Currency','Exalted Orb'):1,('Essences','Essence A'):1};self.assertRaises(ValueError,material_basket,self.h,self.game,self.league,q,now=self.now)
    def test_material_skew(self):
        from market_quotes import material_basket
        self.add(stamp=self.now-400);q={('Currency','Exalted Orb'):1,('Essences','Essence A'):1};self.assertRaises(ValueError,material_basket,self.h,self.game,self.league,q,now=self.now)
    def test_unsupported(self):
        from market_quotes import material_basket
        self.assertRaises(ValueError,material_basket,self.h,self.game,self.league,{('UniqueWeapons','A'):1},now=self.now)
