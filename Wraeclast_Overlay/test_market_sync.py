import unittest,time,tempfile,threading
from pathlib import Path
from unittest.mock import Mock
import market_sync as ms, datahub as dh, economy
from market_history import History

BACKEND='https://example.test'
GAME='PoE 2';LEAGUE='Fixture'

def payload():return {'core':{'primary':'chaos','items':[{'id':'div','name':'Divine Orb'}]},'lines':[{'id':'div','primaryValue':50}]}

class MarketSync(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=History(Path(self.tmp.name)/'history.db');self.cache=Mock();self.stamp=time.time()-5
        self.calls=[]
        def get(url,kind,ttl,headers):
            self.calls.append((url,kind,ttl));return {'data':[{'id':'test','name':LEAGUE}] if kind=='leagues' else payload(),'fetched':self.stamp},'fixture'
        self.cache.get.side_effect=get
    def collect(self,selected='Currency',market='Currency',**kwargs):return ms.collect(self.cache,self.db,BACKEND,GAME,LEAGUE,selected,market,**kwargs)
    def test_only_market_and_dedup(self):
        r=self.collect('Breach','Currency');self.assertEqual(len(self.calls),3);self.assertTrue(all('/api/economy/' in c[0] for c in self.calls));self.assertEqual(self.calls[-1][2],3600);self.assertEqual(len(self.db.latest(GAME,LEAGUE)),2);self.assertEqual(r['market'][0],'chaos');self.assertEqual(r['quotes'][0]['fetched'],self.stamp)
        self.collect('Breach');self.assertEqual(len(self.db.latest(GAME,LEAGUE)),2)
    def test_interval(self):
        self.assertEqual(ms.interval('PoE 1',15),900);self.assertEqual(ms.interval('PoE 2',15),3600);self.assertEqual(ms.interval('PoE 2',120),7200)
        for n in (0,1441,True,15.5):self.assertRaises(ValueError,ms.interval,GAME,n)
    def test_ssf(self):
        for league in ('SSF Standard','Solo Self-Found'):
            r=ms.collect(self.cache,self.db,BACKEND,GAME,league,'Currency','Currency');self.assertIn('SSF',r['summary'][0]);self.assertFalse(self.calls)
    def test_disabled_and_cancelled(self):
        stop=threading.Event();stop.set();self.collect(stop=stop);self.assertFalse(self.calls)
        ms.collect(self.cache,self.db,'',GAME,LEAGUE,'Currency','Currency');self.assertFalse(self.calls)
    def test_429_stops_categories(self):
        self.cache.get.side_effect=[({'data':[{'id':'test','name':LEAGUE}]},'fixture'),(None,'HTTP 429; sem cache')]
        r=self.collect('Breach','Runes');self.assertEqual(self.cache.get.call_count,2);self.assertIn('Coleta interrompida',r['summary'][-1]);self.assertFalse(r['quotes'])
    def test_partial_invalid_category(self):
        r=self.collect('NOT_SUPPORTED','Runes');self.assertEqual(len(r['quotes']),2);self.assertIn('NOT_SUPPORTED: ValueError',r['summary'])
    def test_unknown_league(self):
        r=ms.collect(self.cache,self.db,BACKEND,GAME,'Other','Currency','Currency');self.assertFalse(r['quotes']);self.assertEqual(len(self.calls),1)
    def test_doc_categories(self):
        for game,cat in [('PoE 1','Runegraft'),('PoE 1','Astrolabe'),('PoE 2','Breach'),('PoE 2','Verisium')]:self.assertIn('type='+cat,dh.market_path(game,'test',cat));self.assertIn(cat,economy.CATEGORIES[game])

class BackendPause(unittest.TestCase):
    def test_global_429(self):
        from economy_backend import UpstreamPause
        from urllib.error import HTTPError
        fetch=Mock(side_effect=[HTTPError('https://example.test',429,'rate',{'Retry-After':'7200'},None),({'ok':True},{})]);clock=Mock(return_value=10);guard=UpstreamPause(fetch,clock)
        for u in ('a','b'):
            with self.assertRaises(HTTPError) as e:guard(u,{})
            self.assertEqual(e.exception.code,429);e.exception.close()
        self.assertEqual(fetch.call_count,1);clock.return_value=7211;self.assertEqual(guard('b',{})[0],{'ok':True});self.assertEqual(fetch.call_count,2)
