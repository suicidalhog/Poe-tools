"""Bounded experimental compositions from explicitly curated compatibility, not a PoB engine."""
import itertools, json, time, math
from pathlib import Path
from urllib.parse import urlsplit
import datahub as dh
import intelligence as bi
import lootcraft as lc
from engine import pob_load

MAX_FEED=4*1024*1024

def scope(doc,game,league,patch):
    if game not in ('PoE 1','PoE 2') or not all(isinstance(x,str) and x.strip() and len(x)<=100 for x in (league,patch)) or not isinstance(doc,dict) or doc.get('schema_version')!=1 or (doc.get('game'),doc.get('league'),doc.get('patch'))!=(game,league,patch):raise ValueError('Escopo ou versão incompatível')
    return lc.short(doc.get('source'),200)

def generate(doc,game,league,patch,links=2,limit=30):
    source=scope(doc,game,league,patch)
    if type(links) is not int or not 1<=links<=5 or type(limit) is not int or not 1<=limit<=100:raise ValueError('Limites inválidos')
    skills=doc.get('skills');known=doc.get('known',[])
    if not isinstance(skills,list) or not 1<=len(skills)<=40 or not isinstance(known,list) or len(known)>1000:raise ValueError('Catálogo experimental inválido')
    def signature(c,a,s,u):return (c.casefold(),a.casefold(),s.casefold(),tuple(sorted(x.casefold() for x in u)))
    seen=set();rows=[]
    for x in known:
        if not isinstance(x,dict) or not isinstance(x.get('supports'),list) or len(x['supports'])>5:raise ValueError('Combinação conhecida inválida')
        seen.add(signature(lc.short(x['class']),lc.short(x['asc']),lc.short(x['skill']),[lc.short(t) for t in x['supports']]))
    for x in skills:
        if not isinstance(x,dict) or not isinstance(x.get('supports'),list) or len(x['supports'])>12:raise ValueError('Lista de suportes inválida')
        c,a,s=[lc.short(x[k]) for k in ('class','asc','skill')];u=[lc.short(t) for t in x['supports']]
        if len(set(t.casefold() for t in u))!=len(u):raise ValueError('Suportes duplicados')
        for combo in itertools.combinations(u,links):
            sig=signature(c,a,s,combo)
            if sig in seen:continue
            seen.add(sig)
            rows.append({'class':c,'asc':a,'skill':s,'supports':list(combo),'status':'EXPERIMENTAL_UNVALIDATED','dps':None,'ehp':None,'cost':None})
            if len(rows)==limit:return {'source':source,'candidates':rows,'limit_reached':True}
    return {'source':source,'candidates':rows,'limit_reached':False}

def import_feed(doc,game,league,patch,now=None):
    source=scope(doc,game,league,patch);now=time.time() if now is None else now
    fetched=doc.get('fetched');arr=doc.get('builds')
    if type(fetched) not in (int,float) or not math.isfinite(fetched) or not 0<fetched<=now or now-fetched>86400:raise ValueError('Feed antigo, futuro ou sem data')
    if not isinstance(arr,list) or not 1<=len(arr)<=100:raise ValueError('Feed deve conter 1 a 100 builds')
    rows=[];seen=set();total=0
    for x in arr:
        if not isinstance(x,dict):raise ValueError('Build inválida')
        name=lc.short(x.get('name'),120);raw=x.get('raw_pob')
        if not isinstance(raw,str) or len(raw)>MAX_FEED:raise ValueError('PoB inválido')
        total+=len(raw)
        if total>MAX_FEED:raise ValueError('Feed excessivo')
        snap=bi.snapshot(raw)
        if snap['patch']!=patch or snap['class'] in ('','?') or not snap['config']:raise ValueError('Snapshot sem patch/classe/configuração correspondente')
        if snap['hash'] in seen:continue
        seen.add(snap['hash']);rows.append({'name':name,'raw_pob':raw,'snapshot':snap,'source':source,'fetched':fetched,'game':game,'league':league,'patch':patch})
    return rows

def read_feed(path):
    with Path(path).open('rb') as f:raw=f.read(MAX_FEED+1)
    if len(raw)>MAX_FEED:raise ValueError('Feed excessivo')
    return json.loads(raw)

def sync_feed(url,cache,game,league,patch,authorized=False):
    if authorized is not True:raise ValueError('Confirme autorização da fonte')
    p=urlsplit(url)
    if not p.hostname or p.username or p.password or p.fragment or p.query or (p.scheme!='https' and not(p.scheme=='http' and p.hostname in ('localhost','127.0.0.1'))):raise ValueError('Use HTTPS ou localhost sem credenciais ou query')
    value,status=cache.get(url,'build-feed',3600)
    if value is None:raise ValueError(status)
    return import_feed(value['data'],game,league,patch),status


def library_additions(profiles,rows,game,league):
    """Return new entries only. Existing character profiles are never overwritten."""
    if len(profiles)>500:raise ValueError('Biblioteca excede limite de 500 perfis')
    additions={};existing=set()
    for k,p in profiles.items():
        try:
            g,l,_=json.loads(k)
            if (g,l)==(game,league) and p.get('raw_pob'):existing.add(bi.snapshot(p['raw_pob'])['hash'])
        except Exception:continue
    for row in rows:
        if (row['game'],row['league'])!=(game,league):raise ValueError('Escopo diferente')
        snap=bi.snapshot(row['raw_pob']);h=snap['hash']
        if h!=row['snapshot']['hash']:raise ValueError('Snapshot mudou')
        if h in existing:continue
        name='Feed: '+row['name'][:70]+' ['+h[:12]+']';key=json.dumps([game,league,name],ensure_ascii=False)
        if key in profiles or key in additions:raise ValueError('Nome de perfil em conflito')
        additions[key]={'raw_pob':row['raw_pob'],'build':pob_load(row['raw_pob']),'meta_origin':{'source':row['source'],'fetched':row['fetched'],'patch':row['patch']}};existing.add(h)
    if len(profiles)+len(additions)>500:raise ValueError('Limite de 500 perfis')
    return additions
