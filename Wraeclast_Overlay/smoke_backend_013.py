"""Local HTTP integration with synthetic upstream. Never contacts the internet."""
import tempfile,time,threading
from http.server import HTTPServer
from urllib.error import HTTPError
from pathlib import Path
import datahub as dh
from economy_backend import Backend,UpstreamPause
from market_history import History
from market_sync import collect

with tempfile.TemporaryDirectory() as d:
    calls=[]
    def upstream(url,headers):
        assert url.startswith('https://poe.ninja/');calls.append(url)
        if url.endswith('/leagues'):return [{'id':'fixture','name':'Test'}],{}
        if 'type=Currency' in url:return {'core':{'primary':'chaos','items':[{'id':'div','name':'Divine Orb'}]},'lines':[{'id':'div','primaryValue':100}]},{}
        raise HTTPError(url,429,'fixture',{'Retry-After':'7200'},None)
    with HTTPServer(('127.0.0.1',0),Backend) as server:
        server.cache=dh.Cache(Path(d)/'upstream',fetch=UpstreamPause(upstream));server.ua='Fixture';server.token=''
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            backend='http://127.0.0.1:'+str(server.server_port);client=dh.Cache(Path(d)/'client');history=History(Path(d)/'db.sqlite');r=collect(client,history,backend,'PoE 2','Test','Essences','Currency')
            assert len(calls)==3 and len(r['quotes'])==1 and any('429' in s for s in r['summary']),r
            saved=history.latest('PoE 2','Test');assert saved[0]['price']==100
            up=server.cache.read('https://poe.ninja'+dh.market_path('PoE 2','fixture','Currency'));assert saved[0]['stamp']==up['fetched']
            try:dh.request_json(backend+dh.market_path('PoE 2','fixture','Runes'))
            except HTTPError as e:assert e.code==429;e.close()
            else:raise AssertionError('expected 429')
            assert len(calls)==3
        finally:server.shutdown();t.join(3)
print('HTTP local: backend, provenance, history, shared 429 pause OK (fixtures)')
