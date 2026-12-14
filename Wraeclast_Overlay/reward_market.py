"""Compare mutually exclusive immediate reward bundles using coherent exchange quotes.
User supplies point cost, actual contents and any currency fee; no mechanics-specific
rules, probabilities, rerolls, deferred rewards or guarantees of sale are inferred.
"""
import math
from decimal import Decimal
import lootcraft as lc
import market_quotes as mq


def parse(text):
    if not isinstance(text,str) or len(text)>16000:raise ValueError('Lista inválida')
    out=[];names=set()
    for line in text.splitlines():
        if not line.strip():continue
        parts=[p.strip() for p in line.split('|')]
        if len(parts)!=4:raise ValueError('Use nome | pontos | taxa monetária | materiais')
        name,points,fee,bundle=parts;name=lc.short(name,100)
        if name.casefold() in names:raise ValueError('Nome de opção repetido')
        names.add(name.casefold());items={};seen=set()
        for material in bundle.split(';'):
            p=material.strip().split('=')
            if len(p)!=2:raise ValueError('Use material=quantidade ou categoria:material=quantidade')
            key=p[0].split(':',1);category,mat=key if len(key)==2 else ('Currency',key[0]);category,mat=lc.short(category),lc.short(mat)
            folded=(category,mat.casefold())
            if folded in seen:raise ValueError('Material repetido na opção')
            seen.add(folded);items[category,mat]=lc.number(p[1],0.000001)
        out.append(dict(name=name,points=lc.number(points),fee=lc.number(fee),items=items))
    if not 1<=len(out)<=20:raise ValueError('Informe 1 a 20 opções')
    return out


def compare(db,game,league,text,point_budget,money_budget,confirmed=False,source=None,now=None,allow_empty=False):
    if confirmed is not True:raise ValueError('Confirme recompensas imediatas e taxas na unidade da cotação')
    pbudget=lc.number(point_budget);mbudget=lc.number(money_budget);options=parse(text)
    eligible=[x for x in options if x['points']<=pbudget and x['fee']<=mbudget]
    if not eligible:
        if allow_empty:return dict(rows=[],unit=None,source=None,oldest=None,latest=None,excluded=len(options))
        raise ValueError('Nenhuma opção cabe nos dois orçamentos')
    # Price the union once: reject cross-source, unit or stale comparisons.
    # Casefold aliases across options so the same material is priced once.
    union={};aliases={}
    for opt in eligible:
        for category,name in opt['items']:
            k=(category,name.casefold());aliases.setdefault(k,(category,name));union[aliases[k]]=1
    q=mq.material_basket(db,game,league,union,source,now)
    prices={(c,n.casefold()):p for c,n,_,p,_ in q['rows']};result=[]
    for opt in eligible:
        gross=sum(amount*prices[c,n.casefold()] for (c,n),amount in opt['items'].items());net=gross-opt['fee']
        if not math.isfinite(net):raise ValueError('Valor fora do intervalo')
        result.append(dict(name=opt['name'],points=opt['points'],fee=opt['fee'],gross=gross,net=net,net_per_point=net/opt['points'] if opt['points'] else None))
    result.sort(key=lambda r:(-r['net'],r['points'],r['name']))
    return dict(rows=result,unit=q['unit'],source=q['source'],oldest=q['oldest'],latest=q['latest'],excluded=len(options)-len(eligible))


def plan(db,game,league,text,point_budget,money_budget,confirmed=False,source=None,now=None):
    """Exact bounded subset search; only independently purchasable offers, one each.
    No rerolls, deferrals, discounts, sale guarantee or game-rule inference.
    """
    options=parse(text)
    if len(options)>16:raise ValueError('Plano combinado: máximo de 16 opções independentes')
    r=compare(db,game,league,text,point_budget,money_budget,confirmed,source,now,allow_empty=True)
    dec=lambda v:Decimal(str(v))
    cap_p,cap_m=dec(lc.number(point_budget)),dec(lc.number(money_budget))
    rows=[(x,dec(x['points']),dec(x['fee']),dec(x['net'])) for x in r['rows'] if x['net']>0]
    best=(Decimal(0),Decimal(0),Decimal(0));chosen=()
    def search(i,points,fee,net,selected):
        nonlocal best,chosen
        score=(net,-fee,-points)
        if score>best:best=score;chosen=selected
        if i==len(rows):return
        x,p,f,n=rows[i]
        search(i+1,points,fee,net,selected)
        if points+p<=cap_p and fee+f<=cap_m:search(i+1,points+p,fee+f,net+n,selected+(x,))
    search(0,Decimal(0),Decimal(0),Decimal(0),())
    return dict(r,selected=list(chosen),net=float(best[0]),fee=float(-best[1]),points=float(-best[2]),point_remaining=float(cap_p+best[2]),money_remaining=float(cap_m+best[1]))
