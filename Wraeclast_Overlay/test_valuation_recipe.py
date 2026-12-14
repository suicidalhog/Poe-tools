import unittest,tempfile
from pathlib import Path
from market_history import History
from test_market_comparables import RAW,NOW,fixture
import market_comparables as mc
import valuation_recipe as vr

BASE='Rarity: Normal\nIron Ring\n--------\nItem Level: 80'
class Recipe(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup);self.db=History(Path(self.d.name)/'prices.db');self.doc=fixture()
        self.doc['offers'] += [dict(id='base'+str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)]
        self.add()
    def add(self,stamp=NOW-10,unit='Divine',source='history'):
        self.db.record('PoE 2','Test','id',source,[dict(name='Exalted Orb',category='Currency',price=.2,unit=unit,fetched=stamp)],NOW)
    def call(self,base=BASE,target=RAW,materials='Exalted Orb; 2',budget=2,confirmed=True,source='history',now=NOW):
        return vr.scenario(self.db,mc.parse_snapshot(self.doc,'PoE 2','Test',now),base,target,materials,budget,confirmed,source,now)
    def test_total(self):
        x=self.call();self.assertAlmostEqual(x['total'],1.4);self.assertAlmostEqual(x['difference'],1.6);self.assertTrue(x['within']);self.assertFalse(x['trade_within']);self.assertIn('não é lucro esperado',vr.report(x))
    def test_mismatch(self):
        for base in (BASE.replace('80','81'),BASE.replace('Iron','Gold'),BASE+'\nCorrupted',RAW):
            with self.assertRaises(ValueError):self.call(base=base)
    def test_missing_base_or_target(self):
        for prefix in ('base','0'):
            self.doc['offers']=[r for r in self.doc['offers'] if not r['id'].startswith(prefix)]
            with self.assertRaises(ValueError):self.call()
    def test_currency_mismatch(self):
        self.add(unit='Chaos',source='other')
        with self.assertRaisesRegex(ValueError,'Moedas'):self.call(source='other')
    def test_skew(self):
        self.add(stamp=NOW-500,source='other')
        with self.assertRaisesRegex(ValueError,'cinco minutos'):self.call(source='other')
    def test_missing_or_unconfirmed(self):
        for kw in (dict(confirmed=False),dict(materials='Essence; 1'),dict(now=NOW+4000)):
            with self.assertRaises(ValueError):self.call(**kw)
    def test_material_parser(self):
        self.assertEqual(vr.quantities('Exalted Orb; 2\nEssences; Essence A; 3'),{('Currency','Exalted Orb'):2,('Essences','Essence A'):3})
        for s in ('','X; 0','X; -2','X; 1\nx; 2','X; nan','X'):
            with self.assertRaises(ValueError):vr.quantities(s)
