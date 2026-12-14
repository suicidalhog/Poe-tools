"""One-attempt acquisition scenario using recent exact-text asks and material history.
Never infers a recipe, success probability, sale value or net profit.
"""
import math,time
import lootcraft as lc
import market_comparables as mc
import market_quotes as mq


def quantities(text):
    if not isinstance(text,str) or len(text)>12000:raise ValueError('Lista de materiais inválida')
    result={};seen=set()
    for line in text.splitlines():
        if not line.strip():continue
        parts=[x.strip() for x in line.split(';')]
        if len(parts)==2:category='Currency';name,amount=parts
        elif len(parts)==3:category,name,amount=parts
        else:raise ValueError('Use nome; quantidade ou categoria; nome; quantidade')
        key=(lc.short(category),lc.short(name));fold=(key[0],key[1].casefold())
        if fold in seen:raise ValueError('Material repetido')
        seen.add(fold);result[key]=lc.number(amount,0.000001)
    if not 1<=len(result)<=100:raise ValueError('Informe 1 a 100 materiais')
    return result


def scenario(db,snapshot,base,target,materials,budget,confirmed=False,source=None,now=None,target_snapshot=None):
    if confirmed is not True:raise ValueError('Confirme a origem, a unidade e os materiais de uma tentativa')
    now=time.time() if now is None else now
    b=lc.item(base);t=lc.item(target)
    if b['base']!=t['base'] or b['ilvl']!=t['ilvl'] or t['rarity']!='Rare' or b['rarity'] not in ('Normal','Magic','Rare'):
        raise ValueError('Exige base inicial e raro final de mesma base e item level')
    if b['flags'] or b['special'] or t['flags'] or t['special']:
        raise ValueError('Estados especiais exigem avaliação manual')
    if mc.fingerprint(base)==mc.fingerprint(target):raise ValueError('Base inicial e alvo precisam ser distintos')
    other=snapshot if target_snapshot is None else target_snapshot
    for k in ('game','league','source','unit'):
        if snapshot[k]!=other[k]:raise ValueError('Coletas de ofertas incompatíveis: '+k)
    x=mc.evaluate(snapshot,base,True,now);y=mc.evaluate(other,target,True,now)
    if x['median'] is None or y['median'] is None:raise ValueError('São necessárias cinco ofertas de texto idêntico de cada item; não usamos rolls próximos')
    q=mq.material_basket(db,snapshot['game'],snapshot['league'],quantities(materials),source,now)
    if q['unit']!=snapshot['unit']:raise ValueError('Moedas de referência distintas; não há conversão implícita')
    if max(q['latest'],snapshot['observed_at'],other['observed_at'])-min(q['oldest'],snapshot['observed_at'],other['observed_at'])>300:raise ValueError('Coletas de ofertas e materiais separadas por mais de cinco minutos')
    total=x['median']+q['total'];budget=lc.number(budget)
    if not math.isfinite(total):raise ValueError('Total inválido')
    return dict(base=x,target=y,materials=q,total=total,budget=budget,within=total<=budget,trade_within=y['median']<=budget,difference=y['median']-total,unit=q['unit'])


def report(x):
    u=x['unit'];b=x['base'];t=x['target'];q=x['materials']
    date=lambda stamp:time.strftime('%Y-%m-%d %H:%M:%S %z',time.localtime(stamp))
    return '\n'.join([f"{b['game']} / {b['league']} | moeda {u}",
        f"Base inicial: mediana de {b['count']} anúncios idênticos = {b['median']:g} {u}",
        f"Alvo pronto: mediana de {t['count']} anúncios idênticos = {t['median']:g} {u}",
        f"Fonte de ofertas declarada: {b['source']} | {date(b['observed_at'])} (base) | {date(t['observed_at'])} (alvo)",
        f"Fonte de materiais: {q['source']} | {date(q['oldest'])} — {date(q['latest'])}",
        *[f"{c} / {n}: {a:g} × {p:g} = {v:g} {u}" for c,n,a,p,v in q['rows']],
        f"Materiais: {q['total']:g} {u}",f"Aquisição + materiais para UMA tentativa: {x['total']:g} {u}",
        f"Orçamento: {x['budget']:g} {u} | tentativa {'dentro' if x['within'] else 'fora'} | compra pela mediana {'dentro' if x['trade_within'] else 'fora'}",
        f"Diferença nominal (alvo menos tentativa): {x['difference']:+g} {u}",
        'Preços anunciados e cotações, não vendas. Quantidades e método informados pelo usuário, sem validação de receita. A diferença não é lucro esperado; não considera probabilidade, falhas, repetição, taxas ou revenda. Fontes distintas não comprovam negócio executável.'])
