"""Diagnostic for the existing operator-configured economy backend.
No profile access, no credentials in reports, no direct upstream calls.
"""
import hashlib,json,time
import datahub as dh,economy
from market_history import freshness,source_id
from pathlib import Path


def inspect(cache,backend,game,league,sync=False,export=None):
    if game not in ('PoE 1','PoE 2'):raise ValueError('Jogo inválido')
    out={'game':game,'league':league,'source_id':source_id(backend),'mode':'explicit network' if sync else 'cache only','categories':{}}
    if not isinstance(league,str) or not league.strip() or 'ssf' in league.casefold() or 'solo self-found' in league.casefold():
        out['status']='Liga trade necessária';return out
    def get(path,kind,ttl):
        url=dh.backend_url(backend,path)
        if sync:return cache.get(url,kind,ttl,dh.backend_headers())
        v=cache.read(url)
        if v:
            if v.get('kind',kind)!=kind or v.get('schema_version',1)!=1:raise ValueError('Cache incompatível')
            dh.validate(kind,v['data'])
        return v,'cache local' if v else 'sem cache'
    def meta(v,state):
        d={'status':state}
        if v:
            d.update(fetched=v.get('fetched'),recent=freshness(game,v['fetched']),sha256=hashlib.sha256(json.dumps(v['data'],sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest())
        return d
    try:
        v,state=get(dh.market_path(game),'leagues',3600);out['leagues']=meta(v,state)
        if 'HTTP 429' in state or 'pausa após falha' in state:
            out['status']='Coleta pausada pela fonte';return out
        if not v:out['status']='Sem lista de ligas';return out
        leagues=economy.leagues(v['data']);ident=leagues.get(league,league if league in leagues.values() else None)
        out['leagues']['count']=len(leagues)
        if not ident:out['status']='Liga sem correspondência';return out
    except Exception as e:out['status']=type(e).__name__;return out
    out['status']='diagnóstico executado; validar fonte e permissões separadamente'
    payload={}
    for category in ('Currency',dh.UNIQUE[game][0]):
        kind='prices' if category=='Currency' else 'unique';route='exchange' if category=='Currency' else 'unique'
        try:
            v,state=get(dh.market_path(game,ident,category,route),kind,3600 if game=='PoE 2' else 900);m=meta(v,state);out['categories'][category]=m
            if v:
                if kind=='prices':
                    unit,rows=economy.prices(v['data']);rows=[{'name':n,'price':p,'unit':unit} for n,p,_ in rows]
                else:rows=dh.unique_rows(v['data'])
                # Only normalized public market fields. No raw upstream payload, URL, or headers.
                clean=[]
                for row in rows:
                    safe={k:row[k] for k in ('name','price','unit','base','variant','corrupted') if k in row}
                    if all(isinstance(x,(str,int,float,bool,type(None))) for x in safe.values()):clean.append(safe)
                m['count']=len(clean);payload[category]={'fetched':v['fetched'],'rows':clean}
            if 'HTTP 429' in state or 'pausa após falha' in state:
                out['status']='Coleta pausada pela fonte';break
        except Exception as e:out['categories'][category]={'status':type(e).__name__}
    if export and payload:
        name=game.replace(' ','')+'_market_public.json';path=Path(export)/name
        with path.open('x',encoding='utf-8') as f:json.dump({'format':1,'game':game,'league':league,'source_id':out['source_id'],'categories':payload},f,ensure_ascii=False,allow_nan=False,indent=2)
        out['public_export']=name
    return out
