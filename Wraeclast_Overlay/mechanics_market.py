"""Price observed multi-resource offers with one coherent local market basket.
No inferred mechanics rules, future return, reroll or network calls.
"""
from decimal import Decimal
from datetime import datetime, timezone
import lootcraft as lc
import market_quotes as mq
import resource_planner as rp


def optimize(db, game, league, document, confirmed=False, source=None, now=None):
    if confirmed is not True:
        raise ValueError('Confirme custos exibidos, independência, exclusões e origem das cotações')
    if not isinstance(document, dict) or set(document) != {'unit','capacities','options'}:
        raise ValueError('Informe unit, capacities e options')
    unit=lc.short(document['unit'])
    caps=document['capacities']; options=document['options']
    if not isinstance(caps,dict) or not 1<=len(caps)<=6 or unit not in caps:
        raise ValueError('Informe 1 a 6 recursos, incluindo a unidade monetária')
    if not isinstance(options,list) or not 1<=len(options)<=16:
        raise ValueError('Informe 1 a 16 opções')
    caps={k:lc.number(v) for k,v in caps.items()}
    union={}; aliases={}; rows=[]; seen=set(); bundles={}
    for r in options:
        if not isinstance(r,dict) or not {'name','costs'}<=r.keys() or not r.keys()<={'name','costs','kind','group','required','materials'}:
            raise ValueError('Campos de opção inválidos')
        name=lc.short(r['name'],100); key=name.casefold()
        if key in seen:raise ValueError('Nome de opção repetido')
        seen.add(key);kind=r.get('kind','buy');costs=r['costs'];required=r.get('required',False)
        if not isinstance(costs,dict) or not costs.keys()<=caps.keys():raise ValueError('Recurso desconhecido')
        costs={k:lc.number(v) for k,v in costs.items()}
        row={'name':name,'costs':costs,'kind':kind,'group':r.get('group',''),'required':required}
        materials=r.get('materials',[])
        if kind=='reserve':
            if required is not True or materials!=[] or costs.get(unit,0)!=0:
                raise ValueError('Reserva obrigatória: somente recursos não monetários, sem materiais recebidos')
            row['net_value']=None
        elif kind=='buy':
            if not isinstance(materials,list) or not 1<=len(materials)<=20:raise ValueError('Compra exige 1 a 20 materiais observados')
            bundle={}
            for m in materials:
                if not isinstance(m,dict) or set(m)!={'category','name','quantity'}:raise ValueError('Material inválido')
                category=lc.short(m['category']);mat=lc.short(m['name']);q=lc.number(m['quantity'],.000001)
                k=(category,mat.casefold())
                if k in bundle:raise ValueError('Material repetido na opção')
                bundle[k]=q;aliases.setdefault(k,(category,mat));union[aliases[k]]=1
            bundles[name]=bundle;row['net_value']=0
        else:raise ValueError('Tipo de opção inválido')
        rows.append(row)
    # Validate even infeasible options and never silently omit unpriced alternatives.
    rp.plan(caps,rows,True)
    quote=mq.material_basket(db,game,league,union,source,now) if union else None
    if quote is not None and quote['unit']!=unit:raise ValueError('Unidade da cotação diferente do orçamento; sem conversão implícita')
    prices={(c,n.casefold()):Decimal(str(p)) for c,n,_,p,_ in quote['rows']} if quote else {}
    values=[]
    for r in rows:
        if r['kind']=='reserve':continue
        gross=sum((Decimal(str(q))*prices[k] for k,q in bundles[r['name']].items()),Decimal(0))
        fee=Decimal(str(r['costs'].get(unit,0)));net=gross-fee
        r['net_value']=str(net);values.append({'name':r['name'],'gross':float(gross),'fee':float(fee),'net':float(net)})
    result=rp.plan(caps,rows,True)
    return dict(result,unit=unit,source=quote['source'] if quote else None,oldest=quote['oldest'] if quote else None,latest=quote['latest'] if quote else None,values=values)


def report(result):
    u=result['unit']; lines=['RECOMPENSAS + RECURSOS — valores de referência locais',
        f"Unidade: {u} | fonte: {result['source'] or 'N/D (somente reservas)'}",
        f"Líquido imediato estimado: {result['net_now']:g} {u}",
        'Sem valor futuro, retorno, reroll ou garantia de venda.','', 'Seleção:']
    if result['oldest'] is not None:
        fmt=lambda stamp:datetime.fromtimestamp(stamp,timezone.utc).isoformat(timespec='seconds')
        lines.insert(2,f"Coletas UTC: {fmt(result['oldest'])} — {fmt(result['latest'])}")
    selected=set(result['selected']);reserved=set(result['reserved'])
    for n in result['selected']:
        lines.append('  '+n+(' — reserva, não recebida' if n in reserved else ' — aquisição imediata'))
    if not selected:lines.append('  Nenhuma opção')
    lines+=['','Recursos restantes:']+[f'  {k}: {v:g}' for k,v in result['remaining'].items()]
    lines+=['','Alternativas precificadas:']+[f"  {v['name']}: bruto {v['gross']:g}; taxa {v['fee']:g}; líquido {v['net']:g} {u}" for v in result['values']]
    return '\n'.join(lines)
