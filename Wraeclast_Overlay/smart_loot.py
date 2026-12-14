"""Conservative loot/market review. Quotes are observations, not guaranteed sale prices."""
import math, re, statistics, time
import lootcraft as lc
from market_history import freshness, scope


def identity(raw):
    if not isinstance(raw,str) or len(raw)>30000:raise ValueError('Item inválido ou muito longo')
    lines=[s.strip() for s in raw.splitlines() if s.strip()]
    for i,line in enumerate(lines):
        if re.fullmatch(r'(?:Rarity|Raridade):\s*(?:Currency|Moeda)',line,re.I):
            if i+1>=len(lines) or ':' in lines[i+1] or lines[i+1].startswith('---'):raise ValueError('Nome da currency ausente')
            return {'name':lc.short(lines[i+1]),'base':'','rarity':'Currency','flags':[],'stats':{},'special':False,'ilvl':None}
    return lc.item(raw)


def references(game,league,item,rows,now=None):
    """Return matching references; never infer variant, rolls, or rare item value."""
    scope(game,league);now=time.time() if now is None else now
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():return []
    if item['rarity'] not in ('Unique','Currency'):return []
    out=[]
    for r in rows:
        if r.get('game')!=game or r.get('league')!=league:continue
        if str(r.get('name','')).casefold()!=item['name'].casefold():continue
        if item['rarity']=='Currency':
            if r.get('category')!='Currency':continue
        else:
            if not str(r.get('category','')).startswith('Unique'):continue
            if str(r.get('base','')).casefold()!=item['base'].casefold():continue
            if 'unidentified' in ' '.join(item['flags']).casefold() or 'não identificad' in ' '.join(item['flags']).casefold():continue
            if any(x.casefold() in ('mirrored','espelhado','espelhada') for x in item['flags']):continue
            cor=any(x.casefold() in ('corrupted','corrompido','corrompida') for x in item['flags'])
            state=r.get('corrupted')
            if state in (True,'True') and not cor or state in (False,'False') and cor:continue
        price=r.get('price');stamp=r.get('stamp');unit=r.get('unit')
        if type(price) not in (float,int) or not math.isfinite(price) or price<=0 or not isinstance(unit,str) or not unit or 'não identificada' in unit:continue
        if type(stamp) not in (float,int) or not math.isfinite(stamp) or not 0<stamp<=now:continue
        out.append(dict(r,recent=freshness(game,stamp,now)))
    return sorted(out,key=lambda r:(not r['recent'],-r['stamp'],str(r.get('variant','')),str(r.get('source',''))))


def offers(text,budget,unit,game,league,confirmed=False):
    """Manual comparable asking prices in one currency; no automated valuation."""
    scope(game,league)
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():raise ValueError('Perfil SSF: trade indisponível')
    if not confirmed:raise ValueError('Confirme que os anúncios são equivalentes e na mesma moeda')
    unit=lc.short(unit,40);budget=lc.number(budget)
    if len(text)>12000:raise ValueError('Lista muito longa')
    vals=[lc.number(s,0.000001) for s in text.splitlines() if s.strip()]
    if not 1<=len(vals)<=200:raise ValueError('Informe 1 a 200 preços')
    vals.sort();median=statistics.median(vals)
    return dict(count=len(vals),minimum=vals[0],median=median,maximum=vals[-1],within=sum(v<=budget for v in vals),unit=unit,budget=budget,low=[v for v in vals if len(vals)>=3 and v<median*.5],small=len(vals)<5)


def review(raw,rules,min_ilvl,current,game,league,rows,now=None):
    it=identity(raw);refs=references(game,league,it,rows,now)
    if it['rarity']=='Currency':decision='GUARDAR / AVALIAR — currency; confira preço unitário e quantidade.';hits=miss=unknown=[];delta={}
    else:
        it,decision,hits,miss,unknown,delta=lc.inspect(raw,rules,min_ilvl,current)
        if current.strip():
            old=lc.item(current)
            # Base equality is conservative: no inference of equipment slot across bases.
            if old['base'].casefold()!=it['base'].casefold():delta={}
    return dict(item=it,decision=decision,hits=hits,miss=miss,unknown=unknown,delta=delta,references=refs)
