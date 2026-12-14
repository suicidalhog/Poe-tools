"""Conservative comparison of public asking-price exports. No network or trade API.
A provider must explicitly supply complete item texts and a single scoped snapshot.
Text identity is not proof of hidden game state or executable sale.
"""
import hashlib, json, math, re, statistics, time, unicodedata
from pathlib import Path
import lootcraft as lc
from market_history import freshness, scope

MAX_BYTES=16*1024*1024
MAX_OFFERS=2000


def fingerprint(raw):
    it=lc.item(raw)
    lines=[unicodedata.normalize('NFC',x.strip()) for x in raw.splitlines() if x.strip()]
    i=next(j for j,x in enumerate(lines) if re.match(r'^(Rarity|Raridade):',x,re.I))
    if it['ilvl'] is None or not 1<=it['ilvl']<=100 or not any(x.startswith('--------') for x in lines[i+1:]):raise ValueError('Item incompleto: copie texto avançado com item level')
    if any('unidentified' in x.casefold() or 'não identificad' in x.casefold() for x in it['flags']):raise ValueError('Item não identificado: sem comparação automática')
    # Generated rare names have no bearing on literal item equivalence. Keep all
    # other content, including rolls, labels, implicit mods, sockets and states.
    if it['rarity']=='Rare':
        if len(lines)<=i+3 or lines[i+2].startswith('---') or not lines[i+3].startswith('---'):raise ValueError('Nome/base raro ambíguo')
        del lines[i+1]
    return hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()


def strict_number(v,minimum=0,maximum=1e12):
    if type(v) not in (int,float) or not math.isfinite(v) or not minimum<=v<=maximum:raise ValueError('Número inválido no arquivo')
    return v


def parse_snapshot(doc,game,league,now=None):
    scope(game,league)
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():raise ValueError('Perfil SSF: mercado indisponível')
    now=time.time() if now is None else now
    if not isinstance(doc,dict) or type(doc.get('schema_version')) is not int or doc['schema_version']!=1:raise ValueError('Formato de ofertas incompatível')
    if (doc.get('game'),doc.get('league'))!=(game,league):raise ValueError('Arquivo de outro jogo/liga')
    source=lc.short(doc.get('source'),100);unit=lc.short(doc.get('unit'),40)
    stamp=strict_number(doc.get('observed_at'),1,now)
    if not freshness(game,stamp,now):raise ValueError('Ofertas antigas; atualize a fonte')
    if doc.get('price_type')!='asking' or doc.get('complete_item_text') is not True:raise ValueError('A fonte deve declarar preços anunciados e texto completo do item')
    rows=doc.get('offers')
    if not isinstance(rows,list) or len(rows)>MAX_OFFERS:raise ValueError('Lista de ofertas inválida ou muito grande')
    seen=set();clean=[];profiles=[];acquisitions=[];advanced=[];skipped=0
    for r in rows:
        if not isinstance(r,dict):raise ValueError('Oferta inválida')
        ident=lc.short(r.get('id'),120)
        if ident in seen:raise ValueError('ID de oferta duplicado; corrija a exportação')
        seen.add(ident)
        # Unit prices only; no stack totals, cross-currency conversions or offers without fixed price.
        if r.get('unit')!=unit or type(r.get('quantity')) is not int or r['quantity']!=1 or r.get('available') is not True:
            skipped+=1;continue
        price=strict_number(r.get('price'),0.000001)
        try:sig=fingerprint(r.get('item_text'))
        except (ValueError,TypeError):skipped+=1;continue
        clean.append((sig,price))
        it=lc.item(r['item_text'])
        if it['rarity']=='Rare' and not it['flags'] and not it['special']:
            acquisitions.append((sig,it['base'],it['ilvl'],price))
            # Keep only advanced item texts in memory, not seller/account metadata.
            if any(line.lstrip().startswith('{') for line in r['item_text'].splitlines()):advanced.append((sig,r['item_text'],price))
        profile=roll_profile(r['item_text'])
        if profile is not None:profiles.append((sig,profile,price))
    return dict(source=source,unit=unit,observed_at=stamp,rows=clean,profiles=profiles,acquisitions=acquisitions,advanced_acquisitions=advanced,skipped=skipped,game=game,league=league)


