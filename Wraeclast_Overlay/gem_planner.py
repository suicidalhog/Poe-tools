"""Bounded support recombination using explicit, scoped compatibility evidence.
Never infers compatibility from names or creates a gem node. Pair approval is
necessary but not sufficient for actual game legality or usable reservation.
"""
import hashlib,itertools,math,xml.etree.ElementTree as ET
from copy import deepcopy
import build_mix as bm
import build_variants as bv
from engine import active_set

MAX_SEARCH=4096
MAX_RECORDS=160


def identity(node):
    n=deepcopy(node);n.tail=None
    return hashlib.sha256(bm._signature(n).encode()).hexdigest()


def discover(raw,group):
    info=bv.inspect(raw);root=bv._root(raw);bv._validate_selected(root)
    parent=root.find('Skills');active=active_set(parent,'SkillSet','activeSkillSet');groups=active.findall('Skill')
    if type(group) is not int or not 1<=group<=len(groups):raise ValueError('Grupo inexistente')
    old=groups[group-1];gems=old.findall('Gem')
    def valid(g):return bool(g.get('gemId')) and g.get('enabled','true')=='true' and not list(g)
    if old.get('enabled','true')!='true' or not 2<=len(gems)<=6 or not all(valid(g) for g in gems):raise ValueError('Grupo deve ter 2 a 6 gemas ativas com gemId explícito, sem elementos filhos')
    base=tuple(identity(g) for g in gems);nodes=dict(zip(base,gems));choices=[{k} for k in base]
    for donor in parent.findall('SkillSet'):
        if donor is active:continue
        ds=donor.findall('Skill')
        if len(ds)!=len(groups):continue
        new=ds[group-1];ng=new.findall('Gem')
        if bm._group_context(old)!=bm._group_context(new) or len(ng)!=len(gems) or not all(valid(g) for g in ng):continue
        for i,g in enumerate(ng):
            k=identity(g);nodes[k]=g;choices[i].add(k)
    if len(nodes)>MAX_RECORDS:raise ValueError('Excesso de gemas candidatas')
    return info,base,nodes,choices


def draft(raw,group,game,league):
    info,base,nodes,_=discover(raw,group)
    return dict(schema_version=1,game=game,league=league,patch=info['patch'],fingerprint=bv.fingerprint(raw),group=group,source='PREENCHER FONTE E VERSÃO',records={k:dict(label=(g.get('nameSpec') or g.get('gemId'))[:120],role=None) for k,g in sorted(nodes.items())},allowed_pairs=[])


def generate(raw,doc,game,league,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme fonte e pares de compatibilidade; revise a build no motor real')
    if not isinstance(doc,dict) or set(doc)!={'schema_version','game','league','patch','fingerprint','group','source','records','allowed_pairs'} or type(doc['schema_version']) is not int or doc['schema_version']!=1:raise ValueError('Formato de regras inválido')
    info,base,nodes,choices=discover(raw,doc['group'])
    if (doc['game'],doc['league'],doc['patch'],doc['fingerprint'])!=(game,league,info['patch'],bv.fingerprint(raw)):raise ValueError('Regras de outro jogo, liga, patch ou build')
    source=doc['source'];records=doc['records'];pairs=doc['allowed_pairs']
    if not isinstance(source,str) or not source.strip() or source=='PREENCHER FONTE E VERSÃO' or len(source)>200 or any(ord(c)<32 for c in source):raise ValueError('Fonte inválida')
    if not isinstance(records,dict) or set(records)!=set(nodes):raise ValueError('Identidades do catálogo não correspondem ao rascunho')
    for r in records.values():
        if not isinstance(r,dict) or set(r)!={'role','label'} or r['role'] not in (None,'active','support') or not isinstance(r['label'],str) or len(r['label'])>120:raise ValueError('Registro inválido')
    if not isinstance(pairs,list) or len(pairs)>MAX_RECORDS*(MAX_RECORDS-1)//2:raise ValueError('Pares inválidos')
    allowed=set()
    for p in pairs:
        if not isinstance(p,list) or len(p)!=2 or any(not isinstance(k,str) or k not in nodes for k in p) or p[0]==p[1] or any(records[k]['role'] is None for k in p):raise ValueError('Par inválido')
        key=frozenset(p)
        if key in allowed:raise ValueError('Par repetido')
        allowed.add(key)
    # Keep active identity and position unchanged. Reject multiple/unknown roles in reference.
    active=[i for i,k in enumerate(base) if records[k]['role']=='active']
    if len(active)!=1 or any(records[k]['role']!='support' for i,k in enumerate(base) if i not in active):raise ValueError('Declare exatamente uma gema ativa e as demais como suportes na referência')
    idx=active[0];options=[(base[i],) if i==idx else tuple(sorted(k for k in ks if records[k]['role']=='support')) for i,ks in enumerate(choices)]
    if math.prod(map(len,options))>MAX_SEARCH:raise ValueError('Mais de 4096 combinações; reduza os conjuntos no PoB')
    def eligible(row):
        # gemId is stable enough for conservative duplicate rejection, not a claim
        # that different IDs always stack or that pairwise rules capture interactions.
        return len({nodes[k].get('gemId') for k in row})==len(row) and all(frozenset(p) in allowed for p in itertools.combinations(row,2))
    candidates=[r for r in itertools.product(*options) if r!=base and eligible(r)]
    candidates.sort(key=lambda r:(sum(a!=b for a,b in zip(r,base)),r))
    if not candidates:raise ValueError('Nenhuma variante com todos os pares explicitamente aprovados')
    recipes=[(None,[],None)]
    for r in candidates[:bv.MAX_VARIANTS-1]:
        name=' / '.join((nodes[k].get('nameSpec') or nodes[k].get('gemId'))[:35] for k in r)
        opt=dict(kind='gem',target=doc['group'],source='regras: '+source,label=name,payload=tuple(nodes[k] for k in r))
        recipes.append((name,[opt],None))
    rows=bm._assemble(raw,info,recipes)
    return rows,dict(eligible=len(candidates),shown=len(rows)-1,source=source,reference_pairs_approved=eligible(base))
