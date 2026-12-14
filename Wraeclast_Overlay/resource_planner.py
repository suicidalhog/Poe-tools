"""Exact multi-resource selection of explicitly observed rewards.
No assumed Ritual/Expedition rules, future returns or reroll probabilities.
"""
from decimal import Decimal, InvalidOperation
import lootcraft as lc


def plan(capacities,options,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme custos exibidos, independência e exclusões')
    if not isinstance(capacities,dict) or not 1<=len(capacities)<=6:raise ValueError('1 a 6 recursos')
    dec=lambda v:Decimal(str(lc.number(v)))
    keys=list(capacities);caps=tuple(dec(capacities[k]) for k in keys)
    if any(not isinstance(k,str) or not k.strip() or len(k)>60 for k in keys):raise ValueError('Nome de recurso inválido')
    if not isinstance(options,list) or not 1<=len(options)<=16:raise ValueError('1 a 16 opções')
    data=[];seen=set();groups=set()
    for r in options:
        if not isinstance(r,dict):raise ValueError('Opção inválida')
        name=lc.short(r['name']);group=r.get('group','');kind=r.get('kind','buy');required=r.get('required',False)
        if name.casefold() in seen or not isinstance(group,str) or len(group)>100 or type(required) is not bool or kind not in ('buy','reserve'):raise ValueError('Opção duplicada ou inválida')
        seen.add(name.casefold());group=group.strip().casefold()
        if required and group and group in groups:raise ValueError('Obrigatórias mutuamente exclusivas')
        if required and group:groups.add(group)
        costs=r.get('costs')
        if not isinstance(costs,dict) or not costs.keys()<=capacities.keys():raise ValueError('Recurso desconhecido')
        cost=tuple(dec(costs.get(k,0)) for k in keys)
        if kind=='reserve':
            if not required or r.get('net_value') is not None:raise ValueError('Reserva futura deve ser explícita, obrigatória e sem valor atribuído')
            value=Decimal(0)
        else:
            # Net value may be negative. Required choices can have negative return.
            try:value=Decimal(str(r['net_value']))
            except (InvalidOperation,KeyError):raise ValueError('Valor líquido inválido') from None
            if not value.is_finite() or abs(value)>Decimal('1e12'):raise ValueError('Valor líquido inválido')
        data.append((name,group,cost,value,required,kind))
    best=None;choice=();used=()
    def walk(i,spend,value,exclusive,selected):
        nonlocal best,choice,used
        if i==len(data):
            # lexicographic tie-break, never add pointless zero-net optional purchases
            score=(value,-len(selected),tuple(-s for s in spend))
            if best is None or score>best:best=score;choice=selected;used=spend
            return
        name,group,cost,v,required,kind=data[i]
        if not required:walk(i+1,spend,value,exclusive,selected)
        if not required and v<=0:return
        new=tuple(a+b for a,b in zip(spend,cost))
        if any(a>b for a,b in zip(new,caps)) or group and group in exclusive:return
        walk(i+1,new,value+v,exclusive|{group} if group else exclusive,selected+(i,))
    walk(0,tuple(Decimal(0) for _ in keys),Decimal(0),set(),())
    if best is None:raise ValueError('Reservas/compras obrigatórias excedem recursos ou conflitam')
    return {'selected':[data[i][0] for i in choice], 'reserved':[data[i][0] for i in choice if data[i][-1]=='reserve'],'net_now':float(best[0]),'spent':dict(zip(keys,map(float,used))),'remaining':dict(zip(keys,(float(c-s) for c,s in zip(caps,used)))),'status':'OBSERVED_INPUTS_ONLY_NO_FUTURE_VALUE'}
