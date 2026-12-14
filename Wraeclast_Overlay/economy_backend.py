"""Optional shared economy proxy. Run only under operator control; loopback by default.
Use a TLS reverse proxy with access controls for remote deployment. No game/account data.
"""
import os, json, hmac, time, re, math
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from urllib.error import HTTPError
from pathlib import Path
import datahub as dh, economy, storage

def route(path):
    p=urlsplit(path);m=re.fullmatch(r'/(poe[12])/api/economy/(leagues|exchange/current/overview|stash/current/item/overview)',p.path)
    if not m or p.netloc or p.scheme:raise ValueError('Endpoint não permitido')
    game='PoE 1' if m[1]=='poe1' else 'PoE 2';q=parse_qs(p.query,strict_parsing=True,max_num_fields=2)
    if m[2]=='leagues':
        if q:raise ValueError('Query não permitida')
        return game,None,'','leagues',dh.market_path(game)
    if set(q)!= {'league','type'} or any(len(v)!=1 for v in q.values()):raise ValueError('Parâmetros inválidos')
    l,cat=q['league'][0],q['type'][0];kind='unique' if m[2].startswith('stash') else 'exchange'
    return game,l,cat,kind,dh.market_path(game,l,cat,kind)

class UpstreamPause:
    """Shared per-backend 429 pause, not only per cached URL."""
    def __init__(self,fetch=dh.request_json,clock=time.monotonic,state=None,wall=time.time):
        self.fetch=fetch;self.clock=clock;self.wall=wall;self.state=Path(state) if state is not None else None;self.until=0
        if self.state is not None and self.state.exists():
            try:
                if self.state.stat().st_size>1024:raise ValueError('estado excessivo')
                doc=json.loads(self.state.read_text(encoding='utf-8'));deadline=doc['resume_at']
                if doc['schema']!=1 or isinstance(deadline,bool) or not isinstance(deadline,(int,float)) or not math.isfinite(deadline) or deadline<0:raise ValueError('estado inválido')
                self.until=clock()+max(0,deadline-wall())
            except (ValueError,KeyError,TypeError,OSError) as e:raise RuntimeError('Estado de pausa inválido; revise o cache local antes de reiniciar o backend.') from e
    def __call__(self,url,headers):
        remaining=self.until-self.clock()
        if remaining>0:raise HTTPError(url,429,'upstream paused',{'Retry-After':str(int(remaining)+1)},None)
        try:return self.fetch(url,headers)
        except HTTPError as e:
            if e.code==429:
                delay=max(3600,dh.retry_after(e.headers.get('Retry-After','') if e.headers else ''))
                self.until=self.clock()+delay
                if self.state is not None:
                    try:storage.atomic_bytes(self.state,json.dumps({'schema':1,'resume_at':self.wall()+delay},allow_nan=False).encode())
                    except (OSError,ValueError):
                        e.close();raise RuntimeError('Não foi possível persistir a pausa de mercado; suspenda o backend antes de reiniciar.')
            raise

class Backend(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args):pass # no query/token logging
    def reply(self,code,data,headers=None):
        raw=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode();self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)))
        for k,v in (headers or {}).items():self.send_header(k,str(v))
        self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        try:
            token=self.server.token
            if token and not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+token):return self.reply(401,{'error':'unauthorized'})
            game,l,cat,kind,path=route(self.path);headers={'User-Agent':self.server.ua};cache=self.server.cache
            leagues,s=cache.get('https://poe.ninja'+dh.market_path(game),'leagues',3600,headers)
            if 'HTTP 429' in s:return self.reply(429,{'error':'upstream rate limited'},{'Retry-After':str(max(3600,int(cache.fail.get('https://poe.ninja'+dh.market_path(game),0)-time.time())+1))})
            if not leagues or time.time()-leagues['checked']>7200:return self.reply(503,{'error':'league source unavailable'}, {'Retry-After':'3600'})
            if kind=='leagues':v=leagues
            else:
                if l not in economy.leagues(leagues['data']).values():return self.reply(400,{'error':'unknown league'})
                v,s=cache.get('https://poe.ninja'+path,'unique' if kind=='unique' else 'prices',3600 if game=='PoE 2' else 900,headers)
            if 'HTTP 429' in s:return self.reply(429,{'error':'upstream rate limited'},{'Retry-After':str(max(3600,int(cache.fail.get('https://poe.ninja'+path,0)-time.time())+1))})
            if not v or time.time()-v['checked']>(7200 if game=='PoE 2' else 3600):return self.reply(503,{'error':'upstream unavailable'}, {'Retry-After':'3600'})
            # Origin timestamps are preserved separately; do not treat a stale upstream response as new.
            self.reply(200,v['data'],{'Cache-Control':'max-age=300','X-Wraeclast-Fetched':str(v['fetched']),'X-Wraeclast-Checked':str(v['checked'])})
        except (ValueError,KeyError):self.reply(400,{'error':'invalid request'})
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:self.reply(503,{'error':'service unavailable'}, {'Retry-After':'3600'})

def main():
    contact=os.getenv('WRAECLAST_BACKEND_CONTACT','').strip()
    if not contact or '\n' in contact or '\r' in contact:raise SystemExit('Defina WRAECLAST_BACKEND_CONTACT com seu contato real antes de iniciar.')
    host=os.getenv('WRAECLAST_BACKEND_BIND','127.0.0.1');token=os.getenv('WRAECLAST_BACKEND_TOKEN','')
    if host!='127.0.0.1' and not token:raise SystemExit('Bind externo exige token e reverse proxy TLS; prefira loopback.')
    folder=Path(os.getenv('WRAECLAST_BACKEND_CACHE',str(Path.home()/'.wraeclast-economy')));folder.mkdir(parents=True,exist_ok=True)
    lock=storage.Instance(folder/'backend.lock')
    try:
        with HTTPServer((host,int(os.getenv('WRAECLAST_BACKEND_PORT','8766'))),Backend) as server:
            server.cache=dh.Cache(folder,fetch=UpstreamPause(state=folder/'market_pause.json'));server.ua='WraeclastOverlayBackend/0.6 (contact: '+contact+')';server.token=token
            print('Backend de economia iniciado. Não exponha diretamente à internet.');server.serve_forever()
    finally:lock.close()
if __name__=='__main__':main()
