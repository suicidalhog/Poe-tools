"""Read-only data providers; bounded, conditional cache; no private endpoints."""
import json, gzip, time, hashlib, os, re, threading, math
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import socket, ssl
from urllib.parse import urlsplit, urlencode, quote
from email.utils import parsedate_to_datetime
import storage, economy, tempfile
from json_stream import chunks
from catalog_search_cache import SearchMemo
MAX=24*1024*1024
UA='WraeclastOverlay/0.6 (personal read-only companion)'
TREES={'PoE 1': 'https://raw.githubusercontent.com/grindinggear/skilltree-export/master/data.json','PoE 2':'https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json'}
ATLAS='https://raw.githubusercontent.com/grindinggear/atlastree-export/master/data.json'
REPOE='https://repoe-fork.github.io/'
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def request_json(url,headers=None,timeout=15):
    p=urlsplit(url)
    if p.scheme!='https' and not (p.scheme=='http' and p.hostname in ('127.0.0.1','localhost')):raise ValueError('Use HTTPS ou localhost')
    if p.username or p.password or p.fragment:raise ValueError('URL inválida')
    req=Request(url,headers={'User-Agent':UA,'Accept':'application/json',**(headers or {})})
    with build_opener(NoRedirect()).open(req,timeout=timeout) as r:
        raw=r.read(MAX+1)
        if len(raw)>MAX:raise ValueError('Resposta acima de 24 MiB')
        return json.loads(raw),dict(r.headers.items())

def header(h,k,default=''):
    return next((v for a,v in h.items() if a.lower()==k.lower()),default)

def retry_after(value):
    try:
        seconds=float(value)
        return max(0,seconds) if math.isfinite(seconds) else 0
    except (ValueError,TypeError):
        try:return max(0,parsedate_to_datetime(value).timestamp()-time.time())
        except Exception:return 0

def catalog(game):
    if game not in TREES:raise ValueError('Jogo inválido')
    prefix=REPOE+('poe2/' if game=='PoE 2' else '')
    files={'tree':TREES[game],'bases':prefix+'base_items.min.json','gems':prefix+('skill_gems.min.json' if game=='PoE 2' else 'gems_minimal.min.json'),'mods':prefix+'mods.min.json','areas':prefix+'world_areas.min.json'}
    if game=='PoE 1':files['atlas']=ATLAS
    return files

def validate(kind,obj):
    if kind in ('tree','atlas'):
        if not isinstance(obj,dict) or not isinstance(obj.get('nodes'),dict) or not obj['nodes']:raise ValueError('Árvore sem nodes válidos')
    elif kind=='leagues':economy.leagues(obj)
    elif kind=='prices':economy.prices(obj)
    elif kind=='unique':unique_rows(obj)
    elif not isinstance(obj,(dict,list)) or not obj or isinstance(obj,dict) and 'error' in obj:raise ValueError('Catálogo vazio ou inválido')

