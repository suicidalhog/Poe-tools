import unittest, tempfile, time, json, os, gzip
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch
import datahub as d, progress as p, economy_backend as b

TREE={'nodes':{'10':{'name':'Life','stats':['+10 maximum Life']}}}
XML='<PathOfBuilding><Build level="80"/><Tree><Spec title="Level 10" nodes="1,2,2" treeVersion="a"/><Spec title="Level 20" nodes="1,2,3" treeVersion="a"/><Spec title="Final" nodes="1,2,3,4"/></Tree><Skills><Skill><Gem nameSpec="Fireball"/><Gem nameSpec="Support"/></Skill></Skills></PathOfBuilding>'
class Progress(unittest.TestCase):
    def test_stages(self):
        r=p.stages(XML);self.assertEqual([s['level'] for s in r],[10,20,None]);self.assertEqual(r[0]['nodes'],['1','2']);self.assertIn('Próximo estágio: Level 20',p.stage_report(XML,15));self.assertIn('Fireball + Support',p.stage_report(XML,15))
    def test_no_level_guess(self):self.assertIsNone(p.stages('<PathOfBuilding><Tree><Spec title="3.25"/></Tree></PathOfBuilding>')[0]['level'])
    def test_log(self):self.assertEqual(p.log_events('You have entered The Beach.\nHero (Witch) is now level 8\nOther (Witch) is now level 99','Hero'),('The Beach',8))
    def test_log_tail(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'Client.txt';f.write_text('You have entered Old.\n');tail=p.LogTail();self.assertEqual(tail.read(f,'Hero'),(None,None))
            with f.open('a') as w:w.write('You have entered New.')
            self.assertEqual(tail.read(f,'Hero'),(None,None))
            with f.open('a') as w:w.write('\n')
            self.assertEqual(tail.read(f,'Hero'),('New',None))
    def test_ranking_weighted(self):
        r=p.atlas_rank([{'name':'A','minutes':30,'loot':4,'cost':1},{'name':'A','minutes':90,'loot':4,'cost':1}]);self.assertEqual(r[0],('A',2,120,6,3))
    def test_map_flags(self):
        raw='Monsters reflect 18% of Elemental Damage\nPlayers cannot Regenerate Life\nMonstros causam dano extra';r=p.map_inspect(raw,{'elemental':True});self.assertEqual(r[0][0],'RISCO');self.assertEqual(r[1][0],'REVISAR');self.assertEqual(r[2][0],'RISCO')
    def test_map_custom(self):self.assertEqual(p.map_inspect('Dano de Caos',{},'dano de caos')[0][1],'Regra personalizada')
    def test_map_unknown(self):self.assertEqual(p.map_inspect('unknown affix',{}),[])
class DataHub(unittest.TestCase):
    def test_catalog(self):self.assertIn('atlas',d.catalog('PoE 1'));self.assertNotIn('atlas',d.catalog('PoE 2'));self.assertIn('skill_gems',d.catalog('PoE 2')['gems'])
    def test_cache_ttl(self):
        calls=[]
        with tempfile.TemporaryDirectory() as t:
            c=d.Cache(t,lambda u,h:(calls.append(h) or TREE,{'ETag':'x'}));u='https://example.com/tree';self.assertEqual(c.get(u,'tree',900)[1],'atualizado');self.assertEqual(c.get(u,'tree',900)[1],'cache');self.assertEqual(len(calls),1)
            self.assertEqual(d.Cache(t).read(u)['data'],TREE)
    def test_304(self):
        with tempfile.TemporaryDirectory() as t:
            c=d.Cache(t,lambda u,h:(TREE,{'ETag':'x'}));u='https://example.com/tree';old,_=c.get(u,'tree',0)
            def f(u,h):self.assertEqual(h['If-None-Match'],'x');raise HTTPError(u,304,'not modified',{},None)
            c.fetch=f;new,state=c.get(u,'tree',0);self.assertIn('304',state);self.assertEqual(old['fetched'],new['fetched'])
    def test_bad_response_preserves(self):
        with tempfile.TemporaryDirectory() as t:
            c=d.Cache(t,lambda u,h:(TREE,{}));u='https://example.com/tree';c.get(u,'tree',0);c.fetch=lambda u,h:({'error':'oops'},{});v,s=c.get(u,'tree',0);self.assertEqual(v['data'],TREE);self.assertIn('antigo',s);self.assertIn('pausa',c.get(u,'tree',0)[1])
    def test_retry_after(self):
        with tempfile.TemporaryDirectory() as t:
            def f(u,h):
                error=HTTPError(u,429,'rate',{'Retry-After':'7200'},None)
                try:raise error
                finally:error.close()
            c=d.Cache(t,f);u='https://example.com/tree';self.assertIn('429',c.get(u,'tree',0)[1]);self.assertGreater(c.fail[u]-time.time(),7100)
    def test_origin_date(self):
        with tempfile.TemporaryDirectory() as t:
            stamp=time.time()-10000;c=d.Cache(t,lambda u,h:(TREE,{'X-Wraeclast-Fetched':str(stamp)}));v,s=c.get('https://example.com/tree','tree',0);self.assertEqual(v['fetched'],stamp);self.assertIn('antiga',s)
    def test_search(self):self.assertEqual(d.search_records('tree',TREE,'life')[0][0],'10')
    def test_unique_unit(self):self.assertEqual(d.unique_rows({'lines':[{'name':'A','primaryValue':1}]})[0]['unit'],'referência primária não identificada')
    def test_route_allowlist(self):
        self.assertEqual(b.route('/poe2/api/economy/leagues')[0],'PoE 2');self.assertEqual(b.route('/poe1/api/economy/exchange/current/overview?league=Standard&type=Currency')[2],'Currency')
        for url in ['/poe1/api/builds','/poe1/api/economy/exchange/current/overview?league=Standard&type=UniqueWeapons','https://evil.test/poe1/api/economy/leagues']:
            with self.assertRaises(ValueError):b.route(url)
    def test_backend_url(self):
        self.assertEqual(d.backend_url('http://127.0.0.1:8766','/abc'),'http://127.0.0.1:8766/abc')
        with self.assertRaises(ValueError):d.backend_url('http://example.com','/abc')
    def test_official_no_credentials(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(ValueError):d.official_character('PoE 2','Hero')
    def test_official_scope(self):
        with patch.dict(os.environ,{'WRAECLAST_GGG_TOKEN':'fixture','WRAECLAST_GGG_CLIENT_ID':'test','WRAECLAST_GGG_CONTACT':'test@example.invalid'}),patch('datahub.request_json',return_value=({'character':{'name':'Hero','level':8}},{})) as r:
            self.assertEqual(d.official_character('PoE 2','Hero')['level'],8);self.assertEqual(r.call_args.args[0],'https://api.pathofexile.com/character/poe2/Hero')
if __name__=='__main__':unittest.main()
