import copy,json,unittest
import build_data as bd
import build_requirements as rq
import build_upgrade as bu
import build_mix as bm
import engine_metrics as em
import batch_engine as be
from test_build_mix import fixture
import test_build_upgrade as ft

class Data(unittest.TestCase):
    def setUp(self):
        self.raw=fixture().replace('nameSpec="Fireball"','nameSpec="Fireball" gemId="FixtureGem" level="1" quality="0"');self.rows=bm.generate(self.raw,[bm.inspect(self.raw)[0]['id']],True);self.doc=rq.draft(self.raw,'PoE 2','Test');self.cat=bd.catalog_draft(self.raw,'PoE 2');self.cat['source']='Synthetic version';self.key=next(iter(self.cat['gem_levels']));self.cat['gem_levels'][self.key]['levels']['1']['Int']=15;self.cat['gem_levels'][self.key]['levels']['2']=dict(Level=2,Str=None,Dex=None,Int=20)
    def merge(self,raw=None,cat=None,confirm=True):
        raw=raw or self.raw;return bd.merge(raw,rq.draft(raw,'PoE 2','Test'),cat or self.cat,'PoE 2','Test',confirm)
    def test_level_exact(self):
        d,m=self.merge();self.assertEqual(d['requirements']['gem:1:1']['Int'],15);self.assertEqual(m['filled'],1)
        d,m=self.merge(self.raw.replace('level="1" quality','level="2" quality'));self.assertEqual(d['requirements']['gem:1:1']['Int'],20);self.assertEqual(m['filled'],2)
    def test_no_name_or_quality_match(self):
        for raw in (self.raw.replace('gemId="FixtureGem"','gemId="Other"'),self.raw.replace('gemId="FixtureGem"',''),self.raw.replace('quality="0"','quality="20"'),self.raw.replace('level="1" quality','level="3" quality')):
            self.assertEqual(self.merge(raw)[1]['filled'],0)
    def test_bad_catalog(self):
        for cat in (self.cat|{'patch':'other'},self.cat|{'game':'PoE 1'},self.cat|{'schema_version':True}):self.assertRaises(ValueError,self.merge,cat=cat)
        self.assertRaises(ValueError,self.merge,confirm=False)
        d=copy.deepcopy(self.cat);d['gem_levels'][self.key]['levels']['2']['Int']=True;self.assertRaises(ValueError,self.merge,cat=d)
    def test_conflict_atomic(self):
        d=copy.deepcopy(self.doc);d['requirements']['gem:1:1']['Int']=99
        self.assertRaises(ValueError,bd.merge,self.raw,d,self.cat,'PoE 2','Test',True);self.assertEqual(d['requirements']['gem:1:1']['Int'],99)
    def test_cli_attributes_only(self):
        stats=em.metrics({'stats':{'FullDPS':10,'TotalEHP':20,'strength':45,'Dex':50.0,'Spirit':100}});d,n=bd.merge_cli(self.raw,self.doc,'PoE 2','Test',stats,True);self.assertEqual(n,2);self.assertEqual(d['attributes']['Str'],45);self.assertEqual(d['attributes']['Dex'],50);self.assertIsNone(d['resources']['Spirit']['capacity']);self.assertIsNone(d['attributes']['Level']);self.assertIsNone(self.doc['attributes']['Str'])
    def test_cli_invalid(self):
        for stats in ({'Str':True},{'Str':2.5},{'Str':-1}):self.assertRaises(ValueError,bd.merge_cli,self.raw,self.doc,'PoE 2','Test',stats,True)
        self.assertRaises(ValueError,bd.merge_cli,self.raw,self.doc,'PoE 2','Test',{'Str':5},False)
    def batch(self):
        def run(args,t):
            if args==['--version']:return 'synthetic'
            if '--help' in args:return '--offline --json --slot --target'
            if 'load' in args:return '{"ok":true}'
            return json.dumps({'FullDPS':123,'TotalEHP':456,'Str':50,'Dex':100,'Int':100})
        return be.evaluate('PoE 2',self.rows,run,True)
    def test_batch_fills_each(self):
        b=self.batch();doc=bu.draft(self.raw,self.rows,'PoE 2','Test');out,n=bd.merge_batch(self.raw,self.rows,doc,b,'PoE 2','Test',True,b['at']);self.assertEqual(n,6);self.assertEqual(out['baseline']['attributes']['Str'],50);self.assertEqual(next(iter(out['candidates'].values()))['attributes']['Int'],100)
    def test_batch_stale_and_wrong_scope(self):
        b=self.batch();self.assertRaises(ValueError,bd.batch_rows,self.raw,self.rows,b,'PoE 2',b['at']+3601);self.assertRaises(ValueError,bd.batch_rows,self.raw,self.rows,b,'PoE 1',b['at']);self.assertRaises(ValueError,bd.batch_rows,self.raw,self.rows,b|{'complete':False},'PoE 2',b['at'])
    def rank_inputs(self):
        b=self.batch();d=bu.draft(self.raw,self.rows,'PoE 2','Test',ft.filled(self.raw,strength=50));d['candidates']={r['fingerprint']:ft.filled(r['raw_pob'],strength=50) for r in self.rows[1:]};costs={r['fingerprint']:i+1 for i,r in enumerate(self.rows)};return b,d,costs
    def test_rank_complete(self):
        b,d,c=self.rank_inputs();r=bd.rank(self.raw,self.rows,d,b,c,'PoE 2','Test','Divine',4,True,b['at']);self.assertEqual([x['pareto'] for x in r['rows']],[True,False]);self.assertIn('RANKING CONJUNTO',bd.report(r))
    def test_rank_unknown_cost_and_deficit(self):
        b,d,c=self.rank_inputs();h=self.rows[1]['fingerprint'];c[h]=None;d['baseline']['requirements']['item:Weapon 1']['Str']=51;r=bd.rank(self.raw,self.rows,d,b,c,'PoE 2','Test','Divine',4,True,b['at']);self.assertTrue(all(x['pareto'] is None for x in r['rows']))
    def test_rank_cli_conflict(self):
        b,d,c=self.rank_inputs();d['baseline']['attributes']['Str']=60;self.assertRaises(ValueError,bd.rank,self.raw,self.rows,d,b,c,'PoE 2','Test','Divine',4,True,b['at'])
