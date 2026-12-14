"""Version-pinned RePoE pair, isolated from the rolling Data Hub cache.
No claim that the declared patch corresponds to the commit or that weights are complete.
"""
import argparse, hashlib, json, os, time, zipfile
from pathlib import Path
import datahub as dh
from json_stream import digest as json_digest
from tree_source import canonical, read, REV, PATCH
from craft_pool import CLASSES, _strings, _groups, _level, _weight

REPOS={'PoE 1':'repoe-fork.github.io','PoE 2':'poe2'}
FILES={'bases':'base_items.min.json','mods':'mods.min.json'}


def urls(game,revision):
    if game not in REPOS or not isinstance(revision,str) or not REV.fullmatch(revision):raise ValueError('Jogo ou commit completo inválido')
    return {k:f'https://raw.githubusercontent.com/repoe-fork/{REPOS[game]}/{revision}/data/{n}' for k,n in FILES.items()}


def digest(raw):return hashlib.sha256(raw).hexdigest()


def check_pair(data):
    if not isinstance(data,dict) or set(data)!=set(FILES):raise ValueError('Par de catálogos incompleto')
    for k,rows in data.items():
        if not isinstance(rows,dict) or not rows or len(rows)>150000 or any(not isinstance(x,str) or not x or not isinstance(y,dict) for x,y in rows.items()):raise ValueError('Catálogo inválido: '+k)
    ordinary=0;mods=data['mods']
    for m in mods.values():
        if m.get('domain')!='item' or m.get('generation_type') not in ('prefix','suffix'):continue
        if type(m.get('is_essence_only')) is not bool:raise ValueError('Flag Essence ausente em afixo')
        if m['is_essence_only']:continue
        _level(m);_groups(m);_strings(m.get('adds_tags'),'adds_tags')
        for key in ('spawn_weights','generation_weights'):_weight(m.get(key),set(),0)
        stats=m.get('stats')
        if not isinstance(stats,list) or any(not isinstance(s,dict) or not isinstance(s.get('id'),str) or not s['id'] or type(s.get('min')) is not int or type(s.get('max')) is not int or s['min']>s['max'] for s in stats):raise ValueError('Stats de afixo inválidos')
        ordinary+=1
    bases=0
    for b in data['bases'].values():
        if b.get('domain')!='item' or b.get('item_class') not in CLASSES or b.get('release_state')!='released':continue
        if not isinstance(b.get('name'),str) or not b['name']:raise ValueError('Base sem nome')
        _strings(b.get('tags'),'tags')
        for i in _strings(b.get('implicits'),'implicits'):
            if i not in mods:raise ValueError('Implicit ausente no par: '+i)
            _strings(mods[i].get('adds_tags'),'adds_tags')
        bases+=1
    if not bases or not ordinary:raise ValueError('Nenhuma base ou afixo comum reconhecido')
    # Never filter any rows out: denominator must retain all potential outcomes.
    return {'ordinary_bases':bases,'ordinary_mods':ordinary}


def create(path,game,patch,revision,data,origin,confirmed=False):
    if confirmed is not True or not isinstance(patch,str) or not PATCH.fullmatch(patch) or origin not in ('local-declared','download'):raise ValueError('Confirme origem e correspondência commit/patch')
    u=urls(game,revision);counts=check_pair(data);payload={k:canonical(v,dh.MAX) for k,v in data.items()}
    m={'format':2,'game':game,'patch':patch,'revision':revision,'origin':origin,'received_at':time.time(),'counts':counts,'catalogs':{k:{'url':u[k],'sha256':digest(payload[k]),'count':len(data[k])} for k in FILES}}
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        z.writestr('manifest.json',canonical(m,65536))
        for k,v in payload.items():z.writestr(k+'.json',v)
    return m


def fetch(path,game,patch,revision,confirmed=False,transport=dh.request_json):
    if confirmed is not True or os.getenv('WRAECLAST_OFFLINE')=='1' or not isinstance(patch,str) or not PATCH.fullmatch(patch):raise ValueError('Download não autorizado, patch inválido ou modo offline')
    data={k:transport(u)[0] for k,u in urls(game,revision).items()}
    return create(path,game,patch,revision,data,'download',True)


