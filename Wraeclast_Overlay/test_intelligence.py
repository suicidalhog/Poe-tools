import unittest, tempfile, json
from pathlib import Path
import intelligence as bi, storage

def xml(dps=100,ehp=200,extra='',level='80',config='true'):
    return f'<PathOfBuilding><Build className="Witch" ascendClassName="Test" level="{level}"><PlayerStat stat="FullDPS" value="{dps}"/><PlayerStat stat="TotalEHP" value="{ehp}"/>{extra}</Build><Tree><Spec treeVersion="0_5"/></Tree><Config><Input name="test" boolean="{config}"/></Config></PathOfBuilding>'
class TestIntelligence(unittest.TestCase):
    def test_snapshot(self):
        s=bi.snapshot(xml()); self.assertEqual(s['stats']['FullDPS'],100);self.assertEqual(s['patch'],'0_5');self.assertTrue(s['config'])
    def test_positional_active_spec(self):
        raw=xml().replace('<Tree><Spec treeVersion="0_5"/></Tree>','<Tree activeSpec="2"><Spec treeVersion="old"/><Spec treeVersion="new"/></Tree>')
        self.assertEqual(bi.snapshot(raw)['patch'],'new');self.assertEqual(bi.snapshot(raw.replace('activeSpec="2"','activeSpec="9"'))['patch'],'')
        self.assertEqual(bi.snapshot(raw.replace('treeVersion="old"','id="2" treeVersion="old"'))['patch'],'')
    def test_missing_and_conflict(self):
        s=bi.snapshot(xml('nan',200,'<PlayerStat stat="TotalEHP" value="20"/>')); self.assertEqual(s['stats'],{})
    def test_rank_budget_and_reference(self):
        a=bi.snapshot(xml()); x=bi.candidate(xml(140,220),a,'A',2,True); y=bi.candidate(xml(200,250),a,'B',10,True)
        self.assertEqual(bi.rank(a,[x,y],3,'DPS')[0][1]['name'],'A'); self.assertEqual(bi.rank(a,[x,y],10,'DPS')[0][1]['name'],'A'); self.assertFalse(bi.rank(bi.snapshot(xml(101)),[x,y],10,'DPS'))
    def test_not_confirmed(self):
        a=bi.snapshot(xml());x=bi.candidate(xml(200),a,'A',1,False);self.assertFalse(bi.rank(a,[x],100,'DPS'))
    def test_unknown_percent(self):
        a=bi.snapshot(xml(0));x=bi.candidate(xml(200,400),a,'A',1,True);self.assertFalse(bi.rank(a,[x],100,'Balanceado'));self.assertTrue(bi.rank(a,[x],100,'EHP'))
    def test_compare_config(self):self.assertIn('config diferente',bi.compare_warnings(bi.snapshot(xml()),bi.snapshot(xml(config='false'))))
    def test_invalid_inputs(self):
        a=bi.snapshot(xml());self.assertRaises(ValueError,bi.candidate,xml(),a,'A',1,True);self.assertRaises(ValueError,bi.candidate,xml(200),a,'A',float('inf'),True);self.assertRaises(ValueError,bi.farm_entry,'Map',0,1,1)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'b.xml';i=Path(d)/'i.txt';i.write_text('Rarity: Rare');
            a=bi.cli_commands('PoE 1','eval',p,'abc','Ring 1',i);b=bi.cli_commands('PoE 2','eval',p,'abc','Ring 1',i)
            self.assertIn('--target',a[0]);self.assertIn('--file',a[1]);self.assertIn('--slot',b[0]);self.assertIn('Rarity: Rare',b[1]);self.assertNotIn('--apply',a[1]+b[1]);self.assertRaises(ValueError,bi.cli_commands,'PoE 1','spirit',p,'abc')
    def test_farm(self):
        entries=[bi.farm_entry('Map',30,10,2),bi.farm_entry('Boss',90,5,3)];self.assertEqual(bi.farm_summary(entries),(120,15,5,10,5));self.assertIsNone(bi.farm_summary([])[-1])
    def test_storage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'p.json';a=bi.snapshot(xml()); key=json.dumps(['PoE 2','Standard','A']);db={'profiles':{key:{'upgrades':[bi.candidate(xml(200),a,'A',1,True)],'upgrade_unit':'Divine','farm':[bi.farm_entry('Map',30,10,2)],'farm_unit':'Divine'}}};storage.save(p,db);self.assertEqual(storage.read_db(p),db)
if __name__=='__main__':unittest.main()
