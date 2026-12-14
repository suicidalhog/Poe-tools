import unittest,tempfile,time
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError
import reward_market as rm, suite_tools as st, market_validation as mv, datahub as dh
import test_market_quotes
from test_intelligence import xml

class RewardPlan(unittest.TestCase):
    setUp=test_market_quotes.Quotes.setUp
    def plan(self,text,points=100,money=10,confirmed=True):
        return rm.plan(self.h,self.game,self.league,text,points,money,confirmed,now=self.now)
    def test_exact_not_greedy(self):
        r=self.plan('A | 60 | 0 | Exalted Orb=6\nB | 50 | 1 | Exalted Orb=5\nC | 50 | 1 | Exalted Orb=5')
        self.assertEqual({x['name'] for x in r['selected']},{'B','C'});self.assertEqual(r['net'],18);self.assertEqual(r['fee'],2);self.assertEqual(r['point_remaining'],0)
    def test_both_budgets(self):
        r=self.plan('A | 60 | 0 | Exalted Orb=6\nB | 50 | 1 | Exalted Orb=5\nC | 50 | 1 | Exalted Orb=5',money=1)
        self.assertEqual([x['name'] for x in r['selected']],['A'])
    def test_no_purchase(self):
        self.assertEqual(self.plan('A | 0 | 5 | Exalted Orb=1')['selected'],[])
        self.assertEqual(self.plan('A | 101 | 0 | Exalted Orb=1')['selected'],[])
    def test_zero_and_decimal_points(self):
        r=self.plan('A | 0.1 | 0.1 | Exalted Orb=1\nB | 0.2 | 0.2 | Exalted Orb=1\nC | 0 | 0 | Exalted Orb=1',points=.3,money=.3)
        self.assertEqual(len(r['selected']),3);self.assertEqual(r['point_remaining'],0);self.assertEqual(r['money_remaining'],0)
    def test_confirmation_and_limits(self):
        with self.assertRaises(ValueError):self.plan('A | 0 | 0 | Exalted Orb=1',confirmed=False)
        with self.assertRaises(ValueError):self.plan('\n'.join(f'{i} | 0 | 0 | Exalted Orb=1' for i in range(17)))
    def test_missing_quote_not_zero(self):
        with self.assertRaises(ValueError):self.plan('A | 0 | 0 | Missing=1')
    def test_user_targets(self):
        text=st.local_advice(xml(extra='<PlayerStat stat="FireResist" value="60"/>'),[],5,'DPS',[],targets=(50,0,0,0))
        self.assertNotIn('abaixo da referência',text)
        self.assertIn('20 abaixo',st.local_advice(xml(extra='<PlayerStat stat="FireResist" value="60"/>'),[],5,'DPS',[],targets=(80,0,0,0)))

class MarketPause(unittest.TestCase):
    def test_pause_at_currency(self):
        with tempfile.TemporaryDirectory() as d:
            fetch=Mock(side_effect=[([{'id':'x','name':'Test'}],{}),HTTPError('https://example.test',429,'pause',{'Retry-After':'3600'},None)])
            r=mv.inspect(dh.Cache(Path(d),fetch),'https://example.test','PoE 2','Test',True)
            self.assertEqual(fetch.call_count,2);self.assertEqual(r['status'],'Coleta pausada pela fonte');self.assertNotIn('UniqueWeapons',r['categories'])
    def test_pause_at_leagues(self):
        with tempfile.TemporaryDirectory() as d:
            fetch=Mock(side_effect=HTTPError('https://example.test',429,'pause',{},None))
            r=mv.inspect(dh.Cache(Path(d),fetch),'https://example.test','PoE 2','Test',True)
            self.assertEqual(fetch.call_count,1);self.assertEqual(r['status'],'Coleta pausada pela fonte')