def inspect(path,game=None,patch=None):
    def decode(raw):
        def unique(pairs):
            d={}
            for k,v in pairs:
                if k in d:raise ValueError('Chave JSON duplicada')
                d[k]=v
            return d
        return json.loads(raw,object_pairs_hook=unique)
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist())!=['bases.json','manifest.json','mods.json'] or any(i.file_size>(65536 if i.filename=='manifest.json' else dh.MAX) for i in z.infolist()):raise ValueError('Conteúdo ou tamanho do pacote inválido')
        raw=z.read('manifest.json');m=decode(raw)
        if not isinstance(m,dict) or set(m)!={'format','game','patch','revision','origin','received_at','counts','catalogs'} or m['format']!=2 or m['origin'] not in ('download','local-declared') or not isinstance(m['patch'],str) or not PATCH.fullmatch(m['patch']):raise ValueError('Manifesto versionado inválido')
        if (game is not None and m['game']!=game) or (patch is not None and m['patch']!=patch):raise ValueError('Catálogo incompatível com jogo ou patch da build')
        u=urls(m['game'],m['revision']);stamp=m['received_at']
        if type(stamp) not in (int,float) or not 0<stamp<=time.time()+60 or not isinstance(m['catalogs'],dict) or set(m['catalogs'])!=set(FILES):raise ValueError('Metadados inválidos')
        data={}
        for k in FILES:
            b=z.read(k+'.json');v=m['catalogs'][k]
            if not isinstance(v,dict) or set(v)!={'url','sha256','count'} or v['url']!=u[k] or digest(b)!=v['sha256']:raise ValueError('Hash ou origem divergente: '+k)
            data[k]=decode(b)
            if not isinstance(data[k],dict) or len(data[k])!=v['count'] or json_digest(data[k],limit=dh.MAX)!=(v['sha256'],len(b)):raise ValueError('Conteúdo não canônico: '+k)
        if check_pair(data)!=m['counts']:raise ValueError('Contagem divergente')
    return m,data,digest(raw)


def select(cache,path,game,confirmed=False,expected_identity=None):
    if confirmed is not True:raise ValueError('Confirme o pacote e a correspondência commit/patch')
    path=Path(path).resolve();m,_,identity=inspect(path,game)
    if expected_identity is not None and identity!=expected_identity:raise ValueError('Pacote mudou durante a confirmação')
    with cache.lock:
        cache.equipment_selection={**getattr(cache,'equipment_selection',{}),game:(Path(path).resolve(),identity,m['patch'])}
        cache.equipment_revision=getattr(cache,'equipment_revision',0)+1
    return m


def selected(cache,game,patch=None):
    entry=getattr(cache,'equipment_selection',{}).get(game)
    if entry is None:return None
    path,identity,declared=entry
    if patch is not None and declared!=patch:raise ValueError('Patch da build não corresponde ao catálogo selecionado')
    m,data,actual=inspect(path,game,declared)
    if actual!=identity:raise ValueError('Pacote alterado; selecione novamente')
    return data,{k:{**v,'fetched':m['received_at'],'stale':time.time()-m['received_at']>=86400,'patch':m['patch'],'revision':m['revision'],'origin':m['origin'],'pair_sha256':identity} for k,v in m['catalogs'].items()}


def clear(cache,game):
    with cache.lock:
        cache.equipment_selection={k:v for k,v in getattr(cache,'equipment_selection',{}).items() if k!=game}
        cache.equipment_revision=getattr(cache,'equipment_revision',0)+1


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('local','fetch'):
        q=s.add_parser(cmd);q.add_argument('--game',choices=REPOS,required=True);q.add_argument('--patch',required=True);q.add_argument('--revision',required=True);q.add_argument('--out',required=True);q.add_argument('--confirm',action='store_true')
        if cmd=='local':q.add_argument('--bases',required=True);q.add_argument('--mods',required=True)
    q=s.add_parser('inspect');q.add_argument('--file',required=True)
    a=p.parse_args()
    try:
        if a.cmd=='inspect':m=inspect(a.file)[0]
        elif a.cmd=='fetch':m=fetch(a.out,a.game,a.patch,a.revision,a.confirm)
        else:m=create(a.out,a.game,a.patch,a.revision,{k:read(getattr(a,k),dh.MAX) for k in FILES},'local-declared',a.confirm)
        print(json.dumps(m,indent=2,ensure_ascii=True));return 0
    except (ValueError,OSError,zipfile.BadZipFile,KeyError,TypeError) as e:p.exit(1,'Falha: '+str(e)+'\n')
if __name__=='__main__':raise SystemExit(main())
