"""Experimental expansions of a simple passive tree on a declared ordinary graph.
Only adds nodes, one point each. No mastery, weapon sets, jewels or ascendancy logic.
The graph is evidence supplied by the user, not a certified game catalog.
"""
import re
from collections import deque
import build_variants as bv
import build_mix as bm

MAX_NODES=12000
MAX_EDGES=60000
MAX_TARGETS=10
ID=re.compile(r'[1-9][0-9]{0,9}\Z')


def inspect(raw):
    info=bv.inspect(raw);root=bv._root(raw);bv._validate_selected(root)
    idx=next(int(t['id'])-1 for t in info['trees'] if t['active']);spec=root.find('Tree').findall('Spec')[idx]
    permitted={'id','title','treeVersion','classId','ascendClassId','secondaryAscendClassId','className','ascendClassName','nodes'}
    if set(spec.attrib)-permitted or list(spec) or (spec.text or '').strip():raise ValueError('Árvore não simples: URL, especializações ou metadados exigem validação externa')
    nodes=spec.get('nodes','').split(',')
    if not nodes or not all(ID.fullmatch(k) for k in nodes) or len(nodes)!=len(set(nodes)) or len(nodes)>MAX_NODES:raise ValueError('Nós ativos ausentes, inválidos ou duplicados')
    return info,idx,nodes


def draft(raw,game,league):
    info,_,nodes=inspect(raw)
    return dict(schema_version=1,game=game,league=league,patch=info['patch'],fingerprint=bv.fingerprint(raw),source='PREENCHER FONTE E VERSÃO',root=None,nodes=nodes,edges=[],targets=[],additional_points=0)


def generate(raw,doc,game,league,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme grafo de nós ordinários, raiz de classe e pontos livres')
    info,idx,base=inspect(raw)
    keys={'schema_version','game','league','patch','fingerprint','source','root','nodes','edges','targets','additional_points'}
    if not isinstance(doc,dict) or set(doc)!=keys or type(doc['schema_version']) is not int or doc['schema_version']!=1:raise ValueError('Formato de grafo inválido')
    if (doc['game'],doc['league'],doc['patch'],doc['fingerprint'])!=(game,league,info['patch'],bv.fingerprint(raw)):raise ValueError('Grafo de outro contexto')
    source=doc['source'];nodes=doc['nodes'];edges=doc['edges'];targets=doc['targets'];root=doc['root'];budget=doc['additional_points']
    if not isinstance(source,str) or not source.strip() or len(source)>200 or source=='PREENCHER FONTE E VERSÃO' or any(ord(c)<32 for c in source):raise ValueError('Fonte inválida')
    def valid_ids(ids,maxsize):return isinstance(ids,list) and 1<=len(ids)<=maxsize and all(isinstance(k,str) and ID.fullmatch(k) for k in ids) and len(set(ids))==len(ids)
    if not valid_ids(nodes,MAX_NODES) or not valid_ids(targets,MAX_TARGETS) or type(budget) is not int or not 1<=budget<=40:raise ValueError('Nós, metas ou pontos inválidos (1–40 pontos adicionais)')
    graph={k:set() for k in nodes}
    if not isinstance(root,str) or root not in graph or not set(base+targets)<=set(graph) or set(targets)&(set(base)|{root}):raise ValueError('Raiz, nós existentes ou metas incompatíveis')
    if not isinstance(edges,list) or len(edges)>MAX_EDGES:raise ValueError('Arestas inválidas')
    for e in edges:
        if not isinstance(e,list) or len(e)!=2 or any(not isinstance(k,str) or k not in graph for k in e) or e[0]==e[1] or e[1] in graph[e[0]]:raise ValueError('Aresta inválida ou repetida')
        a,b=e;graph[a].add(b);graph[b].add(a)
    graph={k:tuple(sorted(v,key=int)) for k,v in graph.items()};start=set(base)|{root}
    visited={root};q=deque([root])
    while q:
        for n in graph[q.popleft()]:
            if n in start and n not in visited:visited.add(n);q.append(n)
    if visited!=start:raise ValueError('Árvore original não conectada à raiz declarada')
    def path(selected,target):
        if target in selected:return []
        queue=deque(sorted(selected,key=int));prev={k:None for k in selected}
        while queue:
            a=queue.popleft()
            for n in graph[a]:
                if n in prev:continue
                prev[n]=a
                if n==target:
                    out=[]
                    while n not in selected:out.append(n);n=prev[n]
                    return out[::-1]
                queue.append(n)
        return None
    results=[];seen=set();excluded=[]
    def add(label,additions):
        key=frozenset(additions)
        if key and key not in seen:seen.add(key);results.append((label,additions))
    for t in targets:
        p=path(start,t)
        if p is None or len(p)>budget:excluded.append(t)
        else:add('Rota até '+t,p)
    # Greedy in explicit target order; not a global Steiner-tree optimum.
    selected=set(start);new=[]
    for t in targets:
        p=path(selected,t)
        if p is not None and len(new)+len(p)<=budget:selected.update(p);new.extend(p)
    add('Rotas em ordem de prioridade',new)
    if not results:raise ValueError('Nenhuma meta alcançável dentro dos pontos livres')
    recipes=[(None,[],None)]
    for label,added in results:
        opt=dict(kind='tree_expansion',target=idx+1,source='grafo: '+source,label=f'{label} | +{len(added)} pontos',payload=tuple(base+added));recipes.append((opt['label'],[opt],None))
    rows=bm._assemble(raw,info,recipes)
    return rows,dict(source=source,excluded_single_targets=excluded,budget=budget,shown=len(rows)-1)