def load(path,game,league,now=None):
    with Path(path).open('rb') as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Arquivo excede 16 MiB')
    return parse_snapshot(json.loads(raw.decode('utf-8-sig')),game,league,now)


def evaluate(snapshot,raw,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Confirme texto avançado completo e origem autorizada')
    if not freshness(snapshot['game'],snapshot['observed_at'],now):raise ValueError('Ofertas antigas; atualize a fonte')
    sig=fingerprint(raw);prices=sorted(price for s,price in snapshot['rows'] if s==sig)
    # Do not emit a valuation for small samples. List count and range of observations only.
    n=len(prices)
    result={k:snapshot[k] for k in ('source','unit','observed_at','skipped','game','league')}
    result.update(count=n,minimum=min(prices) if n else None,maximum=max(prices) if n else None,median=statistics.median(prices) if n>=5 else None,lower=None,upper=None)
    if n>=5:
        result['lower']=prices[math.ceil(n*.25)-1];result['upper']=prices[math.ceil(n*.75)-1]
    return result


# Restrict variable positions to whole, simple English stat lines. Keep every
# other line literal, including advanced headers, tier/range labels and states.
# This is text similarity, not a verified mod ID or equivalent item valuation.
_ROLL=re.compile(r'^\+([1-9][0-9]{0,4})( to (?:maximum (?:Life|Mana|Energy Shield)|(?:Strength|Dexterity|Intelligence))|% to (?:Fire|Cold|Lightning|Chaos) Resistance)$')


def roll_profile(raw):
    it=lc.item(raw)
    if it['rarity']!='Rare' or it['flags'] or it['special']:return None
    # fingerprint validates the two-line rare name/base structure.
    fingerprint(raw)
    lines=[unicodedata.normalize('NFC',x.strip()) for x in raw.splitlines() if x.strip()]
    i=next(j for j,x in enumerate(lines) if re.match(r'^(Rarity|Raridade):',x,re.I))
    del lines[i+1]
    keys=[];values=[];seen=set()
    for line in lines:
        m=_ROLL.fullmatch(line)
        if m:
            label=m.group(2)
            if label in seen:return None  # ambiguous repeated stat
            seen.add(label);keys.append('ROLL:'+label);values.append(int(m.group(1)))
        else:keys.append('TEXT:'+line)
    if not values:return None
    shape=hashlib.sha256('\n'.join(keys).encode('utf-8')).hexdigest()
    return shape,tuple(values)


def nearby(snapshot,raw,confirmed=False,tolerance=10,now=None):
    exact=evaluate(snapshot,raw,confirmed,now)
    if type(tolerance) is not int or tolerance not in (5,10,20):raise ValueError('Tolerância permitida: 5, 10 ou 20%')
    target=roll_profile(raw);prices=[];deviations=[];sig=fingerprint(raw)
    if target is not None:
        for other_sig,(shape,values),price in snapshot.get('profiles',[]):
            if other_sig==sig or shape!=target[0] or len(values)!=len(target[1]):continue
            # Integer comparison avoids floating boundary artifacts.
            diffs=[abs(v-t)*100/t for v,t in zip(values,target[1])]
            if all(abs(v-t)*100<=t*tolerance for v,t in zip(values,target[1])):
                prices.append(price);deviations.append(max(diffs))
    prices.sort();n=len(prices)
    return dict(exact=exact,supported=target is not None,tolerance=tolerance,count=n,
                minimum=prices[0] if n else None,maximum=prices[-1] if n else None,
                median=statistics.median(prices) if n>=5 else None,
                maximum_deviation=max(deviations) if n else None)


def exact_budget(result,budget,craft_cost=None):
    """Compare only observed exact-text median; never use near-match prices.
    User-supplied craft cost is a scenario, not an expected complete recipe cost.
    """
    median=result.get('median')
    if median is None:raise ValueError('Amostra exata insuficiente (<5); comparação indisponível')
    budget=lc.number(budget);cost=None if craft_cost in (None,'') else lc.number(craft_cost)
    return dict(median=median,budget=budget,within=median<=budget,
                observed_min_within=result['minimum']<=budget,craft_cost=cost,
                difference=None if cost is None else median-cost,unit=result['unit'])
