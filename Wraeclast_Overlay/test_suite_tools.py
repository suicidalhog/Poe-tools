import unittest, tempfile, json, random
from pathlib import Path
import suite_tools as st, intelligence as bi
from test_intelligence import xml

TREE='<PathOfBuilding><Build/><Tree><Spec title="Level 10" treeVersion="v" nodes="1,2"/><Spec title="Level 20" treeVersion="v" nodes="2,3,4"/></Tree></PathOfBuilding>'
class Suite(unittest.TestCase):
    def test_doctor_unknown(self):
        snap,rows=st.build_report(xml(extra='<PlayerStat stat="FireResist" value="60"/>'))
        self.assertEqual(rows[0],('FireResist',60,75,15));self.assertIsNone(rows[1][3])
    def test_doctor_user_targets(self):
        _,rows=st.build_report(xml(),0,0,300,0);self.assertEqual(rows,[('TotalEHP',200,300,100)])
    def test_upgrade_guard(self):
        base=bi.snapshot(xml());x=bi.candidate(xml(140,180),base,'A',1,True);y=bi.candidate(xml(120,210),base,'B',1,True)
        self.assertEqual(st.upgrade_screen(base,[x,y],3,'DPS')[0][1]['name'],'B')
        self.assertEqual(st.upgrade_screen(base,[x,y],3,'DPS',11)[0][1]['name'],'A')
    def test_library_scope_and_cost(self):
        def p(g,l,c):return json.dumps([g,l,c])
        profiles={p('PoE 2','A','One'):{'raw_pob':xml(),'library_cost':2,'library_cost_unit':'Divine'},p('PoE 2','A','Two'):{'raw_pob':xml()},p('PoE 1','A','Wrong'):{'raw_pob':xml()},p('PoE 2','B','Wrong2'):{'raw_pob':xml()}}
        self.assertEqual(len(st.library(profiles,'PoE 2','A')),2)
        rows=st.library(profiles,'PoE 2','A','witch',90,100,2);self.assertEqual(st.draw_build(rows,random.Random(1))['name'],'One');self.assertFalse(st.library(profiles,'PoE 2','A',budget=1))
    def test_library_empty(self):self.assertRaises(ValueError,st.draw_build,[])
    def test_tree_actual_links_only(self):
        cat={'nodes':{'1':{'name':'A','out':['2','9']},'2':{'name':'B','out':['3']},'3':{'name':'C','in':['2']},'9':{'out':['1']}}}
        g=st.tree_graph(TREE,0,1,cat);self.assertEqual(g['edges'],[('1','2'),('2','3')]);self.assertEqual(g['missing'],['4']);self.assertEqual(g['diff']['add'],['3','4']);self.assertEqual(len(set(st.graph_layout(g).values())),3)
    def test_tree_mismatched_version(self):self.assertRaises(ValueError,st.tree_graph,TREE.replace('treeVersion="v" nodes="2','treeVersion="w" nodes="2'),0,1,{'nodes':{}})
    def test_filter_show_only(self):
        s=st.generate_filter('Iron Ring\nGold Ring\nIron Ring',80);self.assertIn('BaseType == "Iron Ring" "Gold Ring"',s);self.assertIn('ItemLevel >= 80',s);self.assertNotIn('Hide',s);self.assertTrue(s.endswith('Show\n'))
    def test_filter_original_and_injection(self):
        original='Hide\n    BaseType "Scroll of Wisdom"\n';self.assertTrue(st.generate_filter('Iron Ring',0,original).endswith(original));self.assertRaises(ValueError,st.generate_filter,'A"\nHide');self.assertRaises(ValueError,st.generate_filter,'A',2.5)
    def test_export_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.filter';st.export_filter(p,'Show\n');self.assertRaises(FileExistsError,st.export_filter,p,'Hide');self.assertEqual(p.read_text(),'Show\n')
    def test_reward_budget_risk(self):
        rows=st.reward_rank('A;2;10;50\nB;3;4;100\nC;6;100;100',5);self.assertEqual([r['name'] for r in rows],['A','B']);self.assertEqual(rows[0]['net'],3);self.assertEqual(rows[0]['risk'],.5)
    def test_reward_invalid(self):
        for x in ('A;1;2;101','A;1;2;50\nA;1;3;50','A;nan;2;50',''):
            self.assertRaises(ValueError,st.reward_rank,x,10)
    def test_farm_warning(self):
        e=bi.farm_entry('Map',30,10,2);self.assertEqual(st.farm_advice([e])[0][-1],'amostra curta');self.assertEqual(st.farm_advice([e]*5)[0][-1],'histórico observado')
    def test_local_advisor_unknown(self):
        report=st.local_advice(xml(),[],5,'DPS',[],'Unknown map mod');self.assertIn('desconhecida',report);self.assertIn('segurança não confirmada',report);self.assertIn('bloqueios de lançamento',report)
