import unittest,threading
from fractions import Fraction as F
from test_craft_pool import mod
from craft_target import compare,goal_groups,search_stats,report
from craft_sequence import SearchLimit
class TargetTests(unittest.TestCase):
    def setUp(self):
        self.b={k:dict(name=k,item_class='Bow',domain='item',tags=[tag],implicits=[],release_state='released') for k,tag in [('B','ring'),('C','bow')]}
        self.m={'a':mod('prefix','a'),'x':mod('prefix','x'),'y':mod('suffix','y'),'z':mod('suffix','z'),'x2':mod('prefix','x',level=60),'bad':mod('suffix','bad',weight=100)}
        self.m['x2']['stats']=[dict(id='x',min=2,max=3)]
        self.c=[dict(base='B',ilvl=70,existing=['a'],price=2),dict(base='B',ilvl=40,existing=['a'],price=1)]
    def go(self,**kw):return compare(**(dict(bases=self.b,mods=self.m,candidates=self.c,goals=[('x',1),('y',1)],costs={'add':1},budget=4,game='PoE 2',confirmed=True,horizon=2)|kw))
    def test_alternative_tiers(self):
        self.assertEqual(goal_groups(self.b,self.m,'B',70,['a'],[('x',1)]),(('x','x2'),))
        self.assertEqual(goal_groups(self.b,self.m,'B',70,['a'],[('x',2)]),(('x2',),))
    def test_budget_and_front(self):
        rows,front,issues=self.go();self.assertFalse(issues);self.assertEqual(len(rows),2);self.assertGreater(rows[0].chance,rows[1].chance);self.assertEqual(len(front),2)
        for c in rows:self.assertLessEqual(c.max_capital,4);self.assertEqual(c.restart,c.attempt/c.chance)
    def test_threshold_not_max(self):
        with self.assertRaises(ValueError):goal_groups(self.b,self.m,'B',40,['a'],[('x',2)])
    def test_unavailable_base(self):
        rows,_,issues=self.go(candidates=[dict(base='C',ilvl=70,existing=['a'],price=2)]);self.assertFalse(rows);self.assertIn('pool estático',issues[0][1])
    def test_existing_success(self):
        rows,_,_=self.go(candidates=[dict(base='B',ilvl=70,existing=['x2','y'],price='2.3')]);self.assertEqual(rows[0].chance,1);self.assertEqual(rows[0].attempt,F(23,10))
    def test_hybrid(self):
        self.m['x2']['stats'].append(dict(id='y',min=1,max=1));rows,_,_=self.go(horizon=1);self.assertGreater(rows[0].chance,0)
    def test_no_false_probability(self):
        rows,_,_=self.go(horizon=1);self.assertTrue(all(c.chance==0 and c.restart is None for c in rows))
    def test_acquisition_budget(self):
        rows,_,issues=self.go(budget=0);self.assertFalse(rows);self.assertEqual(len(issues),2)
    def test_game_and_validation(self):
        for kw in ({'confirmed':False},{'game':'PoE 1','costs':{'replace':1}},{'goals':[('x',1),('x',2)]}):
            with self.assertRaises(ValueError):self.go(**kw)
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
    def test_search_and_report(self):
        self.assertTrue(search_stats(self.m,'x2'));self.assertIn('Pareto',report(*self.go(),'Chaos'))
    def test_discover_lowest(self):
        from craft_target import discover_bases
        rows,issues=discover_bases(self.b,self.m,'Bow',70,[('x',2),('y',1)])
        self.assertEqual(rows,(('B','B',60,('x2','y')),));self.assertEqual(issues[0][0],'C')
    def test_discover_group_conflict(self):
        from craft_target import discover_bases
        self.m['y']['groups']=['x']
        rows,issues=discover_bases(self.b,self.m,'Bow',70,[('x',1),('y',1)])
        self.assertFalse(rows);self.assertIn('grupos/slots',issues[0][1])
    def test_discover_cancel(self):
        from craft_target import discover_bases
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):discover_bases(self.b,self.m,'Bow',70,[('x',1)],cancel=e)
