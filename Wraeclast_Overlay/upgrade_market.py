"""Conservative single-slot PoB snapshot audit and scoped asking-price ranking.
Does not run PoB, infer item equivalence, or estimate realized sale prices.
"""
import hashlib, math, time, xml.etree.ElementTree as ET
import intelligence as bi
import market_comparables as mc
import lootcraft as lc
from engine import pob_xml


def canonical(node):
    return (node.tag, tuple(sorted(node.attrib.items())), (node.text or '').strip(),
            tuple((canonical(c),(c.tail or '').strip()) for c in node))


def extract(raw):
    root=ET.fromstring(pob_xml(raw))
    if root.tag!='PathOfBuilding':raise ValueError('XML PoB inválido')
    for key in ('Build','Items','Skills','Tree','Config'):
        if len(root.findall(key))!=1:raise ValueError('Seção única obrigatória: '+key)
    items=root.find('Items'); allitems={}
    for i in items.findall('Item'):
        ident=i.get('id')
        if not ident or ident in allitems:raise ValueError('ID de item duplicado ou ausente')
        # Keep item attributes and children, excluding only its local reference ID.
        allitems[ident]=(tuple(sorted((k,v) for k,v in i.attrib.items() if k!='id')), (i.text or '').strip(), tuple(canonical(c) for c in i))
    sets=items.findall('ItemSet'); active=items.get('activeItemSet')
    if sets:
        if len(sets)!=1:raise ValueError('Múltiplos conjuntos de itens: exporte apenas um para auditoria')
        if active and sets[0].get('id')!=active:raise ValueError('Conjunto ativo não confirmado')
        parent=sets[0]
        if items.findall('Slot'):raise ValueError('Slots ambíguos')
    else:parent=items
    slots={};metadata={}
    for slot in parent.findall('Slot'):
        name=slot.get('name');ident=slot.get('itemId')
        if not name or name in slots:raise ValueError('Slot ambíguo')
        if ident not in ('0',None,'') and ident not in allitems:raise ValueError('Referência de item ausente')
        slots[name]=allitems.get(ident)
        metadata[name]=(tuple(sorted((k,v) for k,v in slot.attrib.items() if k!='itemId')), (slot.text or '').strip(),tuple(canonical(c) for c in slot))
    if not slots:raise ValueError('Sem slots no PoB')
    # Reject unsupported differences even if they appear unrelated. PlayerStat and
    # MinionStat are saved outputs, not inputs. Notes do not affect calculations.
    b=root.find('Build')
    for c in list(b):
        if c.tag in ('PlayerStat','MinionStat'):b.remove(c)
    root.remove(items)
    for c in list(root):
        if c.tag=='Notes':root.remove(c)
    extra=(tuple(sorted(items.attrib.items())),tuple(canonical(c) for c in items if c.tag not in ('Item','Slot','ItemSet')),
           tuple(sorted(parent.attrib.items())),tuple(canonical(c) for c in parent if c.tag not in ('Slot','Item','ItemSet')),metadata)
    return canonical(root),extra,slots


def audit(base_raw,candidate_raw,slot):
    b=bi.snapshot(base_raw);c=bi.snapshot(candidate_raw)
    if bi.compare_warnings(b,c):raise ValueError('Build/patch/configuração não confirmados ou divergentes')
    old,oldextra,a=extract(base_raw);new,newextra,z=extract(candidate_raw)
    if old!=new or oldextra!=newextra or a.keys()!=z.keys():raise ValueError('Mudança fora dos itens: árvore, gemas, configuração, metadados ou estrutura')
    changed=[k for k in a if a[k]!=z[k]]
    if changed!=[slot] or a[slot] is None or z[slot] is None:raise ValueError('Exige exatamente uma troca de item em slot ocupado: '+str(changed))
    if not z[slot][1]:raise ValueError('Texto do item candidato ausente')
    # Item in PoB often differs in serialization from copied game text. Return
    # actual candidate text for explicit review; do not equate automatically.
    return dict(base=b,candidate=c,slot=slot,item_text=z[slot][1],deltas=bi.deltas(b,c))


