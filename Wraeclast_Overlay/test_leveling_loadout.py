import unittest
from leveling_loadout import explicit_level,loadout,report
from progress import stage_report,stages

XML='''<PathOfBuilding><Build className="Witch" level="80"/><Tree><Spec title="Level 10" nodes="1" treeVersion="a"/><Spec title="Level 20" nodes="1,2" treeVersion="a"/></Tree>
<Items activeItemSet="3"><Item id="1">Rarity: Rare\nStarter Wand\nWand</Item><Item id="2">Rarity: Rare\nUpgrade Wand\nWand</Item><Item id="3">Rarity: Rare\nEndgame Wand\nWand</Item>
<ItemSet id="1" title="Level 10"><Slot name="Weapon 1" itemId="1"/></ItemSet><ItemSet id="2" title="Level 20"><Slot name="Weapon 1" itemId="2"/></ItemSet><ItemSet id="3" title="Final"><Slot name="Weapon 1" itemId="3"/></ItemSet></Items>
<Skills activeSkillSet="3"><SkillSet id="1" title="Level 10"><Skill><Gem nameSpec="Fireball" level="3"/><Gem nameSpec="Disabled" enabled="false"/></Skill><Skill enabled="false"><Gem nameSpec="Disabled group"/></Skill></SkillSet><SkillSet id="2" title="Level 20"><Skill><Gem nameSpec="Fireball" level="7"/><Gem nameSpec="Support"/></Skill></SkillSet><SkillSet id="3" title="Final"><Skill><Gem nameSpec="Endgame gem"/></Skill></SkillSet></Skills></PathOfBuilding>'''
class Leveling(unittest.TestCase):
    def test_explicit_level(self):
        for t in ('Level 20-30','lvl 20 to 30','Level 10 / 20','Level 20 Level 30','3.25','Level 101','Level 0'):
            self.assertIsNone(explicit_level(t),t)
        self.assertEqual(explicit_level('Nível: 20'),20)
    def test_current_next(self):
        x=loadout(XML,15);self.assertIn('Starter Wand',x['gear']['Weapon 1']);self.assertIn('Upgrade Wand',x['next_gear']['Weapon 1']);self.assertEqual(x['gems'],['Fireball (gem lvl 3)']);self.assertEqual(x['next_gems'],['Fireball (gem lvl 7) + Support']);self.assertEqual(len(x['changes']),1)
    def test_before_first(self):
        x=loadout(XML,1);self.assertIsNone(x['gear']);self.assertIsNotNone(x['next_gear']);self.assertEqual(x['changes'],[])
    def test_after_last(self):
        x=loadout(XML,100);self.assertIn('Upgrade Wand',x['gear']['Weapon 1']);self.assertIsNone(x['next_gear'])
    def test_ambiguous(self):
        x=loadout(XML.replace('title="Final"','title="Level 10"'),15);self.assertIsNone(x['gear']);self.assertIsNone(x['gems']);self.assertIn('ambíguo',x['gear_note'])
    def test_unlabelled_active(self):
        x=loadout(XML.replace('title="Level 10"','title="Early"').replace('title="Level 20"','title="Mid"'),15);self.assertIn('Endgame Wand',x['gear']['Weapon 1']);self.assertIn('sem nível',x['gear_note']);self.assertEqual(x['gems'],['Endgame gem'])
    def test_ambiguous_active(self):
        x=loadout(XML.replace('title="Level 10"','title="Early"').replace('title="Level 20"','title="Mid"').replace('activeItemSet="3"','activeItemSet="99"'),15);self.assertIsNone(x['gear'])
    def test_missing_item(self):
        with self.assertRaises(ValueError):loadout(XML.replace('itemId="1"','itemId="99"'),15)
    def test_duplicate_item(self):
        with self.assertRaises(ValueError):loadout(XML.replace('<Item id="2">','<Item id="1">'),15)
    def test_report(self):
        r=stage_report(XML,15);self.assertIn('Próximo estágio: Level 20',r);self.assertIn('Starter Wand',r);self.assertIn('Upgrade Wand',r);self.assertNotIn('Endgame gem',r);self.assertNotIn('Disabled',r);self.assertIn('não são requisitos',r)
    def test_tree_ambiguity(self):
        r=stage_report(XML.replace('title="Level 20" nodes','title="Level 10" nodes'),15);self.assertIn('Estágio de referência: ambíguo',r)
    def test_invalid_level(self):
        for n in (0,101,True,1.5):
            with self.assertRaises(ValueError):loadout(XML,n)
