import unittest
from fractions import Fraction as F
import test_craft_stock_optimizer as fx
from test_craft_stock_retry import scenario
from test_craft_inventory import item
from craft_stock_optimizer import optimize,report
from craft_inventory import coverage

class ShoppingTests(unittest.TestCase):
    def go(self,rows=None,items=None,budget=2,**kw):
        s=fx.Strategy();return s.go(rows,items,budget,**kw)
    def entries(self,r):
        self.assertIsNotNone(r['shopping']);self.assertEqual(sum(x['expected_cost'] for x in r['shopping']),r['expected_spend'])
        return {(x['kind'],x['key']):x for x in r['shopping']}
    def test_switch_bases_not_reused(self):
        r=self.go();x=self.entries(r);self.assertEqual(set(x),{('base',1),('base',2)})
        self.assertEqual(x['base',1]['expected'],1);self.assertEqual(x['base',2]['probability'],F(1,2));self.assertEqual(x['base',2]['maximum'],1)
    def test_missing_orb_after_failure(self):
        c=scenario((('success',('add',),F(1,2)),('horizon',('add',),F(1,2))))
        r=self.go([c],[item(1,'Exalted Orb',1)],budget=4,attempts=2);x=self.entries(r)
        self.assertEqual(x['material','Exalted Orb']['expected'],F(1,2));self.assertEqual(x['material','Exalted Orb']['expected_cost'],1);self.assertEqual(x['base',1]['maximum'],2)
    def test_joint_branch_maxima(self):
        c=scenario((('success',('add',),F(1,2)),('success',('remove',),F(1,2))))
        r=self.go([c],[item(99,'Other',1)],budget=3,attempts=1);x=self.entries(r)
        for n in ('Exalted Orb','Orb of Annulment'):
            self.assertEqual(x['material',n]['maximum'],1);self.assertEqual(x['material',n]['probability'],F(1,2))
        self.assertEqual(r['maximum_spend'],3);self.assertIn('não são simultâneos',report(r))
    def test_no_start(self):self.assertEqual(self.go(budget=0)['shopping'],())
    def test_free_material_still_listed(self):
        c=scenario((('success',('add',),F(1)),),prices={'add':0},price=0)
        r=optimize([c],fx.Strategy().cov([c],[item(9,'Other',1)]),{'add':0},{},'Chaos',0);x=self.entries(r)
        self.assertEqual(x['material','Exalted Orb']['maximum'],1);self.assertEqual(x['material','Exalted Orb']['expected_cost'],0)
    def test_essence_preparation(self):
        c=scenario((('success',(),F(1,2)),('horizon',(),F(1,2))),price=3,prep=('Greater Essence of Example','x',F(2)))
        r=self.go([c],[item(1,'Greater Essence of Example',1,'Essences')],budget=4,attempts=2);x=self.entries(r)
        self.assertEqual(x['material','Greater Essence of Example']['expected'],F(1,2));self.assertEqual(x['base',1]['expected_cost'],F(3,2))
    def test_omen_and_orb(self):
        c=scenario((('success',('add_prefix',),F(1)),));r=optimize([c],fx.Strategy().cov([c],[item(1,'Exalted Orb',1)]),{'add':2},{'add_prefix':3},'Chaos',4);x=self.entries(r)
        self.assertNotIn(('material','Exalted Orb'),x);self.assertEqual(x['material','Omen of Sinistral Exaltation']['expected_cost'],3)
    def test_bench_charge_separate(self):
        c=scenario((('success',('bench',),F(1)),),bench=('x',F(4)))
        cov=coverage([c],dict(schema_version=1,game='PoE 1',league='Test',source='Fixture',items=[item(1,'Other',1)]),'PoE 1','Test',True)
        x=self.entries(optimize([c],cov,{}, {},'Chaos',5));self.assertEqual(x['bench',1]['expected_cost'],4)

    def test_trade_direct(self):
        r=self.go(budget=2,trade=1);self.assertEqual((r['first'],r['chance'],r['expected_spend'],r['expected_attempts']),(0,1,1,0));self.assertEqual(self.entries(r)['ready',0]['maximum'],1)
    def test_trade_after_failure(self):
        c=scenario((('success',('add',),F(1,2)),('horizon',('add',),F(1,2))),price=0)
        r=self.go([c],[item(1,'Exalted Orb',1)],budget=2,attempts=1,trade=2);self.assertEqual((r['first'],r['chance'],r['expected_spend'],r['maximum_spend']),(1,1,1,2));self.assertEqual(r['next_steps'][0]['next'],0);self.assertEqual(self.entries(r)['ready',0]['probability'],F(1,2));self.assertIn('Chance inclui compra',report(r))
    def test_trade_unaffordable(self):
        r=self.go(trade=3);self.assertEqual(r['chance'],F(3,4));self.assertNotIn(('ready',0),self.entries(r))
    def test_zero_trade(self):
        r=self.go(budget=0,trade=0);self.assertEqual(r['first'],0);self.assertEqual(r['chance'],1);self.assertEqual(self.entries(r)['ready',0]['expected_cost'],0)
    def test_optional_accounting_limit_preserves_core(self):
        a=self.go();b=self.go(shopping_max_work=1);self.assertIsNone(b['shopping']);self.assertEqual(a['chance'],b['chance']);self.assertEqual(a['expected_spend'],b['expected_spend']);self.assertIn('nenhuma lista parcial',report(b))
