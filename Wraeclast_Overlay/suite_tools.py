"""Local intelligence primitives. No market estimates or engine calculations invented."""
import json, math, random, re, collections
from pathlib import Path
import intelligence as bi
import progress as pg
import companion
import lootcraft as lc
import storage


def build_report(raw, resist_target=75, life_target=0, ehp_target=0, dps_target=0, *, calculated=None):
    """Saved snapshot, user-defined thresholds, no causal diagnosis."""
    targets={k:lc.number(resist_target,0,100) for k in ('FireResist','ColdResist','LightningResist')}
    targets.update(Life=lc.number(life_target),TotalEHP=lc.number(ehp_target),FullDPS=lc.number(dps_target))
    snap=bi.snapshot(raw); rows=[]
    if calculated is not None:snap=dict(snap,stats=calculated)
    for key,target in targets.items():
        if target==0:continue
        val=snap['stats'].get(key)
        rows.append((key,val,target,None if val is None else max(0,target-val)))
    return snap,rows


def upgrade_screen(base,entries,budget,objective,max_ehp_loss=0,max_dps_loss=0):
    ehp=lc.number(max_ehp_loss,0,100);dps=lc.number(max_dps_loss,0,100)
    return [r for r in bi.rank(base,entries,budget,objective) if r[2] is not None and r[3] is not None and r[2]>=-dps and r[3]>=-ehp]


def library(profiles,game,league,clazz='',min_dps=0,min_ehp=0,budget=None):
    if game not in ('PoE 1','PoE 2'):raise ValueError('Jogo inválido')
    dps=lc.number(min_dps);ehp=lc.number(min_ehp);budget=None if budget in (None,'') else lc.number(budget)
    rows=[]
    for key,p in profiles.items():
        try:
            g,l,c=json.loads(key)
            if (g,l)!=(game,league) or not p.get('raw_pob'):continue
            snap=bi.snapshot(p['raw_pob'])
            if clazz and clazz.casefold() not in snap['class'].casefold():continue
            if any(target and (snap['stats'].get(k) is None or snap['stats'][k]<target) for k,target in [('FullDPS',dps),('TotalEHP',ehp)]):continue
            cost=p.get('library_cost');cost=lc.number(cost) if cost is not None else None
            if budget is not None and (cost is None or p.get('library_cost_unit')!='Divine' or cost>budget):continue
            rows.append(dict(profile=key,name=c,snapshot=snap,cost=cost,unit=p.get('library_cost_unit')))
        except (ValueError,TypeError,KeyError,AttributeError):continue
        except Exception:continue # malformed individual saved build cannot break list
    return rows


def draw_build(rows,rng=None):
    if not rows:raise ValueError('Nenhuma build local satisfaz os critérios. Importe builds em perfis separados.')
    return (rng or random.SystemRandom()).choice(rows)


def tree_graph(raw,a,b,catalog):
    """Topology of exact imported allocations; no invented edges or official coordinates."""
    diff=companion.tree_delta(raw,a,b);specs=pg.stages(raw)
    nodes=catalog.get('nodes') if isinstance(catalog,dict) else None
    if not isinstance(nodes,dict):raise ValueError('Catálogo de árvore sem nodes')
    selected=set().union(*map(set,diff.values()))
    if len(selected)>1500:raise ValueError('Seleção muito grande')
    present={n:nodes[n] for n in selected if isinstance(nodes.get(n),dict)}
    edges=set();labels={}
    for n,row in present.items():
        labels[n]=str(row.get('name') or n)[:200]
        for field in ('out','in'):
            links=row.get(field,[])
            if not isinstance(links,list):continue
            for other in links:
                other=str(other)
                if other in present and other!=n:edges.add(tuple(sorted((n,other),key=int)))
    return dict(diff=diff,labels=labels,edges=sorted(edges),missing=sorted(selected-set(present),key=int),version=specs[a]['version'])


def graph_layout(graph):
    """Bounded breadth-first layout. Disconnected components shown separately."""
    adj={n:set() for n in graph['labels']}
    for a,b in graph['edges']:adj[a].add(b);adj[b].add(a)
    coords={};visited=set();offset=0
    for start in sorted(adj,key=int):
        if start in visited:continue
        q=collections.deque([(start,0)]);visited.add(start);layers=collections.defaultdict(list)
        while q:
            n,d=q.popleft();layers[d].append(n)
            for v in sorted(adj[n],key=int):
                if v not in visited:visited.add(v);q.append((v,d+1))
        for depth,ns in layers.items():
            for i,n in enumerate(ns):coords[n]=(50+depth*100,50+(offset+i)*60)
        offset+=max(map(len,layers.values()))+1
    return coords


