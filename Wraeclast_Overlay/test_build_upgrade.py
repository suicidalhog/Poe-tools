import copy,json,unittest,xml.etree.ElementTree as ET
import build_upgrade as bu
import build_requirements as rq
import build_mix as bm
import build_variants as bv
import market_comparables as mc
import leveling_requirements as lr
from test_build_mix import fixture
import test_market_comparables as fm
from engine import pob_load
import intelligence as bi


def filled(raw,level=50,strength=30):
    d=rq.draft(raw,'PoE 2','Test');d['attributes']=dict(Level=level,Str=strength,Dex=100,Int=100)
    for k in d['requirements']:d['requirements'][k]=dict(Level=0,Str=0,Dex=0,Int=0)
    d['requirements']['item:Weapon 1']['Str']=50;d['requirements']['item:Ring 1']['Str']=45
    for r in d['resources'].values():r.update(capacity=100,minimum_free=10,groups={k:0 for k in r['groups']})
    return d

class Upgrade(unittest.TestCase):
    def setUp(self):
        r=ET.fromstring(fixture());r.find('./Items/Item[@id="4"]').text=fm.RAW;self.raw=ET.tostring(r,encoding='unicode');self.rows=bm.generate(self.raw,[x['id'] for x in bm.inspect(self.raw)],True);self.snapshot=mc.parse_snapshot(fm.fixture(),'PoE 2','Test',fm.NOW);self.doc=bu.draft(self.raw,self.rows,'PoE 2','Test',filled(self.raw));self.profile=json.dumps(['PoE 2','Test','Exile'])
        for r in self.rows[1:]:self.doc['candidates'][r['fingerprint']]=filled(r['raw_pob'],strength=50)
    def go(self,**kw):return bu.compare(**(dict(raw=self.raw,rows=self.rows,doc=self.doc,game='PoE 2',league='Test',budget=4,unit='Divine',confirmed=True,snapshot=self.snapshot,now=fm.NOW)|kw))
    def test_max_not_sum(self):
        a=rq.audit(self.raw,self.doc['baseline'],'PoE 2','Test',True);self.assertEqual(a['dimensions']['Str']['gap'],20);self.assertEqual(a['dimensions']['Str']['target'],50);self.assertIn('déficit de pelo menos 20',bu.brief(a))
    def test_draft_transfer_only_identity(self):
        d=bu.draft(self.raw,self.rows,'PoE 2','Test',filled(self.raw));row=next(r for r in self.rows if len(r['mix_edits'])==1 and r['mix_edits'][0]['target']=='Ring 1');a=d['candidates'][row['fingerprint']];self.assertIsNone(a['attributes']['Str']);self.assertEqual(a['attributes']['Level'],50);self.assertEqual(a['requirements']['item:Weapon 1']['Str'],50);self.assertIsNone(a['requirements']['item:Ring 1']['Str']);self.assertIsNone(a['resources']['Spirit']['capacity'])
    def test_price_and_pareto(self):
        a=self.go();ring=next(r for r in self.rows if len(r['mix_edits'])==1 and r['mix_edits'][0]['target']=='Ring 1');q=next(r for r in a['rows'] if r['fingerprint']==ring['fingerprint']);self.assertEqual(q['subtotal'],'3');self.assertTrue(q['within']);self.assertFalse(q['pareto']);self.assertEqual(q['changes']['Str'],(20,0));self.assertTrue(any(r['pareto'] is True for r in a['rows']));self.assertIn('Custos de gemas',bu.report(a))
    def test_no_prices_no_ranking(self):self.assertTrue(all(r['pareto'] is None for r in self.go(snapshot=None)['rows']))
    def test_budget_and_missing_prices(self):
        a=self.go(budget=1);self.assertTrue(any(r['within'] is False for r in a['rows']));self.assertTrue(all(r['pareto'] is None for r in a['rows'] if not r['price_complete']))
    def test_unknown_baseline_no_ranking(self):
        self.doc['baseline']['requirements']['item:Weapon 1']['Int']=None;self.assertTrue(all(r['pareto'] is None for r in self.go()['rows']))
    def test_worsening_resource(self):
        k=self.rows[1]['fingerprint'];self.doc['candidates'][k]['resources']['Spirit']['groups']['1']=100;r=self.go()['rows'][0];self.assertTrue(r['worsens']);self.assertIsNone(r['pareto'])
    def test_scope_level_and_confirmation(self):
        for kw in ({'confirmed':False},{'unit':'Chaos'},{'league':'Other'},{'now':fm.NOW+4000},{'rows':[dict(self.rows[1],hash='bad')]}):
            with self.assertRaises(ValueError):self.go(**kw)
        self.doc['candidates'][self.rows[1]['fingerprint']]['attributes']['Level']=51
        with self.assertRaises(ValueError):self.go()
    def test_partial_reserve_known_deficit(self):
        d=self.doc['baseline'];d['resources']['Spirit']['groups'].update({'1':100,'2':None});a=rq.audit(self.raw,d,'PoE 2','Test',True);self.assertEqual(a['dimensions']['Spirit']['gap'],10);self.assertEqual(a['dimensions']['Spirit']['unknown'],1)
    def test_craft_goals_and_refusal(self):
        m={'Str':{'stat_id':'test_global_strength','old_contribution':5}};args=(self.raw,self.doc['baseline'],'PoE 2','Test',m);self.assertEqual(bu.goals(*args,True),(('test_global_strength',25),));self.assertRaises(ValueError,bu.goals,*args,False)
        for bad in ({'Level':m['Str']},{'Str':m['Str']|{'old_contribution':31}},{'Str':m['Str']|{'stat_id':'bad;id'}}):self.assertRaises(ValueError,bu.goals,*args[:4],bad,True)
        self.doc['baseline']['requirements']['item:Ring 1']['Str']=None;self.assertRaises(ValueError,bu.goals,*args,True)
    def test_publication(self):
        v=bu.record(self.profile,self.raw,self.go(),self.snapshot,1,fm.NOW);self.assertIn('UPGRADES POR DÉFICITS',bu.current(v,self.profile,self.raw,1,fm.NOW));self.assertIsNone(bu.current(v,self.profile,self.raw,2,fm.NOW));self.assertIsNone(bu.current(v,self.profile,self.raw,1,fm.NOW+4000));self.assertIsNone(bu.current(v,self.profile,self.raw.replace('Old Wand','X'),1,fm.NOW))

