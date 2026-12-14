"""Incremental equipment acquisition scenario; one imported asking-price collection.
No implicit inventory, resale, gem cost, full build budget or execution of trades.
"""
from decimal import Decimal
import time
from engine import active_set,item_label
import build_variants as bv
import intelligence as bi
import market_comparables as mc
from market_history import freshness


def gear(raw):
    root=bv._root(raw);bv._validate_selected(root)
    items=root.find('Items');chosen=active_set(items,'ItemSet','activeItemSet')
    index={i.get('id'):(i.text or '').strip() for i in items.findall('Item')}
    slots=chosen.findall('Slot')
    if len(slots)>40:raise ValueError('Mais de 40 slots; revise o conjunto.')
    if any(s.get('itemId') in index and not index[s.get('itemId')] for s in slots):raise ValueError('Texto de equipamento vazio')
    return {s.get('name'):index[s.get('itemId')] for s in slots if s.get('itemId') in index}


def estimate(raw,rows,snapshot,game,league,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Confirme origem da coleta, textos completos e cenário de aquisição.')
    now=time.time() if now is None else now
    if (snapshot['game'],snapshot['league'])!=(game,league) or not freshness(game,snapshot['observed_at'],now):raise ValueError('Coleta incompatível ou expirada.')
    if not 1<=len(rows)<=bv.MAX_VARIANTS:raise ValueError('Lote inválido')
    original=gear(raw);base_hash=bi.snapshot(raw)['hash'];seen=set();quotes={};out=[]
    for r in rows:
        candidate=r['raw_pob'];h=bv.fingerprint(candidate)
        if r['base_hash']!=base_hash or r['fingerprint']!=h or bi.snapshot(candidate)['hash']!=r['hash'] or h in seen:raise ValueError('Lote alterado ou de outra referência')
        seen.add(h);new=gear(candidate);changes={k:v for k,v in new.items() if original.get(k)!=v};grouped={};unknown=[]
        for slot,text in changes.items():
            try:sig=mc.fingerprint(text)
            except ValueError as e:unknown.append((slot,item_label(text)[:100],str(e)));continue
            grouped.setdefault(sig,[]).append((slot,text))
        subtotal=Decimal(0);prices=[]
        for sig,group in grouped.items():
            slots=tuple(s for s,_ in group);label=item_label(group[0][1])[:100];n=len(group)
            if sig not in quotes:quotes[sig]=mc.evaluate(snapshot,group[0][1],True,now)
            q=quotes[sig]
            if q['median'] is None or q['count']<n:unknown.extend((s,label,'Amostra insuficiente') for s in slots);continue
            cost=Decimal(str(q['median']))*n;subtotal+=cost;prices.append(dict(slots=slots,label=label,quantity=n,median=q['median'],count=q['count'],subtotal=str(cost)))
        out.append(dict(name=r['name'],fingerprint=h,prices=prices,unknown=unknown,removed=sorted(original.keys()-new.keys()),subtotal=str(subtotal),complete=not unknown))
    return dict(rows=out,unit=snapshot['unit'],source=snapshot['source'],observed_at=snapshot['observed_at'])


def report(result):
    u=result['unit'];lines=['Custo incremental dos equipamentos alterados — NÃO é custo total da build',f"Fonte declarada: {result['source']} | "+time.strftime('%d/%m %H:%M:%S %z',time.localtime(result['observed_at'])),'Hipótese: mantém itens nos mesmos slots; compra todos os itens novos/alterados. Sem gemas, joias de árvore, requisitos, taxas ou crédito de revenda.']
    for i,r in enumerate(result['rows'],1):
        lines.append(f"\n{i}. {r['name']}")
        for p in r['prices']:lines.append(f"  {', '.join(p['slots'])}: {p['quantity']} × {p['median']:g} {u} ({p['count']} anúncios) = {p['subtotal']}")
        for s,n,why in r['unknown']:lines.append(f'  {s}: {n} — preço desconhecido ({why})')
        if r['removed']:lines.append('  Removidos sem revenda: '+', '.join(r['removed']))
        lines.append(f"  Subtotal de referências conhecidas: {r['subtotal']} {u}"+(' | todos os slots alterados cotados' if r['complete'] else ' | incompleto, total desconhecido'))
    lines.append('Medianas de anúncios exatos em uma coleta. Não confirma preço executável nem disponibilidade. Não preenche custos totais do ranking CLI.')
    return '\n'.join(lines)
