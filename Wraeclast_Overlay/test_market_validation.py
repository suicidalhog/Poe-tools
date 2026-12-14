import unittest,tempfile,time,json
from pathlib import Path
from unittest.mock import Mock
import datahub as dh,market_validation as mv

class MarketValidation(unittest.TestCase):
    def test_cache_no_network_and_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            fetch=Mock(side_effect=AssertionError('network forbidden'));c=dh.Cache(Path(d)/'cache',fetch);backend='https://private.example/internal';now=time.time()-10;game='PoE 2';league='Test'
            for path,kind,data in [(dh.market_path(game),'leagues',[{'id':'test','name':league}]),(dh.market_path(game,'test','Currency'),'prices',{'core':{'primary':'Chaos'},'lines':[{'id':'div','primaryValue':100}],'items':[{'id':'div','name':'Divine Orb'}],'private':'not exported'})]:
                url=dh.backend_url(backend,path);c.write(url,dict(url=url,kind=kind,schema_version=1,checked=now,fetched=now,data=data))
            out=mv.inspect(c,backend,game,league,export=d);self.assertEqual(out['categories']['Currency']['count'],1);self.assertTrue(out['categories']['Currency']['recent']);self.assertEqual(out['categories']['UniqueWeapons']['status'],'sem cache');fetch.assert_not_called()
            raw=(Path(d)/out['public_export']).read_text();self.assertIn('Divine Orb',raw);self.assertNotIn('private',raw);self.assertNotIn(backend,json.dumps(out))
    def test_no_league(self):
        with tempfile.TemporaryDirectory() as d:
            c=dh.Cache(d);self.assertEqual(mv.inspect(c,'https://example.test','PoE 1','SSF')['status'],'Liga trade necessária');self.assertEqual(mv.inspect(c,'https://example.test','PoE 1','Test')['status'],'Sem lista de ligas')
    def test_sync_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            fetch=Mock(return_value=([{'id':'x','name':'Other'}],{}));c=dh.Cache(d,fetch);r=mv.inspect(c,'https://example.test','PoE 1','Test',True);self.assertEqual(r['status'],'Liga sem correspondência');fetch.assert_called_once()
