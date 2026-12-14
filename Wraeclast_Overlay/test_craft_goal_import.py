import unittest,threading,tempfile,json
from pathlib import Path
from craft_goal_import import propose,read_rules,explicit_lines,report
from craft_sequence import SearchLimit
import test_craft_target as fixtures

def rule(ids,template,fmt=None,conds=None,handlers=None):
    n=len(ids);return {'ids':ids,'English':[{'string':template,'format':fmt or ['#']*n,'condition':conds or [{} for _ in ids],'index_handlers':handlers or [[] for _ in ids]}]}

class GoalImport(unittest.TestCase):
    def setUp(self):
        t=fixtures.TargetTests();t.setUp();self.b,self.m=t.b,t.m
        self.raw='Rarity: Rare\nExample\nB\nImplicits: 1\n99 increased x\n2 increased x\n+1 y'
        self.rules=[rule(['x'],'{0} increased x'),rule(['y'],'{0} y',['+#'])]
    def go(self,**kw):return propose(**(dict(raw=self.raw,bases=self.b,mods=self.m,rules=self.rules,digest='a'*64)|kw))
    def test_explicit_only(self):
        p=self.go();self.assertEqual(p.goals,(('x',2),('y',1)));self.assertFalse(p.unresolved);self.assertEqual(p.item_class,'Bow');self.assertIn('SHA256',report(p))
    def test_uppercase_pob_header(self):
        self.assertEqual(self.go(raw=self.raw.replace("Rarity: Rare","Rarity: RARE")).goals,(("x",2),("y",1)))
    def test_multiple_stats(self):
        p=self.go(raw='Rarity: Rare\nExample\nB\nImplicits: 0\nAdds 1 to 2',rules=[rule(['x','y'],'Adds {0} to {1}')]);self.assertEqual(p.goals,(('x',1),('y',2)))
    def test_ambiguous(self):
        p=self.go(rules=self.rules+[rule(['z'],'{0} increased x')]);self.assertEqual(p.goals,(('y',1),));self.assertIn('Ambíguo',p.unresolved[0][1])
    def test_duplicate(self):
        p=self.go(raw=self.raw+'\n3 increased x');self.assertEqual(p.goals,(('y',1),));self.assertEqual(len(p.unresolved),2)
    def test_handler_and_range(self):
        p=self.go(raw=self.raw.replace('2 increased x','{range:0.5}(1-2) increased x'),rules=[self.rules[0],rule(['y'],'{0} y',['+#'],handlers=[['negate']])]);self.assertFalse(p.goals);self.assertEqual(p.skipped,1)
    def test_condition(self):
        p=self.go(rules=[rule(['x'],'{0} increased x',conds=[{'min':3}]),self.rules[1]]);self.assertEqual(p.goals,(('y',1),))
    def test_no_missing_pool(self):
        p=self.go(rules=[rule(['absent'],'{0} increased x'),self.rules[1]]);self.assertEqual(p.goals,(('y',1),))
    def test_reject_special_and_no_boundary(self):
        for raw in (self.raw+'\nCorrupted',self.raw.replace('Implicits: 1',''),self.raw.replace('Rare','Unique')):
            with self.assertRaises(ValueError):self.go(raw=raw)
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaises(SearchLimit):self.go(cancel=e)
    def test_file_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'stat_translations.json';p.write_text(json.dumps(self.rules));r,h=read_rules(p);self.assertEqual(r,self.rules);self.assertEqual(len(h),64)
