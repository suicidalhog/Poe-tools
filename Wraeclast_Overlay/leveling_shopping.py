"""Scoped shopping scenario from explicit PoB leveling transitions and ONE imported collection.
No claim of owned gear or executable trade; never treat missing prices as zero.
"""
from collections import Counter
from decimal import Decimal
import time
import market_comparables as mc
from market_history import freshness
from leveling_loadout import loadout
from engine import item_label
import lootcraft as lc


def plan(raw,level,snapshot,game,league,unit,budget,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Confirme referência PoB e origem autorizada da coleta.')
    now=time.time() if now is None else now
    budget=Decimal(str(lc.number(budget)))
    if (snapshot['game'],snapshot['league'],snapshot['unit'])!=(game,league,unit) or not freshness(game,snapshot['observed_at'],now):raise ValueError('Coleta incompatível ou expirada; sem conversão implícita.')
    x=loadout(raw,level)
    if x['gear'] is None or x['next_gear'] is None:raise ValueError('Dois estágios de equipamento inequívocos são necessários.')
    changes=[(slot,new) for slot,old,new in x['changes'] if new]
    if len(changes)>40:raise ValueError('Excesso de slots; revise o PoB.')
    grouped={};unknown=[]
    for slot,text in changes:
        try:sig=mc.fingerprint(text)
        except ValueError as e:unknown.append((slot,item_label(text),str(e)));continue
        grouped.setdefault(sig,[]).append((slot,text))
    rows=[];subtotal=Decimal(0)
    for group in grouped.values():
        slots=tuple(s for s,_ in group);label=item_label(group[0][1]);q=mc.evaluate(snapshot,group[0][1],True,now);count=len(group)
        if q['median'] is None or q['count']<count:
            unknown.extend((s,label,'Amostra insuficiente para quantidade solicitada') for s in slots);continue
        value=Decimal(str(q['median']))*count;subtotal+=value
        rows.append(dict(slots=slots,label=label,quantity=count,count=q['count'],median=q['median'],subtotal=str(value)))
    return dict(rows=rows,unknown=unknown,subtotal=str(subtotal),budget=str(budget),complete=not unknown,within=subtotal<=budget if not unknown else None,partial_exceeds=subtotal>budget,unit=unit,source=snapshot['source'],observed_at=snapshot['observed_at'],stage=x['next_gear_title'],removed=[slot for slot,old,new in x['changes'] if not new])


def report(x):
    out=['CESTA DE EQUIPAMENTOS — próximo estágio PoB (cenário de referência, não inventário)',f"Estágio: {x['stage']} | fonte declarada: {x['source']} | "+time.strftime('%d/%m/%Y %H:%M:%S %z',time.localtime(x['observed_at']))]
    for r in x['rows']:out.append(f"{', '.join(r['slots'])}: {r['label']} | {r['quantity']} × mediana {r['median']:g} {x['unit']} | {r['count']} anúncios | subtotal {r['subtotal']}")
    for slot,label,why in x['unknown']:out.append(f'{slot}: {label} | preço desconhecido: {why}')
    out.append(f"Subtotal de referências conhecidas: {x['subtotal']} {x['unit']} | orçamento {x['budget']} {x['unit']}")
    if not x['complete']:out.append('Cesta incompleta; orçamento total indeterminado.'+(' Subtotal já excede orçamento.' if x['partial_exceeds'] else ''))
    else:out.append('Cesta de alterações cotadas '+('dentro' if x['within'] else 'fora')+' do orçamento de referência.')
    if x['removed']:out.append('Slots removidos (sem crédito de revenda): '+', '.join(x['removed']))
    out.append('Uma única coleta, medianas de anúncios, sem compra automática, gemas, taxas ou revenda. PoB não confirma itens possuídos, requisitos ou disponibilidade.')
    return '\n'.join(out)
