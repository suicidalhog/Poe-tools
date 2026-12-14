"""Opt-in, revision-pinned GGG tree export adapter. No bundled game data.
Only simple numeric-skill, in/out graphs; unknown schemas fail closed.
Patch-to-commit correspondence and class root require operator verification.
"""
import argparse, hashlib, json, os, re, time
from pathlib import Path
import datahub as dh
import passive_expansion as pe

REPOS={'PoE 1':'skilltree-export','PoE 2':'poe2-skilltree-export'}
REV=re.compile(r'[0-9a-f]{40}\Z')
PATCH=re.compile(r'[0-9]+_[0-9]+(?:_[0-9]+)?\Z')
LIMIT=dh.MAX


def source_url(game,revision):
    if game not in REPOS or not isinstance(revision,str) or not REV.fullmatch(revision):raise ValueError('Jogo ou commit SHA-1 completo inválido')
    return f'https://raw.githubusercontent.com/grindinggear/{REPOS[game]}/{revision}/data.json'


def canonical(data,limit=LIMIT):
    raw=json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    if len(raw)>limit:raise ValueError('Exportação excessiva')
    return raw


def read(path,limit=LIMIT+4096):
    with Path(path).open('rb') as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError('Arquivo excessivo')
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('Chave JSON duplicada')
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique)