def price_candidate(a,snapshot,raw,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Confirme equivalência entre item no PoB e texto avançado, jogo/patch e origem autorizada')
    # If the PoB representation is already compatible with advanced clipboard
    # format, enforce its fingerprint. Otherwise require explicit review.
    try: expected=mc.fingerprint(a['item_text'])
    except (ValueError,TypeError):expected=None
    actual=mc.fingerprint(raw)
    if expected is not None and expected!=actual:raise ValueError('Texto copiado diverge do item candidato no XML')
    x=mc.evaluate(snapshot,raw,True,now)
    if x['median'] is None:raise ValueError('Menos de cinco ofertas de texto idêntico; preço não determinado')
    dp=a['deltas'].get('FullDPS',(None,None,None,None))[3];hp=a['deltas'].get('TotalEHP',(None,None,None,None))[3]
    if dp is None or hp is None or not all(math.isfinite(v) for v in (dp,hp)):raise ValueError('DPS/EHP comparáveis ausentes nos snapshots')
    return dict(name=a['slot']+' — '+lc.item(raw)['base'],slot=a['slot'],baseline=a['base']['hash'],candidate=a['candidate']['hash'],dps=dp,ehp=hp,price=x['median'],count=x['count'],minimum=x['minimum'],lower=x['lower'],upper=x['upper'],source=x['source'],unit=x['unit'],stamp=x['observed_at'],game=x['game'],league=x['league'],snapshot_token=snapshot_token(snapshot),item_fingerprint=mc.fingerprint(raw))


def snapshot_token(snapshot):
    # Canonical identity of exact asking-price sample, not a trust signature.
    import json
    return hashlib.sha256(json.dumps([snapshot[k] for k in ('game','league','source','unit','observed_at')]+[sorted(snapshot['rows'])],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def rank(rows,baseline,snapshot,budget,goal='Balanceado',max_dps_loss=0,max_ehp_loss=0,now=None):
    from market_history import freshness
    now=time.time() if now is None else now
    if not freshness(snapshot['game'],snapshot['observed_at'],now):raise ValueError('Ofertas antigas; importe nova coleta e reavalie candidatos')
    budget=lc.number(budget);dl=lc.number(max_dps_loss,0,100);hl=lc.number(max_ehp_loss,0,100)
    if goal not in ('DPS','EHP','Balanceado'):raise ValueError('Objetivo inválido')
    token=snapshot_token(snapshot);out=[]
    for r in rows:
        if r['baseline']!=baseline or r['snapshot_token']!=token:raise ValueError('Build ou coleta divergente; reavalie candidatos')
        if r['price']>budget or r['dps']<-dl or r['ehp']<-hl:continue
        score=r['dps'] if goal=='DPS' else r['ehp'] if goal=='EHP' else (r['dps']+r['ehp'])/2
        if score>0:out.append(dict(r,score=score/r['price']))
    return sorted(out,key=lambda r:(-r['score'],r['price'],r['name'],r['candidate']))


def rank_session(rows,baseline,game,league,budget,goal='Balanceado',max_dps_loss=0,max_ehp_loss=0,now=None):
    """Rank individually priced session candidates from compatible recent collections.
    Rows must originate from price_candidate, not external imports.
    """
    from market_history import freshness
    now=time.time() if now is None else now
    budget=lc.number(budget);dl=lc.number(max_dps_loss,0,100);hl=lc.number(max_ehp_loss,0,100)
    if goal not in ('DPS','EHP','Balanceado'):raise ValueError('Objetivo inválido')
    if not rows:return []
    if any(r['baseline']!=baseline or (r['game'],r['league'])!=(game,league) or not freshness(game,r['stamp'],now) for r in rows):raise ValueError('Build, liga ou validade divergente; reavalie candidatos')
    if len({(r['source'],r['unit']) for r in rows})!=1 or max(r['stamp'] for r in rows)-min(r['stamp'] for r in rows)>300:raise ValueError('Coletas incompatíveis ou separadas por mais de cinco minutos')
    out=[]
    for r in rows:
        if r['price']>budget or r['dps']<-dl or r['ehp']<-hl:continue
        score=r['dps'] if goal=='DPS' else r['ehp'] if goal=='EHP' else (r['dps']+r['ehp'])/2
        if score>0:out.append(dict(r,score=score/r['price']))
    return sorted(out,key=lambda r:(-r['score'],r['price'],r['name'],r['candidate']))