class Cache:
    def __init__(self,folder,fetch=request_json):self.folder=Path(folder);self.fetch=fetch;self.fail={};self.failures={};self.dns_pause={};self.lock=threading.RLock();self.search_memo=SearchMemo()
    def postpone(self,url,now,minimum=0):
        count=min(self.failures.get(url,0)+1,6);self.failures[url]=count
        self.fail[url]=now+max(minimum,min(86400,3600*2**(count-1)))
    def reset_dns(self):
        """Explicit retry, without clearing HTTP rate-limit or TLS backoff."""
        with self.lock:self.dns_pause.clear()
    def path(self,url):return self.folder/(hashlib.sha256(url.encode()).hexdigest()+'.json.gz')
    @staticmethod
    def _sidecar(path):return path.with_name(path.name+'.checked')
    def _checked(self,path,signature,original):
        # A revalidation belongs only to the exact on-disk generation read.
        # Copied, replaced, or damaged metadata is safely ignored.
        try:
            with self._sidecar(path).open('rb') as f:raw=f.read(1025)
            if len(raw)>1024:return original
            v=json.loads(raw)
            if not isinstance(v,dict) or v.get('schema')!=1 or v.get('signature')!=list(signature):return original
            checked=v.get('checked')
            if isinstance(checked,bool) or not isinstance(checked,(int,float)) or not math.isfinite(checked) or not original<=checked<=time.time()+60:return original
            return checked
        except (OSError,ValueError,TypeError,OverflowError):return original
    def _read_entry(self,url):
        try:
            path=self.path(url);signature=storage.file_signature(path)
            if signature is None:return None,None
            with gzip.open(path,'rb') as f: raw=f.read(MAX+2*1024*1024+1)
            if len(raw)>MAX+2*1024*1024:raise ValueError('Cache excessivo')
            v=json.loads(raw)
            if not isinstance(v,dict) or v.get('url')!=url:return None,None
            # Reject corrupt metadata before TTL/conditional-header arithmetic.
            for key,default in (('checked',None),('fetched',0),('maxage',0)):
                value=v.get(key,default)
                if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:return None,None
            if any(not isinstance(v.get(key,''),str) or '\r' in v.get(key,'') or '\n' in v.get(key,'') for key in ('etag','modified')):return None,None
            v['checked']=self._checked(path,signature,v['checked'])
            if storage.file_signature(path)!=signature:return None,None
            return v,signature
        except Exception:return None,None
    def read(self,url):return self._read_entry(url)[0]
    def search_local(self,url,kind,query,limit=35):
        """Read-only ordinary cache search; memoize only bounded immutable rows.

        No remote fetch or persistent index. The versioned equipment path is
        intentionally separate. Recheck the payload generation on every hit.
        """
        if kind not in ('tree','atlas','bases','mods','gems','areas'):
            raise ValueError('Tipo de catálogo inválido')
        q=query.strip().casefold()
        if not q or len(q)>512 or type(limit) is not int or not 1<=limit<=35:
            raise ValueError('Busca inválida (termo até 512 caracteres; 1–35 resultados)')
        key=(url,kind,q,limit)
        with self.lock:
            path=self.path(url)
            try: signature=storage.file_signature(path)
            except OSError: signature=None
            if signature is None:
                self.search_memo.invalidate(url);return None
            result=self.search_memo.get(key,signature)
            if result is not None:
                try: unchanged=storage.file_signature(path)==signature
                except OSError: unchanged=False
                if unchanged:return result
                self.search_memo.invalidate(url)
            v,signature=self._read_entry(url)
            if not v:return None
            try:
                if v.get('schema_version',1)!=1 or v.get('kind',kind)!=kind:
                    raise ValueError('Cache incompatível')
                validate(kind,v['data'])
                result=(v.get('fetched',0),tuple(search_records(kind,v['data'],q,limit)))
                if storage.file_signature(path)!=signature:return None
            except (OSError,ValueError,TypeError,KeyError,OverflowError):return None
            self.search_memo.put(key,signature,result)
            return result
    def _revalidate(self,url,signature,checked):
        path=self.path(url)
        if signature is None or storage.file_signature(path)!=signature:raise ValueError('Cache alterado durante revalidação')
        data=json.dumps({'schema':1,'signature':list(signature),'checked':checked},separators=(',',':'),allow_nan=False).encode('utf-8')
        storage.atomic_bytes(self._sidecar(path),data)
        if storage.file_signature(path)!=signature:raise ValueError('Cache alterado durante revalidação')
    def write(self,url,obj):
        self.folder.mkdir(parents=True,exist_ok=True)
        path=self.path(url);fd,name=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=self.folder)
        try:
            with os.fdopen(fd,'wb') as f:
                with gzip.GzipFile(fileobj=f,mode='wb',compresslevel=3,filename='',mtime=0) as packed:
                    total=0
                    for b in chunks(obj):
                        total+=len(b)
                        if total>MAX+2*1024*1024:raise ValueError('Cache excessivo')
                        packed.write(b)
                f.flush();os.fsync(f.fileno())
            os.replace(name,path)
            with self.lock:self.search_memo.invalidate(url)
        finally:
            if os.path.exists(name):os.unlink(name)
        # Maintenance is best effort after a successful atomic replacement.
        # Do not misreport an updated cache as a failed network request when
        # another process removes an old entry or maintenance is denied.
        try:self._sidecar(path).unlink(missing_ok=True)
        except OSError:pass
        self._prune(path)
    def _prune(self,current):
        try:
            files=[]
            for p in self.folder.glob('*.json.gz'):
                try:
                    st=p.stat();signature=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
                    checked=self._checked(p,signature,0)
                    files.append((max(st.st_mtime_ns,int(checked*1e9)),st.st_size,p))
                except OSError:continue
            total=sum(row[1] for row in files)
            for _,size,p in sorted(files):
                if total<=96*1024*1024:break
                if p==current:continue
                try:p.unlink();total-=size
                except OSError:continue
                try:self._sidecar(p).unlink(missing_ok=True)
                except OSError:pass
            for p in self.folder.glob('*.json.gz.checked'):
                if not p.with_name(p.name[:-8]).exists():
                    try:p.unlink(missing_ok=True)
                    except OSError:pass
        except OSError:pass
    def get(self,url,kind,ttl,headers=None):
        with self.lock:
            old,signature=self._read_entry(url);now=time.time()
            if old:
                try:
                    if old.get('schema_version',1)!=1 or old.get('kind',kind)!=kind:raise ValueError('Cache incompatível')
                    validate(kind,old['data'])
                except (ValueError,TypeError,KeyError):old=None
            if old and now-old['checked']<max(ttl,old.get('maxage',0)):
                return old,'cache; origem antiga' if now-old.get('fetched',0)>=ttl else 'cache'
            if self.fail.get(url,0)>now:return old,'cache antigo / pausa após falha' if old else 'pausa após falha'
            host=urlsplit(url).hostname
            if host and self.dns_pause.get(host,0)>now:return old,'cache antigo / pausa DNS do servidor' if old else 'sem cache / pausa DNS do servidor'
            h=dict(headers or {})
            if old and old.get('etag'):h['If-None-Match']=old['etag']
            if old and old.get('modified'):h['If-Modified-Since']=old['modified']
            try:
                data,resp=self.fetch(url,h);validate(kind,data);self.dns_pause.pop(host,None)
                m=re.search(r'max-age=(\d+)',header(resp,'Cache-Control'),re.I)
                received=time.time();origin=received;basis='receipt'
                try:
                    supplied=float(header(resp,'X-Wraeclast-Fetched',''))
                    if math.isfinite(supplied) and 0<supplied<=received:origin=supplied;basis='backend-collection'
                except (ValueError,TypeError):pass
                v={'schema_version':1,'kind':kind,'url':url,'checked':received,'fetched':origin,'fetched_basis':basis,'etag':header(resp,'ETag'),'modified':header(resp,'Last-Modified'),'maxage':int(m[1]) if m else 0,'data':data}
                self.write(url,v);self.fail.pop(url,None);self.failures.pop(url,None);return v,'atualizado' if received-origin<ttl else 'recebido; origem antiga'
            except HTTPError as e:
                try:
                    if e.code==304 and old and (old.get('etag') or old.get('modified')):
                        checked=max(old['checked'],time.time())
                        try:self._revalidate(url,signature,checked)
                        except (OSError,ValueError):
                            self.postpone(url,now)
                            return old,'304; cache antigo / falha ao persistir revalidação'
                        old['checked']=checked;old['schema_version']=1;old['kind']=kind
                        self.fail.pop(url,None);self.failures.pop(url,None);return old,'revalidado (304)' 
                    self.postpone(url,now,retry_after(e.headers.get('Retry-After','') if e.headers else ''))
                    return old,f'HTTP {e.code}; cache antigo' if old else f'HTTP {e.code}; sem cache'
                finally:e.close()
            except Exception as e:
                reason=e.reason if isinstance(e,URLError) else e
                if host and isinstance(reason,socket.gaierror):
                    # Only DNS failures share a short circuit across URLs; HTTP/TLS
                    # failures preserve their separate origin-specific backoff.
                    if len(self.dns_pause)>=128:self.dns_pause={k:v for k,v in self.dns_pause.items() if v>now}
                    if len(self.dns_pause)<128:self.dns_pause[host]=now+120
                    else:self.postpone(url,now)
                else:self.postpone(url,now)
                detail=('DNS' if isinstance(reason,socket.gaierror) else 'TLS/certificado' if isinstance(reason,ssl.SSLError) else 'timeout' if isinstance(reason,TimeoutError) else type(reason).__name__)
                return old,('cache antigo; ' if old else 'sem cache; ')+type(e).__name__+' ('+detail+')'

