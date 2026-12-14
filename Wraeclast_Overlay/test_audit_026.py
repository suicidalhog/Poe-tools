import unittest
from test_intelligence import xml
import engine_metrics as em
from engine import pob_load
import suite_tools as st

class Audit026(unittest.TestCase):
    def test_metrics_supported(self):
        self.assertEqual(em.metrics({'stats':{'full_dps':123,'total_ehp':456,'ES':8,'FireResist':-20}}),{'FullDPS':123,'TotalEHP':456,'EnergyShield':8,'FireResist':-20})
    def test_metrics_unknown_or_incomplete(self):
        for v in ({'FullDPS':1},{'result':{'FullDPS':1,'TotalEHP':2}},{'FullDPS':True,'TotalEHP':1},{'FullDPS':1,'TotalEHP':-1},{'FullDPS':float('nan'),'TotalEHP':3}):self.assertEqual(em.metrics(v),{})
    def test_metrics_conflict(self):
        self.assertEqual(em.metrics({'FullDPS':1,'stats':{'full_dps':2,'TotalEHP':3}}),{})
    def test_record_isolation(self):
        r=em.record('scope',xml(),{'FullDPS':10,'TotalEHP':30},100)
        self.assertEqual(em.current(r,'scope',xml(),101)['FullDPS'],10)
        for p,b,t in [('other',xml(),101),('scope',xml(123),101),('scope',xml(),3701),('scope',xml(),99)]:self.assertIsNone(em.current(r,p,b,t))
    def test_do_not_mix_metrics(self):
        raw=xml(extra='<PlayerStat stat="FireResist" value="60"/>');snap,checks=st.build_report(raw,75,0,100,100,calculated={'FullDPS':200,'TotalEHP':300})
        self.assertNotIn('FireResist',snap['stats']);self.assertIsNone(checks[0][3]);self.assertEqual(checks[-1][3],0)
    def test_active_skill_set(self):
        raw='<PathOfBuilding><Build className="Witch"/><Skills activeSkillSet="2"><SkillSet id="1"><Skill><Gem nameSpec="Old"/></Skill></SkillSet><SkillSet id="2"><Skill><Gem nameSpec="Active"/></Skill><Skill enabled="false"><Gem nameSpec="Disabled"/></Skill></SkillSet></Skills></PathOfBuilding>'
        self.assertEqual(pob_load(raw)['groups'],['Active']);self.assertEqual(pob_load(raw.replace('activeSkillSet="2"','activeSkillSet="7"'))['groups'],[])
    def test_ambiguous_equipment(self):
        raw='<PathOfBuilding><Build/><Items activeItemSet="7"><Item id="1">A</Item><ItemSet id="1"><Slot name="Ring 1" itemId="1"/></ItemSet></Items></PathOfBuilding>'
        self.assertEqual(pob_load(raw)['slots'],{});self.assertEqual(pob_load(raw.replace('activeItemSet="7"','activeItemSet="1"'))['slots'],{'Ring 1':'A'})

class LibraryAudit(unittest.TestCase):
    def test_import_many_and_scope(self):
        import json,build_roulette as br
        p={json.dumps(['PoE 2','A','Existing']):{'raw_pob':xml()}}
        new,errors=br.import_library(p,'PoE 2','A',[('Duplicate',xml()),('New',xml(200)),('Invalid','bad')]);self.assertEqual(len(new),1);self.assertEqual(len(errors),1);self.assertEqual(len(p),1)
        self.assertEqual(len(br.candidates(dict(p,**new),'PoE 2','A')),2)
    def test_inherit_local_settings_not_character(self):
        import json,build_roulette as br
        scope=json.dumps(['PoE 2','A','Current']);p={scope:{'raw_pob':xml(),'brain':'trusted/local','logpath':'local/Client.txt','notes':'private'}}
        row=br.candidates(p,'PoE 2','A')[0];key,value=br.prepare_profile(p,scope,row)
        self.assertEqual(value['brain'],'trusted/local');self.assertEqual(value['logpath'],'local/Client.txt');self.assertNotIn('notes',value)