class Stages(unittest.TestCase):
    def raw(self):
        r=ET.fromstring(fixture());tree=r.find('Tree');tree.set('activeSpec','2');tree.find('Spec').set('title','Level 10');ET.SubElement(tree,'Spec',treeVersion='0_5',title='Level 20',nodes='1,2');
        for parent,tag in [('Items','ItemSet'),('Skills','SkillSet')]:
            r.find(parent).set('active'+tag,'2')
            for i,s in enumerate(r.findall('./'+parent+'/'+tag),1):s.set('title','Level '+str(i*10))
        return ET.tostring(r,encoding='unicode')
    def test_select_current_stage(self):
        raw=self.raw();text,doc,labels=lr.stage(raw,15,'PoE 2','Test');self.assertEqual(doc['attributes']['Level'],15);self.assertEqual(pob_load(text)['slots']['Weapon 1'],'Old Wand');self.assertEqual(set(labels.values()),{'Level 10'});self.assertFalse(bi.snapshot(text)['stats']);self.assertEqual(bi.snapshot(raw)['stats']['FullDPS'],100);self.assertNotEqual(bv.fingerprint(raw),bv.fingerprint(text))
    def test_invalid_or_ambiguous_stage(self):
        raw=self.raw();self.assertRaises(ValueError,lr.stage,raw,1,'PoE 2','Test');self.assertRaises(ValueError,lr.stage,raw.replace('Level 20','Level 10'),15,'PoE 2','Test');self.assertRaises(ValueError,lr.stage,raw.replace('title="Level 10"','title="Early"'),15,'PoE 2','Test')