def unique_rows(obj):
    if not isinstance(obj,dict) or not isinstance(obj.get('lines'),list):raise ValueError('Formato de uniques inválido')
    out=[]
    for x in obj['lines']:
        if not isinstance(x,dict) or not isinstance(x.get('name'),str):continue
        for field,unit in [('divineValue','Divine'),('chaosValue','Chaos'),('primaryValue',None)]:
            v=x.get(field)
            if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>=0:
                primary=(obj.get('core') or {}).get('primary') if isinstance(obj.get('core'),dict) else None
                out.append({'name':x['name'],'base':x.get('baseType',''),'variant':x.get('variant',''),'corrupted':x.get('corrupted'), 'price':v,'unit':unit or primary or 'referência primária não identificada','listings':x.get('listingCount')});break
    if not out:raise ValueError('Nenhuma cotação válida')
    return out

UNIQUE={'PoE 1':['UniqueWeapon','UniqueArmour','UniqueAccessory','UniqueJewel','UniqueFlask'],'PoE 2':['UniqueWeapons','UniqueArmours','UniqueAccessories','UniqueJewels','UniqueFlasks','UniqueCharms']}
def market_path(game,league=None,category='Currency',kind='exchange'):
    if game not in TREES:raise ValueError('Jogo inválido')
    pre='/'+('poe1' if game=='PoE 1' else 'poe2')+'/api/economy/'
    if league is None:return pre+'leagues'
    if not league.strip() or len(league)>100:raise ValueError('Liga inválida')
    if kind=='exchange' and category in economy.CATEGORIES[game]:end='exchange/current/overview'
    elif kind=='unique' and category in UNIQUE[game]:end='stash/current/item/overview'
    else:raise ValueError('Categoria inválida')
    return pre+end+'?'+urlencode({'league':league,'type':category})

