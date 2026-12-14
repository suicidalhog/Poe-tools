import unittest
from fractions import Fraction as F
from types import SimpleNamespace as NS
from craft_inventory import coverage,cash_plan,cash_report,BENCH
from test_craft_inventory import item
from craft_target import Candidate,compare
from craft_adaptive import Adaptive
from craft_recipe import Recipe


def candidate(paths, maxima, price=1, prep=(),bench=(),prices=None):
    prices=prices or {'add':F(2),'remove':F(3),'add_prefix':F(5),'bench':F(4)}
    outcomes=tuple(('success',len(b),sum((prices[a] for a in b),F()),p) for b,p in paths)
    return Candidate('Bow',80,(),F(price),(),Adaptive(Recipe(outcomes,1),'add',(), 'chance',1,(),maxima,paths),preparation=prep,bench=bench)

class CashTests(unittest.TestCase):
    def go(self,c,stock=(),game='PoE 2',ordinary=None,omens=None):
        doc=dict(schema_version=1,game=game,league='Test',source='Fixture',items=list(stock))
        if not stock:doc['items']=[item(99,'Other',1)]
        r=coverage([c],doc,game,'Test',True)
        return cash_plan([c],r,ordinary if ordinary is not None else {'add':2,'remove':3},omens if omens is not None else {'add_prefix':3},'Chaos')['candidates'][0]
    def test_no_stock(self):
        c=candidate(((('add',),F(1)),),(('Exalted Orb',1),))
        r=self.go(c);self.assertEqual((r['expected'],r['maximum'],r['stock_value']),(3,3,0))
    def test_branch_exact_not_individual_max(self):
        c=candidate(((('add','add'),F(1,2)),(('remove',),F(1,2))), (('Exalted Orb',2),('Orb of Annulment',1)))
        r=self.go(c,[item(1,'Exalted Orb',1)])
        self.assertEqual((r['expected'],r['maximum'],r['economic'],r['economic_max'],r['stock_value']),(F(7,2),4,F(9,2),5,1))
    def test_omen_base_orb(self):
        c=candidate(((('add_prefix',),F(1)),),(('Exalted Orb',1),('Omen of Sinistral Exaltation',1)))
        self.assertEqual(self.go(c,[item(1,'Exalted Orb',1),item(2,'Omen of Sinistral Exaltation',1,'Ritual')])['expected'],1)
        self.assertEqual(self.go(c,[item(1,'Exalted Orb',1)])['expected'],4)
    def test_essence_not_double_charged(self):
        c=candidate((((),F(1)),),(),price=F(7,2),prep=('Greater Essence of Test','x',F(5,2)))
        self.assertEqual(self.go(c)['expected'],F(7,2))
        self.assertEqual(self.go(c,[item(1,'Greater Essence of Test',1,'Essences')])['expected'],1)
    def test_bench_no_stock_discount(self):
        c=candidate(((('bench',),F(1)),),((BENCH,1),),bench=('x',F(4)))
        self.assertEqual(self.go(c,[item(1,BENCH,5)],game='PoE 1')['expected'],5)
    def test_price_mismatch(self):
        c=candidate(((('add',),F(1)),),(('Exalted Orb',1),))
        with self.assertRaises(ValueError):self.go(c,ordinary={'add':4})
        with self.assertRaises(ValueError):self.go(c,ordinary={})
    def test_optional_distribution_absent(self):
        c=candidate(((('add',),F(1)),),(('Exalted Orb',1),))
        from dataclasses import replace
        c=replace(c,policy=replace(c.policy,action_paths=()))
        self.assertFalse(self.go(c)['available'])
    def test_real_solver_fixture(self):
        from test_craft_pool import mod
        b={'B':dict(name='Bow',item_class='Bow',domain='item',tags=['ring'],implicits=[],release_state='released')}
        m={k:mod('prefix' if k in 'ac' else 'suffix',k,100) for k in 'abcd'}
        rows,_,issues=compare(b,m,[dict(base='B',ilvl=70,existing=['a','b'],price=1)],[('c',1)],{'add':2,'remove':3},8,game='PoE 2',confirmed=True,horizon=3)
        self.assertFalse(issues);self.assertTrue(rows[0].policy.action_paths)
        r=self.go(rows[0],[item(1,'Exalted Orb',4),item(2,'Orb of Annulment',4)])
        self.assertEqual(r['expected'],1);self.assertEqual(r['maximum'],1);self.assertGreater(r['economic'],1)
    def test_stop_only(self):
        c=candidate((((),F(1)),),())
        r=self.go(c);self.assertEqual(r['maximum'],1)
        self.assertIn('custo econômico permanece',cash_report(dict(unit='Chaos',candidates=[r])))
