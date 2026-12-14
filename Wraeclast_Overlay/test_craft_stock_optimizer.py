import unittest
from fractions import Fraction as F
from dataclasses import replace
from threading import Event
from craft_stock_optimizer import optimize,report
from craft_stock_retry import evaluate
from craft_inventory import coverage
from craft_sequence import SearchLimit
from test_craft_stock_retry import scenario
from test_craft_inventory import item

class Strategy(unittest.TestCase):
    def setup_rows(self):
        return [scenario((('success',(a,),F(1,2)),('horizon',(a,),F(1,2)))) for a in ('add','remove')]
    def cov(self,rows,items=None):
        return coverage(rows,dict(schema_version=1,game='PoE 2',league='Test',source='Fixture',items=items if items is not None else [item(1,'Exalted Orb',1),item(2,'Orb of Annulment',1)]),'PoE 2','Test',True)
    def go(self,rows=None,items=None,budget=2,**kw):
        rows=self.setup_rows() if rows is None else rows
        return optimize(rows,self.cov(rows,items),{'add':2,'remove':2},{},'Chaos',budget,**kw)
    def test_switch_improves(self):
        rows=self.setup_rows();cov=self.cov(rows);r=self.go(rows)
        self.assertEqual((r['first'],r['chance'],r['expected_spend'],r['maximum_spend'],r['expected_attempts']), (1,F(3,4),F(3,2),2,F(3,2)))
        self.assertEqual(r['expected_economic'],F(9,2));self.assertEqual(r['expected_stock_value'],3)
        self.assertEqual(r['next_steps'][0]['next'],2)
        for c,stock in zip(rows,cov['candidates']):self.assertEqual(evaluate(c,stock,{'add':2,'remove':2},{},2)['chance'],F(1,2))
    def test_shared_stock_not_double_counted(self):
        c=self.setup_rows()[0];r=self.go([c,c]);self.assertEqual(r['chance'],F(1,2));self.assertIsNone(r['next_steps'][0]['next'])
    def test_cheaper_tie(self):
        a,b=self.setup_rows();a=replace(a,price=F(2));r=self.go([a,b],budget=3,attempts=1);self.assertEqual(r['first'],2)
    def test_no_budget(self):
        r=self.go(budget=0);self.assertIsNone(r['first']);self.assertEqual(r['chance'],0);self.assertEqual(r['expected_spend'],0)
    def test_zero_chance_stop(self):
        c=scenario((('horizon',('add',),F(1)),));self.assertIsNone(self.go([c],budget=10)['first'])
    def test_joint_failure(self):
        a=scenario((('success',('remove',),F(1,2)),('horizon',('add',),F(1,2))))
        b=self.setup_rows()[1];r=self.go([a,b]);self.assertEqual(r['chance'],F(3,4));self.assertEqual(r['next_steps'][0]['next'],2)
    def test_bound_and_cancel(self):
        for kw in ({'max_work':1},{'cancel':self.cancelled()}):
            with self.assertRaises(SearchLimit):self.go(**kw)
        with self.assertRaises(ValueError):self.go(attempts=11)
    def cancelled(self):
        e=Event();e.set();return e
    def test_invalid_joint_no_partial(self):
        a,b=self.setup_rows();b=replace(b,policy=replace(b.policy,outcome_paths=()))
        with self.assertRaises(SearchLimit):self.go([a,b])
    def test_stock_divergence(self):
        a=self.setup_rows()[0];rows=[a,a];cov=self.cov(rows);cov['candidates'][1]['materials'][0]['available']=0
        with self.assertRaises(ValueError):optimize(rows,cov,{'add':2,'remove':2},{},'Chaos',2)
    def test_one_attempt_agrees(self):
        a=self.setup_rows()[0];cov=self.cov([a]);r=self.go([a],attempts=1);e=evaluate(a,cov['candidates'][0],{'add':2,'remove':2},{},2,attempts=1)
        for k in ('chance','expected_spend','maximum_spend','expected_economic','reserve'):self.assertEqual(r[k],e[k])
        self.assertIn('SELEÇÃO DE ESTRATÉGIAS',report(r));self.assertIn('Após falha',report(r))