def backend_url(base,path):
    base=base.strip().rstrip('/');p=urlsplit(base)
    if not p.hostname or p.username or p.password or p.query or p.fragment or (p.scheme!='https' and not(p.scheme=='http' and p.hostname in ('127.0.0.1','localhost'))):raise ValueError('Backend HTTPS ou localhost obrigatório')
    return base+path

def backend_headers():
    token=os.getenv('WRAECLAST_BACKEND_TOKEN','')
    return {'Authorization':'Bearer '+token} if token else {}

def official_character(game,name):
    # Only a token legitimately issued to this registered application, supplied by the operator.
    token=os.getenv('WRAECLAST_GGG_TOKEN');client=os.getenv('WRAECLAST_GGG_CLIENT_ID');contact=os.getenv('WRAECLAST_GGG_CONTACT')
    if not all((token,client,contact)):raise ValueError('OAuth GGG ainda não configurado')
    if any('\n' in v or '\r' in v for v in (token,client,contact)):raise ValueError('Credenciais inválidas')
    realm='/poe2' if game=='PoE 2' else ''
    url='https://api.pathofexile.com/character'+realm+'/'+quote(name,safe='')
    data,_=request_json(url,{'Authorization':'Bearer '+token,'User-Agent':f'OAuth {client}/0.6 (contact: {contact})'})
    char=data.get('character') if isinstance(data,dict) else None
    if not isinstance(char,dict) or char.get('name')!=name:raise ValueError('Personagem não confirmado')
    return char

def search_records(kind,obj,query,limit=35):
    q=query.strip().casefold()
    if not q:return []
    src=obj.get('nodes',{}) if kind in ('tree','atlas') else obj
    it=src.items() if isinstance(src,dict) else enumerate(src) if isinstance(src,list) else []
    result=[]
    for key,value in it:
        if not isinstance(value,dict):continue
        name=value.get('name') or value.get('display_name') or value.get('base_type') or ''
        text=json.dumps(value,ensure_ascii=False,separators=(',',':'))
        if q in (str(key)+' '+str(name)+' '+text).casefold():
            result.append((str(key),str(name),text[:1700]))
            if len(result)>=limit:break
    return result
