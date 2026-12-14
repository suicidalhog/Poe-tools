"""Offline planning with observed session replays; no market or patch assumptions."""
import collections, math, re, statistics
import progress as pg
import lootcraft as lc


def replay_plans(entries, minutes, capital, min_samples=3):
    """Replay recent sessions in reverse insertion order per strategy.
    Reserve the entire cumulative cost, no reinvestment, no extrapolation.
    """
    minutes=lc.number(minutes,0.01,10080);capital=lc.number(capital,0,1e12)
    if type(min_samples) is not int or not 1<=min_samples<=100:raise ValueError('Amostra mínima inválida')
    if not isinstance(entries,list) or len(entries)>2000:raise ValueError('Histórico inválido')
    groups=collections.defaultdict(list)
    for e in entries:
        if not isinstance(e,dict):raise ValueError('Sessão inválida')
        name=lc.short(e['name']);v=[]
        for k in ('minutes','cost','loot'):
            x=e[k]
            if type(x) not in (int,float) or not math.isfinite(x) or x<0 or x>1e12 or (k=='minutes' and x==0):raise ValueError('Sessão inválida: '+k)
            v.append(float(x))
        groups[name].append(tuple(v))
    rows=[]
    for name,history in groups.items():
        selected=[];used=cost=loot=0.
        for m,c,l in reversed(history):
            if used+m>minutes or cost+c>capital:break
            selected.append((m,c,l));used+=m;cost+=c;loot+=l
        gains=[l-c for m,c,l in selected]
        rows.append(dict(name=name,available=len(history),count=len(selected),minutes=used,cost=cost,loot=loot,net=loot-cost,rate=(loot-cost)*60/used if used else None,losses=sum(g<0 for g in gains),worst=min(gains) if gains else None,median=statistics.median(gains) if gains else None,sufficient=len(selected)>=min_samples))
    return sorted(rows,key=lambda r:(not r['sufficient'],not bool(r['count']),-r['net'],r['name'].casefold()))


def batch_maps(raw,flags,custom=''):
    """Explicit delimiters only; never split the game's own separator lines."""
    if not isinstance(raw,str) or not raw.strip() or len(raw)>300000:raise ValueError('Cole 1 a 30 mapas; limite 300 mil caracteres')
    if not isinstance(custom,str) or len(custom)>4000:raise ValueError('Regras personalizadas excessivas')
    blocks=re.split(r'^\s*=== MAPA ===\s*$',raw,flags=re.M|re.I)
    if len(blocks)>30 or any(not b.strip() for b in blocks):raise ValueError('Use === MAPA === somente entre itens; máximo 30')
    rows=[]
    for i,b in enumerate(blocks,1):
        it=lc.item(b)
        hits=pg.map_inspect(b,flags,custom)
        risk=sum(x[0]=='RISCO' for x in hits);review=len(hits)-risk
        rows.append(dict(index=i,name=it['name'],base=it['base'],risk=risk,review=review,hits=hits,status='RISCO DETECTADO' if risk else 'REVISAR' if review else 'SEM ALERTA RECONHECIDO — segurança não confirmada'))
    return sorted(rows,key=lambda r:(-r['risk'],-r['review'],r['index']))
