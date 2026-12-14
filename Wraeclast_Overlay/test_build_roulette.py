import unittest,json,random
from test_intelligence import xml
import build_roulette as br
import build_planner as bp
import intelligence as bi

def k(name,g='PoE 2',l='A'):return json.dumps([g,l,name],ensure_ascii=False)
def p(raw=None,cost=None):
    raw=raw or xml();r={'raw_pob':raw,'notes':'private','farm':[1]}
    if cost is not None:r['planner_cost']=bp.cost_record(raw,cost)
    return r
class Roulette(unittest.TestCase):
    def test_unknown_cost_default_and_scope(self):
        profiles={k('A'):p(),k('Other','PoE 1'):p(),k('League',l='B'):p(),k('Broken'):{'raw_pob':'bad'}}
        r=br.candidates(profiles,'PoE 2','A');self.assertEqual(len(r),1);self.assertIsNone(r[0]['cost']);self.assertFalse(br.candidates(profiles,'PoE 2','A',budget='10'))
    def test_filters_and_duplicate(self):
        profiles={k('A'):p(cost=2),k('B'):p(cost=2)}
        self.assertEqual(len(br.candidates(profiles,'PoE 2','A','witch','test','0_5','2')),1)
        self.assertFalse(br.candidates(profiles,'PoE 2','A',patch='wrong'));self.assertFalse(br.candidates(profiles,'PoE 2','A',budget='1'))
        profiles[k('B')]=p(cost=3);self.assertFalse(br.candidates(profiles,'PoE 2','A',budget='4'))
    def test_stale_cost(self):
        a=p(cost=2);a['raw_pob']=xml(200);self.assertFalse(br.candidates({k('A'):a},'PoE 2','A',budget='5'))
    def test_profile_payload(self):
        profiles={k('A'):p(cost=2)};s=br.draw(br.candidates(profiles,'PoE 2','A'),random.Random(1));key,new=br.prepare_profile(profiles,k('Current'),s)
        self.assertEqual(bi.snapshot(new['raw_pob'])['hash'],s['id']);self.assertEqual(new['build']['class'],s['clazz']);self.assertNotIn('notes',new);self.assertNotIn('farm',new);self.assertEqual(new['planner_cost']['value'],2);self.assertNotIn(key,profiles)
        profiles[key]=new;self.assertNotEqual(br.prepare_profile(profiles,k('Current'),s)[0],key)
    def test_stale_draw_and_scope(self):
        profiles={k('A'):p()};s=br.candidates(profiles,'PoE 2','A')[0];profiles[k('A')]=p(xml(200));self.assertRaises(ValueError,br.prepare_profile,profiles,k('Current'),s);self.assertRaises(ValueError,br.prepare_profile,profiles,k('Current',l='B'),s)
    def test_ideas_need_real_pob(self):
        s=br.draw(br.ideas('PoE 2','Witch'),random.Random(1));self.assertEqual(s['kind'],'idea');self.assertRaises(ValueError,br.prepare_profile,{},k('Current'),s);self.assertRaises(ValueError,br.prepare_profile,{},k('Current'),s,xml())
        raw=xml().replace('ascendClassName="Test"','ascendClassName="Infernalist"');self.assertEqual(br.prepare_profile({},k('Current'),s,raw)[1]['build']['asc'],'Infernalist')
    def test_no_repeat_filter(self):
        s=br.ideas('PoE 1')[0];self.assertNotIn(s,br.ideas('PoE 1',excluded=[s['id']]));self.assertRaises(ValueError,br.draw,[])
