"""Optional loopback reference provider for a user-authorized static export.
Not a live market collector. Never refreshes timestamps, performs network lookups,
reads account data, or logs item texts. Restart with a new export to refresh.
"""
import argparse,json,time,re,socket
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import market_comparables as mc
from market_history import freshness
from offer_bridge import ROUTE

FIELDS=('schema_version','game','league','source','unit','observed_at','price_type','complete_item_text')
OFFER_FIELDS=('id','item_text','unit','price','quantity','available')
REQUEST_LIMIT=256*1024

class Collection:
    def __init__(self,doc,now=None):
        now=time.time() if now is None else now
        if not isinstance(doc,dict):raise ValueError('JSON inválido')
        mc.parse_snapshot(doc,doc.get('game'),doc.get('league'),now)
        self.meta={k:doc[k] for k in FIELDS};self.rows=[]
        for r in doc['offers']:
            if r.get('unit')!=doc['unit'] or type(r.get('quantity')) is not int or r['quantity']!=1 or r.get('available') is not True:continue
            try:sig=mc.fingerprint(r['item_text']);profile=mc.roll_profile(r['item_text'])
            except (ValueError,TypeError):continue
            self.rows.append((sig,profile,{k:r[k] for k in OFFER_FIELDS}))
    @classmethod
    def load(cls,path,now=None):
        with Path(path).open('rb') as f:raw=f.read(mc.MAX_BYTES+1)
        if len(raw)>mc.MAX_BYTES:raise ValueError('Arquivo excede 16 MiB')
        return cls(json.loads(raw.decode('utf-8-sig')),now)
    def search(self,q,now=None):
        if not isinstance(q,dict) or set(q)!={'schema_version','game','league','request_id','item_text'} or type(q['schema_version']) is not int or q['schema_version']!=1 or not isinstance(q['request_id'],str) or not re.fullmatch('[0-9a-f]{32}',q['request_id']):raise ValueError('Consulta inválida')
        if (q['game'],q['league'])!=(self.meta['game'],self.meta['league']):raise LookupError('Outro escopo')
        if not freshness(self.meta['game'],self.meta['observed_at'],now):raise TimeoutError('Exportação expirada')
        sig=mc.fingerprint(q['item_text']);target=mc.roll_profile(q['item_text'])
        rows=[]
        for key,profile,row in self.rows:
            if key==sig or (target is not None and profile is not None and profile[0]==target[0] and len(profile[1])==len(target[1]) and all(abs(a-b)*100<=b*20 for a,b in zip(profile[1],target[1]))):rows.append(row.copy())
        return dict(self.meta,request_id=q['request_id'],offers=rows)


def make_server(collection,port=8767):
    if type(port) is not int or not (port==0 or 1024<=port<=65535):raise ValueError('Porta inválida')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            self.request.settimeout(5);super().setup()
        def reply(self,status,doc):
            raw=json.dumps(doc,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
            if len(raw)>mc.MAX_BYTES:status=413;raw=b'{"error":"response too large"}'
            self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('Connection','close');self.end_headers();self.close_connection=True
            try:self.wfile.write(raw)
            except OSError:pass
        def do_POST(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}' or self.headers.get('Origin') is not None:self.reply(403,{'error':'loopback client only'});return
            if self.path!=ROUTE:self.reply(404,{'error':'not found'});return
            if self.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json' or self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1 or self.headers.get('Content-Encoding','identity').lower()!='identity':self.reply(400,{'error':'invalid content'});return
            try:
                length=int(self.headers['Content-Length'])
                if not 0<length<=REQUEST_LIMIT:self.reply(413,{'error':'request too large'});return
                q=json.loads(self.rfile.read(length).decode('utf-8'));result=collection.search(q)
            except LookupError:self.reply(404,{'error':'scope not loaded'});return
            except (TimeoutError,socket.timeout):self.reply(503,{'error':'export expired or timeout'});return
            except (ValueError,TypeError,KeyError,UnicodeError,RecursionError):self.reply(400,{'error':'invalid request'});return
            self.reply(200,result)
        def do_GET(self):self.reply(405,{'error':'POST only'})
    return HTTPServer(('127.0.0.1',port),Handler)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('export',type=Path);p.add_argument('--port',type=int,default=8767);p.add_argument('--confirm-authorized-export',action='store_true');a=p.parse_args()
    if not a.confirm_authorized_export:p.error('Confirme a origem autorizada e textos completos antes de servir o arquivo.')
    try:
        with make_server(Collection.load(a.export),a.port) as s:
            print(f'Provedor estático em 127.0.0.1:{s.server_port}; NÃO é mercado ao vivo. Ctrl+C para parar.',flush=True)
            s.serve_forever()
    except KeyboardInterrupt:return 0
    except (ValueError,OSError,TypeError,KeyError) as e:print('Provedor não iniciado: '+type(e).__name__);return 1

if __name__=='__main__':raise SystemExit(main())