def envelope(game,revision,patch,data,origin,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme origem autorizada e correspondência commit/patch PoB')
    url=source_url(game,revision)
    if not isinstance(patch,str) or not PATCH.fullmatch(patch) or origin not in ('download','local-declared'):raise ValueError('Patch ou origem inválida')
    dh.validate('tree',data)
    return dict(schema_version=1,game=game,revision=revision,patch=patch,url=url,origin=origin,received_at=time.time(),sha256=hashlib.sha256(canonical(data)).hexdigest(),data=data)


def fetch(game,revision,patch,confirmed=False,transport=dh.request_json):
    if confirmed is not True or os.getenv('WRAECLAST_OFFLINE')=='1':raise ValueError('Download não autorizado ou modo offline')
    url=source_url(game,revision)
    if not isinstance(patch,str) or not PATCH.fullmatch(patch):raise ValueError('Patch PoB inválido')
    data,_=transport(url) # fixed HTTPS path; no redirect, auth or custom endpoint
    return envelope(game,revision,patch,data,'download',True)


def validate(doc,game,patch):
    keys={'schema_version','game','revision','patch','url','origin','received_at','sha256','data'}
    if not isinstance(doc,dict) or set(doc)!=keys or type(doc['schema_version']) is not int or doc['schema_version']!=1:raise ValueError('Pacote de árvore inválido')
    if doc['game']!=game or doc['patch']!=patch or not PATCH.fullmatch(patch):raise ValueError('Jogo ou patch diferente da build')
    if doc['url']!=source_url(game,doc['revision']) or doc['origin'] not in ('download','local-declared'):raise ValueError('Origem inválida')
    stamp=doc['received_at']
    if type(stamp) not in (int,float) or not 0<stamp<=time.time()+60:raise ValueError('Data de recebimento inválida')
    if hashlib.sha256(canonical(doc['data'])).hexdigest()!=doc['sha256']:raise ValueError('Hash de conteúdo divergente')
    dh.validate('tree',doc['data']);return doc['data']


# Exclude known nonordinary types; require explicit ordinary stat text and
# numeric skill identity. Non-numeric export keys can be mapped only via a
# unique explicit skill field; unsupported edge formats are rejected.
SPECIAL=('isMastery','isJewelSocket','isAscendancyStart','ascendancyName','isProxy','isMultipleChoice','isMultipleChoiceOption','isBlighted','isExpansionJewel','expansionJewel','isWeaponSet','weaponSet','isKeystone','isClusterJewel','isSocket','isMasteryEffect','isNotableMastery')

def graph(data):
    dh.validate('tree',data);records=data['nodes']
    if len(records)>pe.MAX_NODES:raise ValueError('Excesso de nós no catálogo')
    ids={};all_skills=set();roots={};ordinary={}
    for key,n in records.items():
        if not isinstance(key,str) or not isinstance(n,dict):raise ValueError('Registro de nó inválido')
        if key=='root':continue
        skill=n.get('skill')
        if type(skill) is not int or not pe.ID.fullmatch(str(skill)):
            # Nonallocatable pseudo nodes can exist; do not infer their IDs.
            continue
        k=str(skill)
        if k in all_skills:raise ValueError('Hash de skill duplicado ou ambíguo')
        all_skills.add(k);ids[key]=k
        if any(n.get(f) for f in SPECIAL):continue
        if 'classStartIndex' in n or n.get('isClassStart') is True:
            roots[k]=str(n.get('name') or k)[:100];continue
        if not isinstance(n.get('name'),str) or not n['name'].strip() or not isinstance(n.get('stats'),list) or not n['stats'] or any(not isinstance(s,str) for s in n['stats']):continue
        ordinary[k]=n
    eligible=set(ordinary)|set(roots)
    if not ordinary or not roots:raise ValueError('Schema sem nós ordinários ou raízes reconhecíveis')
    edges=set();visited=0
    for key,k in ids.items():
        if k not in eligible:continue
        n=records[key]
        if not all(isinstance(n.get(f),list) for f in ('in','out')):raise ValueError('Formato de conexões não suportado')
        for f in ('in','out'):
            for target in n[f]:
                visited+=1
                if visited>2*pe.MAX_EDGES:raise ValueError('Excesso de conexões')
                if not isinstance(target,str) or target not in records:raise ValueError('Conexão inválida ou schema novo')
                other=ids.get(target)
                if other in eligible and other!=k:edges.add(tuple(sorted((k,other),key=int)))
    if len(edges)>pe.MAX_EDGES:raise ValueError('Excesso de arestas')
    return roots,ordinary,edges


def draft(raw,doc,game,league,root,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme commit/patch e raiz de classe')
    info,idx,base=pe.inspect(raw);data=validate(doc,game,info['patch']);roots,nodes,edges=graph(data)
    # The operator must verify the class mapping. If an explicit numeric index
    # is present, refuse a conflicting PoB classId rather than guessing.
    spec=pe.bv._root(raw).find('Tree').findall('Spec')[idx]
    selected=next((n for n in data['nodes'].values() if isinstance(n,dict) and str(n.get('skill'))==root),{})
    if 'classStartIndex' in selected and (type(selected['classStartIndex']) is not int or spec.get('classId')!=str(selected['classStartIndex'])):raise ValueError('Índice explícito da classe diverge do PoB; mapeamento não suportado')
    if root not in roots or not set(base)<=set(nodes)|{root}:raise ValueError('Raiz ou nós ativos não reconhecidos como ordinários')
    allowed=set(nodes)|{root};edges=[list(e) for e in sorted(edges,key=lambda e:tuple(map(int,e))) if set(e)<=allowed]
    # Existing allocations must already be connected without special nodes.
    adj={n:set() for n in set(base)|{root}}
    for a,b in edges:
        if a in adj and b in adj:adj[a].add(b);adj[b].add(a)
    seen={root};queue=[root]
    for a in queue:
        for b in adj[a]-seen:seen.add(b);queue.append(b)
    if seen!=set(adj):raise ValueError('Árvore de referência desconectada no subconjunto ordinário')
    out=pe.draft(raw,game,league)
    out.update(source=f"GGG declarado {doc['origin']} {doc['revision']} SHA256 {doc['sha256']}",root=root,nodes=sorted(allowed,key=int),edges=edges)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',choices=REPOS,required=True);p.add_argument('--revision',required=True);p.add_argument('--patch',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--local',type=Path);p.add_argument('--confirm',action='store_true');a=p.parse_args()
    try:
        if a.local:doc=envelope(a.game,a.revision,a.patch,read(a.local,LIMIT),'local-declared',a.confirm)
        else:doc=fetch(a.game,a.revision,a.patch,a.confirm)
        roots,nodes,edges=graph(doc['data'])
        with a.out.open('xb') as f:f.write(canonical(doc,LIMIT+4096))
        print(json.dumps(dict(source=doc['url'],origin=doc['origin'],patch=doc['patch'],sha256=doc['sha256'],roots=roots,ordinary_nodes=len(nodes),edges=len(edges)),ensure_ascii=True));return 0
    except Exception as exc:
        p.exit(1,'Falha: '+type(exc).__name__+'; '+str(exc)+'\n')

if __name__=='__main__':raise SystemExit(main())
