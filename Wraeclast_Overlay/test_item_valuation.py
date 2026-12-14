import unittest
import market_comparables as m
from test_market_comparables import RAW,NOW,fixture


def mixed(rolls):
    d=fixture()
    d['offers'] += [dict(id='near'+str(i),item_text=RAW.replace('+100',f'+{v}'),unit='Divine',price=10+i,quantity=1,available=True) for i,v in enumerate(rolls)]
    return d


def snap(d):return m.parse_snapshot(d,'PoE 2','Test',NOW)

class ItemValuation(unittest.TestCase):
    def test_separate_samples(self):
        x=m.nearby(snap(mixed([90,95,101,105,110,111,89])),RAW,True,10,NOW)
        self.assertEqual((x['exact']['count'],x['exact']['median'],x['count'],x['median'],x['maximum_deviation']),(5,3,5,12,10))
    def test_tolerance(self):
        s=snap(mixed([80,89,95,105,111,120,121]))
        self.assertEqual([m.nearby(s,RAW,True,t,NOW)['count'] for t in (5,10,20)],[2,2,6])
        for t in (True,0,30,10.0):
            with self.assertRaises(ValueError):m.nearby(s,RAW,True,t,NOW)
    def test_base_ilvl_and_other_lines(self):
        d=mixed([101,102,103,104,105]);variants=[('Iron Ring','Gold Ring'),('80','81'),('maximum Life','maximum Mana'),('--------\n+104','--------\n+104\n+10 to Strength'),('+105','+105')]
        for r,(a,b) in zip(d['offers'][5:],variants):r['item_text']=r['item_text'].replace(a,b)
        d['offers'][-1]['item_text']+='\nCorrupted'
        self.assertEqual(m.nearby(snap(d),RAW,True,10,NOW)['count'],0)
    def test_each_roll_must_match(self):
        target=RAW+'\n+20% to Fire Resistance';d=mixed([101,102])
        for i,r in enumerate(d['offers']):r['item_text']+='\n'+ ('+23% to Fire Resistance' if i==5 else '+22% to Fire Resistance')
        x=m.nearby(snap(d),target,True,10,NOW)
        self.assertEqual(x['count'],6)
    def test_special_and_duplicate_stats(self):
        for raw in (RAW+'\nCorrupted',RAW+'\n+10 to maximum Life',RAW.replace('Rare','Unique'),RAW+'\n+2 to Strength (implicit)'):
            self.assertIsNone(m.roll_profile(raw))
    def test_unknown_rolls_are_literal(self):
        d=mixed([101]);d['offers'][-1]['item_text']+='\n17% increased Damage'
        self.assertEqual(m.nearby(snap(d),RAW+'\n16% increased Damage',True,10,NOW)['count'],0)
    def test_small_sample_never_price(self):
        x=m.nearby(snap(mixed([101,102,103,104])),RAW,True,10,NOW)
        self.assertIsNone(x['median']);self.assertEqual(x['maximum'],13)
    def test_expired_and_unconfirmed(self):
        s=snap(mixed([101]))
        for confirmed,now in ((False,NOW),(True,NOW+4000)):
            with self.assertRaises(ValueError):m.nearby(s,RAW,confirmed,10,now)
    def test_exact_budget(self):
        x=m.nearby(snap(mixed([90,91,92,93,94])),RAW,True,10,NOW)
        b=m.exact_budget(x['exact'],2,4)
        self.assertFalse(b['within']);self.assertTrue(b['observed_min_within']);self.assertEqual(b['difference'],-1)
        self.assertIsNone(m.exact_budget(x['exact'],3)['difference'])
    def test_near_not_used_as_exact(self):
        d=mixed([90,91,92,93,94]);d['offers']=d['offers'][5:]
        x=m.nearby(snap(d),RAW,True,10,NOW)
        self.assertIsNotNone(x['median'])
        with self.assertRaises(ValueError):m.exact_budget(x['exact'],100,2)
    def test_unavailable_not_counted(self):
        d=mixed([101,102]);d['offers'][-1]['available']=False
        self.assertEqual(m.nearby(snap(d),RAW,True,10,NOW)['count'],1)
    def test_no_tier_inference(self):
        d=mixed([101]);d['offers'][-1]['item_text']=d['offers'][-1]['item_text'].replace('+101','{ Prefix Modifier (Tier: 2) }\n+101')
        self.assertEqual(m.nearby(snap(d),RAW.replace('+100','{ Prefix Modifier (Tier: 1) }\n+100'),True,10,NOW)['count'],0)
