"""Topology-only order for already imported target allocations, not a PoB build generator."""
from collections import deque
import progress as pg


def plan(raw,start_index,target_index,catalog,chunk,priority=()):
    specs=pg.stages(raw)
    if not 0<=start_index<len(specs) or not 0<=target_index<len(specs) or start_index==target_index:raise ValueError('Escolha dois estágios distintos')
    a,b=specs[start_index],specs[target_index]
    if not a['version'] or a['version']!=b['version']:raise ValueError('Versões de árvore diferentes ou desconhecidas')
    if type(chunk) is not int or not 1<=chunk<=30:raise ValueError('Informe 1 a 30 nós por bloco')
    start,final=set(a['nodes']),set(b['nodes']);nodes=catalog.get('nodes') if isinstance(catalog,dict) else None
    if not start or not start<=final or len(final)>1500:raise ValueError('Estágio inicial deve ser não vazio e subconjunto do final; respeite limite de 1500 nós')
    if not isinstance(nodes,dict) or any(not isinstance(nodes.get(n),dict) for n in final):raise ValueError('IDs ausentes no catálogo')
    # Only regular graph topology: reject explicitly marked special nodes rather than infer rules.
    for n in final-start:
        row=nodes[n]
        if any(row.get(k) for k in ('ascendancyName','isAscendancyStart','isClassStart','isMastery','isJewelSocket','isMultipleChoice','isMultipleChoiceOption','isProxy')) or row.get('classStartIndex') is not None:raise ValueError('Nó especial exige planejamento manual: '+n)
    adj={n:set() for n in final}
    for n in final:
        for k in ('in','out'):
            links=nodes[n].get(k,[])
            if not isinstance(links,list):raise ValueError('Ligações inválidas')
            for v in links:
                v=str(v)
                if v in final and v!=n:adj[n].add(v);adj[v].add(n)
    def reach(seeds,allowed):
        seen=set(seeds);q=deque(sorted(seen,key=int))
        while q:
            for v in sorted(adj[q.popleft()],key=int):
                if v in allowed and v not in seen:seen.add(v);q.append(v)
        return seen
    if reach({min(start,key=int)},start)!=start:raise ValueError('Estágio inicial desconectado; confira raízes e regras especiais')
    if reach(start,final)!=final:raise ValueError('Estágio final desconectado; não há sequência topológica completa')
    if len(priority)>100 or any(n not in final for n in priority):raise ValueError('Alvo prioritário fora do estágio final')
    allocated=set(start);order=[]
    # BFS shortest path through target allocation only, then deterministic frontier.
    for target in dict.fromkeys(priority):
        if target in allocated:continue
        q=deque(sorted(allocated,key=int));parents={n:None for n in allocated}
        while target not in parents:
            n=q.popleft()
            for v in sorted(adj[n],key=int):
                if v not in parents:parents[v]=n;q.append(v)
        path=[];n=target
        while n not in allocated:path.append(n);n=parents[n]
        for n in reversed(path):allocated.add(n);order.append(n)
    while allocated!=final:
        frontier=set().union(*(adj[n] for n in allocated))-allocated
        n=min(frontier,key=int);allocated.add(n);order.append(n)
    return dict(version=a['version'],start=len(start),target=len(final),blocks=[[(n,str(nodes[n].get('name') or n)[:180]) for n in order[i:i+chunk]] for i in range(0,len(order),chunk)])
