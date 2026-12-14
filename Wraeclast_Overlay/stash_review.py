"""Offline inventory review from an explicitly scoped, user-authorized export.
No account access, private API, inferred rare price, or automated game action.
"""
import json, math, time
from pathlib import Path
import economy
import lootcraft as lc
import smart_loot as sl
import market_comparables as mc
from market_history import freshness
import market_quotes as mq
from market_history import scope, text

MAX_BYTES=4*1024*1024
MAX_ITEMS=500


def read(path):
    with Path(path).open('rb') as f: raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError('Inventário excede 4 MiB')
    try: return json.loads(raw)
    except (ValueError,UnicodeError,RecursionError): raise ValueError('JSON de inventário inválido') from None


def parse(doc,game,league):
    scope(game,league)
    if not isinstance(doc,dict) or type(doc.get('schema_version')) is not int or doc['schema_version']!=1 or (doc.get('game'),doc.get('league'))!=(game,league):
        raise ValueError('Versão, jogo ou liga do inventário incompatível')
    entries=doc.get('items');source=text(doc.get('source'),200)
    if not isinstance(entries,list) or not 1<=len(entries)<=MAX_ITEMS:raise ValueError('Informe 1 a 500 registros')
    seen=set();out=[];size=0
    for r in entries:
        if not isinstance(r,dict):raise ValueError('Registro inválido')
        ident=text(r.get('id'),120);tab=text(r.get('tab',''),120,empty=True);qty=r.get('quantity')
        if ident in seen:raise ValueError('ID duplicado: '+ident)
        seen.add(ident)
        if type(qty) is not int or not 1<=qty<=10**9:raise ValueError('Quantidade inteira inválida: '+ident)
        kind=r.get('kind')
        if kind=='exchange':
            category=r.get('category');name=text(r.get('name'),200)
            if category not in economy.CATEGORIES[game] or 'item_text' in r:raise ValueError('Categoria de exchange inválida ou registro ambíguo: '+ident)
            raw=''
        elif kind=='item':
            if qty!=1 or 'category' in r or 'name' in r:raise ValueError('Equipamento deve ser um registro individual: '+ident)
            raw=r.get('item_text')
            if not isinstance(raw,str) or not raw.strip() or len(raw)>30000:raise ValueError('Texto do item inválido: '+ident)
            size+=len(raw.encode('utf-8'))
            if size>MAX_BYTES:raise ValueError('Textos excedem 4 MiB')
            category='';name=''
        else:raise ValueError('Tipo não suportado: '+ident)
        out.append(dict(id=ident,tab=tab,quantity=qty,kind=kind,category=category,name=name,item_text=raw))
    return source,out


def analyze(db,doc,game,league,confirmed=False,source=None,rules=None,min_ilvl=0,now=None,offer_snapshot=None):
    if confirmed is not True:raise ValueError('Confirme autorização, categorias e quantidades do inventário')
    origin,entries=parse(doc,game,league);now=time.time() if now is None else now
    rules={} if rules is None else rules;min_ilvl=lc.number(min_ilvl,0,100)
    if offer_snapshot is not None:
        if (offer_snapshot['game'],offer_snapshot['league'])!=(game,league) or not freshness(game,offer_snapshot['observed_at'],now):raise ValueError('Coleta de ofertas incompatível ou expirada')
    cache={};rows=[];groups={};asking_total=0;asking_count=0
    def exact(name):
        if name not in cache:cache[name]=db.exact(game,league,name,limit=200)
        return cache[name]
    for entry in entries:
        row=dict(entry,status='UNPRICED',reference=None,value=None,decision='REVISAR — preço desconhecido')
        if entry['kind']=='exchange':
            name,category=entry['name'],entry['category']
            try:
                found=exact(name)
                if len(found)>=200:raise ValueError('Consulta truncada; referência ambígua')
                candidates=[dict(q,category='Currency') for q in found if q['category']==category and not q.get('variant') and q.get('corrupted') in (None,'None') and not q.get('base')]
                q=mq.currency(candidates,game,league,name,now,source)
                value=entry['quantity']*q['price']
                if not math.isfinite(value):raise ValueError('Valor fora do intervalo')
                sig=tuple(q[k] for k in ('source','ident','unit','stamp'))
                group=groups.setdefault(sig,dict(source=sig[0],ident=sig[1],unit=sig[2],stamp=sig[3],total=0,records=0))
                if not math.isfinite(group['total']+value):raise ValueError('Subtotal fora do intervalo')
                group['total']+=value;group['records']+=1
                row.update(status='REFERENCE',reference=q['price'],value=value,unit=q['unit'],stamp=q['stamp'],source=q['source'],decision='REVISAR — referência unitária de exchange')
            except ValueError as e:row['reason']=str(e)
        else:
            try:
                it=sl.identity(entry['item_text']);row['name']=it['name'];row['rarity']=it['rarity']
                if it['rarity']=='Currency':row['decision']='REVISAR — informe currency e quantidade como exchange'
                else:
                    _,decision,hits,miss,unknown,_=lc.inspect(entry['item_text'],rules,min_ilvl)
                    row.update(decision=decision,hits=hits,miss=miss,unknown=unknown)
                row['reason']='Sem preço de equipamento confirmado; encaminhe ao Loot Inspector.'
                if offer_snapshot is not None and it['rarity']!='Currency':
                    try:
                        a=mc.evaluate(offer_snapshot,entry['item_text'],True,now)
                        row['offer_count']=a['count']
                        if a['median'] is None:raise ValueError('Amostra exata insuficiente (<5)')
                        value=a['median']
                        row.update(status='ASKING',reference=value,value=value,unit=a['unit'],stamp=a['observed_at'],source=a['source'],reason='Mediana de anúncios exatos; não é venda confirmada.')
                        asking_total+=value;asking_count+=1
                    except ValueError as e:row['reason']=str(e)
            except ValueError as e:row.update(status='UNRECOGNIZED',reason=str(e),name='Item não reconhecido')
        rows.append(row)
    return dict(game=game,league=league,inventory_source=origin,records=len(rows),priced=sum(r['status'] in ('REFERENCE','ASKING') for r in rows),unpriced=sum(r['status'] not in ('REFERENCE','ASKING') for r in rows),subtotals=list(groups.values()),asking_subtotal=dict(total=asking_total,records=asking_count,unit=offer_snapshot['unit'],source=offer_snapshot['source'],stamp=offer_snapshot['observed_at']) if asking_count else None,rows=rows)