def generate_filter(bases,ilvl=0,original=''):
    """Only prepend explicit Show rules. No Hide, no edits to original source."""
    ilvl=lc.number(ilvl,0,100)
    if ilvl!=int(ilvl):raise ValueError('Item level deve ser inteiro')
    if not isinstance(original,str) or len(original)>2_000_000:raise ValueError('Filtro original muito grande')
    names=list(dict.fromkeys(x.strip() for x in bases.splitlines() if x.strip()))
    if not 1<=len(names)<=100 or any(len(n)>120 or any(c in n for c in '"\\#') or any(ord(c)<32 for c in n) for n in names):raise ValueError('Informe 1 a 100 bases exatas, sem aspas ou controles')
    lines=['# Wraeclast: destaques manuais; confirme nomes no jogo.','Show','    BaseType == '+' '.join('"'+n+'"' for n in names)]
    if ilvl:lines.append(f'    ItemLevel >= {int(ilvl)}')
    lines+=['    SetBorderColor 215 182 117 255','    SetFontSize 40','']
    # New standalone filter deliberately does not hide any other drops.
    return '\n'.join(lines)+'\n'+(original if original else 'Show\n')


def export_filter(path,text):
    path=Path(path)
    if path.suffix.lower()!='.filter':raise ValueError('Use extensão .filter')
    # New file only, explicit no overwriting.
    with path.open('x',encoding='utf-8',newline='\n') as f:f.write(text)


def reward_rank(text,budget):
    """Manual reward alternatives, one monetary unit. Not game-mechanic simulation."""
    budget=lc.number(budget);rows=[];seen=set()
    if len(text)>12000:raise ValueError('Entrada excessiva')
    for line in text.splitlines():
        if not line.strip():continue
        fields=line.split(';')
        if len(fields)!=4:raise ValueError('Use nome; custo; valor líquido se sucesso; chance %')
        name=lc.short(fields[0],100);cost=lc.number(fields[1]);value=lc.number(fields[2]);p=lc.number(fields[3],0,100)/100
        if name.casefold() in seen:raise ValueError('Opção repetida')
        seen.add(name.casefold())
        if cost<=budget:rows.append(dict(name=name,cost=cost,value=value,p=p,net=p*value-cost,risk=(1-p if cost>0 else 0)+(p if value<cost else 0)))
    if not seen:raise ValueError('Informe opções')
    return sorted(rows,key=lambda r:(-r['net'],r['risk'],r['cost']))


def farm_advice(entries):
    rows=pg.atlas_rank(entries)
    return [(n,k,m,p,rate,'amostra curta' if k<5 or m<60 else 'histórico observado') for n,k,m,p,rate in rows]


def local_advice(raw,entries,budget,objective,farm,map_text='',flags=None,targets=(75,0,0,0)):
    lines=['ASSISTENTE LOCAL — sem IA externa, sem dados de mercado inventados.']
    if raw:
        base,checks=build_report(raw,*targets)
        lines.append('Build: '+base['class']+' / '+base['asc']+' (métricas salvas, não recalculadas).')
        for k,v,t,gap in checks:
            if gap is None:lines.append(bi.METRICS[k]+': desconhecida; reexporte no PoB.')
            elif gap:lines.append(f'{bi.METRICS[k]}: {v:g}; {gap:g} abaixo da referência configurável {t:g}.')
        ranked=upgrade_screen(base,entries,budget,objective)
        if ranked:lines.append('Upgrade sem perda conhecida de DPS/EHP: '+ranked[0][1]['name']+' (preço informado; snapshot salvo).')
        else:lines.append('Sem upgrade confirmado que satisfaça orçamento e restrições.')
    else:lines.append('Importe uma build para diagnóstico.')
    rows=farm_advice(farm)
    if rows:lines.append(f'Farm histórico: {rows[0][0]} | {rows[0][4]:.3g} moeda/h | {rows[0][5]}. Não é previsão.')
    if map_text.strip():
        hits=pg.map_inspect(map_text,flags or {})
        lines.extend(f'Mapa: {risk} — {label}' for risk,label,_ in hits)
        if not hits:lines.append('Mapa: nenhum alerta reconhecido; segurança não confirmada.')
    lines.append('Mercado, preço exato e custos automáticos continuam bloqueios de lançamento.')
    return '\n'.join(lines)
