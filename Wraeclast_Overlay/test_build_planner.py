import unittest,json,random,tempfile
from pathlib import Path
import build_planner as bp
import storage
from test_intelligence import xml
from test_progression_plan import RAW,cat

def key(n,g='PoE 2',l='A'):return json.dumps([g,l,n])
def profile(raw,cost=2):return {'raw_pob':raw,'planner_cost':bp.cost_record(raw,cost)}
class BuildPlanner(unittest.TestCase):
    def rows(self,p,**kw):return bp.shortlist(p,'PoE 2','A','0_5',kw.pop('budget',5),**kw)
    def test_scope_budget_and_goals(self):
        p={key('Good'):profile(xml()),key('Other','PoE 1'):profile(xml()),key('OtherLeague',l='B'):profile(xml()),key('Expensive'):profile(xml(200),6),key('Weak'):profile(xml(50))}
        r=self.rows(p,min_dps=80,clazz='witch',asc='test');self.assertEqual([x['name'] for x in r['rows']],['Good']);self.assertEqual(len(r['excluded']),2)
    def test_stale_cost_and_missing(self):
        p=profile(xml());p['raw_pob']=xml(150);r=self.rows({key('Stale'):p,key('Missing'):{'raw_pob':xml()}});self.assertFalse(r['rows']);self.assertEqual(len(r['excluded']),2)
    def test_wrong_patch_and_config(self):
        p={key('Patch'):profile(xml().replace('0_5','0_6')),key('Config'):profile(xml().split('<Config>')[0]+'</PathOfBuilding>')};self.assertFalse(self.rows(p)['rows'])
    def test_duplicate_copies(self):
        p={key('B'):profile(xml()),key('A'):profile(xml())};r=self.rows(p);self.assertEqual([x['name'] for x in r['rows']],['A']);self.assertEqual(bp.draw(r['rows'],random.Random(3))['name'],'A')
        p[key('B')]=profile(xml(),3);self.assertFalse(self.rows(p)['rows'])
    def test_frontier(self):
        r=self.rows({key('A'):profile(xml(100,200),2),key('B'):profile(xml(90,190),3),key('C'):profile(xml(150,100),1)})['rows'];self.assertRaises(ValueError,bp.frontier,r);self.assertEqual({x['name'] for x in bp.frontier(r,True)},{'A','C'})
    def test_unknown_metrics_and_invalid_cost(self):
        self.assertFalse(self.rows({key('Invalid'):profile(xml('nan'))})['rows']);self.assertRaises(ValueError,bp.cost_record,xml(),0);self.assertRaises(ValueError,bp.draw,[])
    def test_audit_offline_and_topology(self):
        r=bp.audit(RAW);self.assertEqual(r['transitions'][0]['add'],3);self.assertFalse(r['transitions'][0]['blocks']);r=bp.audit(RAW,cat(),2,catalog_patch='v');self.assertEqual(sum(len(b) for b in r['transitions'][0]['blocks']),3)
    def test_audit_refund_duplicates(self):
        r=bp.audit(RAW.replace('nodes="1,2,3,4,5"','nodes="1,3,4"'),cat());self.assertEqual(r['transitions'][0]['remove'],1);self.assertIn('remoções',r['transitions'][0]['status']);r=bp.audit(RAW.replace('Level 20','Level 10'),cat());self.assertIn('duplicados',r['transitions'][0]['status'])
    def test_audit_unknown_and_mixed_patch(self):
        self.assertEqual(bp.audit(RAW.replace('Level 20','End'))['unknown'],['End']);self.assertIn('distintas',bp.audit(RAW.replace('treeVersion="v" nodes="1,2,3','treeVersion="w" nodes="1,2,3'))['transitions'][0]['status'])
    def test_catalog_patch_required(self):
        r=bp.audit(RAW,cat(),catalog_patch='wrong');self.assertFalse(r['transitions'][0]['blocks']);self.assertIn('não confirmado',r['transitions'][0]['status'])
    def test_conflicting_duplicate_over_budget(self):
        r=self.rows({key('A'):profile(xml(),2),key('B'):profile(xml(),20)});self.assertFalse(r['rows']);self.assertTrue(all('divergentes' in x[1] for x in r['excluded']))
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db.json';data={'profiles':{key('A'):profile(xml())}};storage.save(path,data);self.assertEqual(storage.read_db(path),data)
