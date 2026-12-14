import unittest
import test_market_quotes
import reward_market as r

class RewardMarket(unittest.TestCase):
    setUp=test_market_quotes.Quotes.setUp
    def compare(self,text='A | 100 | 1 | Exalted Orb=3\nB | 200 | 0 | Divine Orb=1',points=200,money=1,confirmed=True,now=None):
        return r.compare(self.h,self.game,self.league,text,points,money,confirmed,now=self.now if now is None else now)
    def test_rank(self):
        x=self.compare();self.assertEqual([i['name'] for i in x['rows']],['B','A']);self.assertEqual(x['rows'][1]['net'],5);self.assertEqual(x['unit'],'Chaos')
    def test_point_and_fee(self):
        self.assertEqual(self.compare(points=100)['rows'][0]['name'],'A');self.assertEqual(self.compare(money=0)['excluded'],1)
    def test_confirm(self):
        with self.assertRaises(ValueError):self.compare(confirmed=False)
    def test_missing(self):
        with self.assertRaises(ValueError):self.compare('A | 0 | 0 | Missing=1')
    def test_stale(self):
        with self.assertRaises(ValueError):self.compare(now=self.now+4000)
    def test_ambiguous(self):
        for t in ('A | 0 | 0 | X=1; x=2','A | 0 | 0 | X=0','A | 0 | 0 | X=nan','A | -1 | 0 | X=1','A | 0 | 0 | X=1\na | 0 | 0 | Y=1'):
            with self.assertRaises(ValueError):r.parse(t)
    def test_zero_points(self):self.assertIsNone(self.compare('A | 0 | 0 | Exalted Orb=1')['rows'][0]['net_per_point'])
    def test_aliases(self):self.assertEqual(self.compare('A | 0 | 0 | exalted orb=3\nB | 1 | 0 | Exalted Orb=2')['rows'][0]['gross'],6)
    def test_no_eligible(self):
        with self.assertRaises(ValueError):self.compare(points=0)
