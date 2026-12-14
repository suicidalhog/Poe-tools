"""Independent planning models, not a replacement for game/PoB calculations."""
import math
from itertools import combinations
from fractions import Fraction


def integer(value, upper=10**9):
    if type(value) is not int or not 0 <= value <= upper:
        raise ValueError('Esperado inteiro não negativo dentro do limite')
    return value


def fraction(value):
    if type(value) not in (int, float, str) or len(str(value)) > 40:
        raise ValueError('Número inválido')
    try:
        n = Fraction(str(value))
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError('Número inválido') from exc
    if abs(n)>10**9 or n.denominator>10**9:
        raise ValueError('Número fora do limite')
    return n


def reservation_plan(game, resource, capacity, reserve, skills):
    """Use FINAL integer reservations per skill for one set. Maximize supplied priorities."""
    if (game, resource) not in {('PoE 1','Mana'),('PoE 1','Life'),('PoE 2','Spirit'),('PoE 2','Mana'),('PoE 2','Life')}:
        raise ValueError('Recurso incompatível')
    capacity, reserve = integer(capacity), integer(reserve)
    if reserve>capacity or not isinstance(skills,list) or len(skills)>16:
        raise ValueError('Limite de reserva inválido ou mais de 16 habilidades')
    rows=[];names=set()
    for s in skills:
        if not isinstance(s,dict):raise ValueError('Habilidade inválida')
        name=s.get('name');required=s.get('required',False)
        if not isinstance(name,str) or not name.strip() or len(name)>120 or name.strip().casefold() in names or type(required) is not bool:
            raise ValueError('Nome duplicado/inválido ou required inválido')
        name=name.strip();names.add(name.casefold());rows.append((name,integer(s.get('cost')),integer(s.get('priority',1),10000),required))
    budget=capacity-reserve;mandatory=[r for r in rows if r[3]];optional=[r for r in rows if not r[3]]
    base=sum(r[1] for r in mandatory);score=sum(r[2] for r in mandatory)
    total=sum(r[1] for r in rows)
    result={'all_cost':total,'all_fit':total<=budget,'budget':budget,'capacity':capacity,'minimum_free':reserve,'feasible':base<=budget,'selected':None,'free':None,'priority':None}
    if base>budget:return result
    best=(score,-base);chosen=mandatory
    for n in range(1,len(optional)+1):
        for group in combinations(optional,n):
            cost=base+sum(r[1] for r in group)
            if cost>budget:continue
            rank=(score+sum(r[2] for r in group),-cost)
            if rank>best:best=rank;chosen=mandatory+list(group)
    result.update(selected=[r[0] for r in chosen],free=capacity+best[1],priority=best[0]);return result


def simplified_reservation(base, efficiency, multiplier=1, additional=0):
    """Unrounded approximation only; all factors explicit, no stacking claims."""
    base,eff,mult,extra=map(fraction,(base,efficiency,multiplier,additional))
    if min(base,mult,extra)<0 or eff<=-100:raise ValueError('Parâmetros inválidos')
    return (base*mult+extra)/(1+eff/100)


def chromatic_plan(game, desired, probabilities, methods):
    """IID RGB-only model, with a fixed number of guaranteed sockets per color."""
    if game!='PoE 1':raise ValueError('Modelo RGB apenas para PoE 1')
    if not isinstance(desired,list) or len(desired)!=3 or not isinstance(probabilities,list) or len(probabilities)!=3:
        raise ValueError('Informe listas R,G,B')
    desired=tuple(integer(x,6) for x in desired);n=sum(desired)
    p=tuple(fraction(x) for x in probabilities)
    if not 1<=n<=6 or min(p)<0 or sum(p)!=1:raise ValueError('1–6 sockets; probabilidades somam exatamente 1')
    if not isinstance(methods,list) or not 1<=len(methods)<=30:raise ValueError('Informe 1–30 métodos')
    results=[];names=set()
    for m in methods:
        if not isinstance(m,dict):raise ValueError('Método inválido')
        name=m.get('name');forced=m.get('forced');cost=fraction(m.get('cost'))
        if not isinstance(name,str) or not name.strip() or len(name)>120 or name.strip().casefold() in names or cost<=0 or not isinstance(forced,list) or len(forced)!=3:raise ValueError('Método inválido')
        name=name.strip();names.add(name.casefold());forced=tuple(integer(x,6) for x in forced)
        if sum(forced)>n:raise ValueError('Sockets garantidos excedem total')
        remaining=tuple(d-f for d,f in zip(desired,forced));prob=Fraction(0)
        if min(remaining)>=0:
            prob=Fraction(math.factorial(sum(remaining)),math.prod(math.factorial(x) for x in remaining))
            for chance,count in zip(p,remaining):prob*=chance**count
        attempts=1/prob if prob else None
        quantile=None
        if prob:quantile=1 if prob==1 else math.ceil(math.log(0.1)/math.log1p(-float(prob))) if float(prob)<1 else 1
        results.append({'name':name,'probability':float(prob),'expected_attempts':float(attempts) if attempts else None,'expected_cost':float(cost*attempts) if attempts else None,'attempts_90':quantile})
    return sorted(results,key=lambda r:(r['expected_cost'] is None,r['expected_cost'] or 0))
