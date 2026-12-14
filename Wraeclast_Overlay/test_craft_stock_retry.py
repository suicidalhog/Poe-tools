import unittest
from collections import defaultdict, Counter
from dataclasses import replace
from fractions import Fraction as F
from threading import Event
from craft_target import Candidate, compare
from craft_adaptive import Adaptive
from craft_recipe import Recipe
from craft_methods import materials
from craft_inventory import coverage, BENCH
from craft_stock_retry import evaluate, plan, report
from craft_retry import evaluate as original
from craft_sequence import SearchLimit
from test_craft_inventory import item


def scenario(joint, prices=None, price=1, prep=(), bench=()):
    prices=prices or {'add':2,'remove':2,'add_prefix':5,'bench':4}
    outcomes=defaultdict(F);bags=defaultdict(F);maximum=Counter()
    for reason,bag,p in joint:
        outcomes[reason,len(bag),sum((F(prices[a]) for a in bag),F())]+=p
        bags[bag]+=p;counts=Counter(n for a in bag for n in materials(a))
        for k,v in counts.items():maximum[k]=max(maximum[k],v)
    policy=Adaptive(Recipe(tuple((*k,p) for k,p in outcomes.items()),1),'add',(), 'chance',1,(),tuple(maximum.items()),tuple(bags.items()),joint)
    return Candidate('Bow',80,(),F(price),(),policy,preparation=prep,bench=bench)


def cov(c,items=(),game='PoE 2'):
    return coverage([c],dict(schema_version=1,game=game,league='Test',source='Fixture',items=list(items) or [item(99,'Other',1)]),game,'Test',True)

class StockRetryTests(unittest.TestCase):
    def go(self,c,items=(),budget=5,ordinary=None,omens=None,game='PoE 2',**kwargs):
        return evaluate(c,cov(c,items,game)['candidates'][0],ordinary if ordinary is not None else {'add':2,'remove':2},omens or {},budget,**kwargs)
    def test_consumed_only_once(self):
        c=scenario((('success',('add',),F(1,2)),('horizon',('add',),F(1,2))))
        r=self.go(c,[item(1,'Exalted Orb',1)])
        self.assertEqual((r['chance'],r['expected_spend'],r['maximum_spend'],r['expected_economic'],r['expected_stock_value'],r['expected_attempts']), (F(3,4),F(5,2),4,F(9,2),2,F(3,2)))
    def test_joint_not_independent(self):
        c=scenario((('success',('remove',),F(1,2)),('horizon',('add',),F(1,2))))
        d=scenario((('horizon',('remove',),F(1,2)),('success',('add',),F(1,2))))
        self.assertEqual(c.policy.recipe.probability,d.policy.recipe.probability)
        self.assertEqual(dict(c.policy.action_paths),dict(d.policy.action_paths))
        r=self.go(c,[item(1,'Exalted Orb',1)],budget=4);s=self.go(d,[item(1,'Exalted Orb',1)],budget=4)
        self.assertEqual((r['chance'],r['expected_spend'],r['maximum_spend']),(F(3,4),F(7,2),4))
        self.assertEqual(s['chance'],F(1,2))
    def test_no_stock_matches_original(self):
        c=scenario((('success',('add',),F(1,3)),('horizon',('add','remove'),F(2,3))))
        a=self.go(c,budget=15);b=original(c.policy.recipe,c.price,15)
        for k in ('chance','expected_spend','expected_attempts','reserve'):self.assertEqual(a[k],b[k])
    def test_preparation_each_retry(self):
        c=scenario((('success',(),F(1,2)),('horizon',(),F(1,2))),price=3,prep=('Greater Essence of Example','x',F(2)))
        r=self.go(c,[item(1,'Greater Essence of Example',1,'Essences')],budget=4)
        self.assertEqual((r['chance'],r['expected_spend'],r['expected_economic']),(F(3,4),F(5,2),F(9,2)))
    def test_omen_two_materials(self):
        c=scenario((('success',('add_prefix',),F(1)),))
        r=self.go(c,[item(1,'Exalted Orb',1),item(2,'Omen of Sinistral Exaltation',1,'Ritual')],budget=1,omens={'add_prefix':3})
        self.assertEqual((r['chance'],r['expected_spend'],r['expected_economic']),(1,1,6))
    def test_bench_not_stock(self):
        c=scenario((('success',('bench',),F(1)),),bench=('x',F(4)))
        r=self.go(c,[item(1,BENCH,8)],budget=4,game='PoE 1')
        self.assertEqual((r['chance'],r['expected_spend'],r['reserve']),(0,0,5))
    def test_zero_cost_finite(self):
        c=scenario((('horizon',(),F(1)),),price=0)
        self.assertEqual(self.go(c,budget=0,attempts=3)['expected_attempts'],3)
    def test_missing_joint(self):
        c=scenario((('success',('add',),F(1)),));c=replace(c,policy=replace(c.policy,outcome_paths=()))
        self.assertFalse(plan([c],cov(c),{'add':2},{},'Chaos',5)['candidates'][0]['available'])
    def test_wrong_prices(self):
        c=scenario((('success',('add',),F(1)),))
        with self.assertRaises(ValueError):self.go(c,ordinary={'add':3})
    def test_cancel(self):
        c=scenario((('success',('add',),F(1)),));e=Event();e.set()
        with self.assertRaises(SearchLimit):self.go(c,cancel=e)
    def test_real_policy_joint(self):
        from test_craft_pool import mod
        b={'B':dict(name='Bow',item_class='Bow',domain='item',tags=['ring'],implicits=[],release_state='released')}
        m={k:mod('prefix' if k in 'ac' else 'suffix',k,100) for k in 'abcd'}
        rows,_,issues=compare(b,m,[dict(base='B',ilvl=70,existing=['a','b'],price=1)],[('c',1)],{'add':2,'remove':3},8,game='PoE 2',confirmed=True,horizon=3)
        self.assertFalse(issues);self.assertTrue(rows[0].policy.outcome_paths)
        x=plan(rows,cov(rows[0],[item(1,'Exalted Orb',2)]),{'add':2,'remove':3},{},'Chaos',8)
        self.assertTrue(x['candidates'][0]['available']);self.assertIn('REINÍCIOS COM ESTOQUE FINITO',report(x))

if __name__=='__main__':unittest.main()
