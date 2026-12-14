import unittest,random
from test_build_roulette import k,p
import build_roulette as br
class RouletteFilters(unittest.TestCase):
    def test_exclusion(self):
        rows=br.ideas('PoE 2');self.assertTrue(rows)
        self.assertFalse(any(x['clazz']=='Witch' for x in br.filter_choices(rows,excluded_classes=['witch'])))
        self.assertFalse(any(x['asc']=='Titan' for x in br.filter_choices(rows,excluded_asc=['TITAN'])))
    def test_unknown_stats(self):self.assertFalse(br.filter_choices(br.ideas('PoE 2'),min_dps='1'))
    def test_stats(self):
        rows=[dict(id='a',clazz='a',asc='b',stats={'FullDPS':100,'TotalEHP':20}),dict(id='b',clazz='a',asc='b',stats={'FullDPS':300})]
        self.assertEqual([r['id'] for r in br.filter_choices(rows,min_dps='100',min_ehp='10')],['a'])
    def test_shortlist(self):
        rows=br.ideas('PoE 2');out=br.shortlist(rows+rows,3,random.Random(1),avoid=[rows[0]['id']]);self.assertEqual(len({r['id'] for r in out}),3);self.assertNotIn(rows[0],out)
        self.assertEqual(len(br.shortlist(rows[:1],3,random.Random(1),avoid=[rows[0]['id']])),1)
    def test_accepted_ids_scoped(self):
        profiles={k('A'):p()};s=br.candidates(profiles,'PoE 2','A')[0];key,new=br.prepare_profile(profiles,k('A'),s);profiles[key]=new
        self.assertIn(s['id'],br.played_ids(profiles,'PoE 2','A'));self.assertFalse(br.played_ids(profiles,'PoE 2','B'))
    def test_idea_history(self):
        s=br.ideas('PoE 2','Witch')[0];raw=p()['raw_pob'].replace('ascendClassName="Test"','ascendClassName="Infernalist"');key,new=br.prepare_profile({},k('A'),s,raw);self.assertIn(s['id'],br.played_ids({key:new},'PoE 2','A'))
