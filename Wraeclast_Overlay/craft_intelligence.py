"""Conservative clipboard identification and cache-backed crafting helpers."""
import re, time, math, hashlib, json, unicodedata
from dataclasses import dataclass
from craft_pool import pool, resolve_base, odds
import datahub as dh
import lootcraft as lc
from json_stream import digest


def norm(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c)).split())


def catalogs(cache,game,patch=None):
    from equipment_source import selected
    pair=selected(cache,game,patch)
    if pair is not None:return pair
    result={}; meta={}
    for kind in ('bases','mods'):
        url=dh.catalog(game)[kind]; v=cache.read(url)
        if not v: raise ValueError(f'Sem cache {game}/{kind}. Sincronize no Data Hub.')
        if v.get('schema_version',1)!=1 or v.get('kind',kind)!=kind or v.get('url')!=url: raise ValueError('Cache incompatível: '+kind)
        data=v.get('data'); stamp=v.get('fetched')
        if not isinstance(data,dict) or not data or any(not isinstance(k,str) or not isinstance(x,dict) for k,x in data.items()): raise ValueError('Catálogo inválido: '+kind)
        if not isinstance(stamp,(int,float)) or isinstance(stamp,bool) or not math.isfinite(stamp) or not 0<stamp<=time.time()+60: raise ValueError('Data de origem inválida: '+kind)
        result[kind]=data
        meta[kind]={'url':url,'count':len(data),'fetched':stamp,'stale':time.time()-stamp>=86400,'patch':'não confirmado','sha256':digest(data,allow_nan=True)[0]}
    return result,meta


def catalog_label(meta):
    if meta['bases'].get('pair_sha256'):
        m=meta['bases'];return f"Patch declarado {m['patch']} | commit {m['revision'][:12]} | par {m['pair_sha256'][:12]} | {m['origin']} (não certificado)"
    return 'patch não confirmado (cache móvel)'


@dataclass(frozen=True)
class Header:
    side:str
    name:str
    tier:int|None
    text:str

# Advanced clipboard only; translated names are not guessed. Standard clipboard remains manual.
HEADER=re.compile(r'^\{\s*(.*?)\s*\}$')
QUOTED=re.compile(r'["“]([^"”]+)["”]')
TIER=re.compile(r'\b(?:tier|grau|nivel)\s*:?\s*(\d+)\b')
SPECIAL=re.compile(r'\b(?:fractured|fraturad[oa]|synthesi[sz]ed|sintetizad[oa]|influenced|influenciad[oa]|desecrated|profanad[oa]|crafted|fabricad[oa]|veiled|velad[oa]|corrupted|corrompid[oa]|mirrored|espelhad[oa]|rune|runa|enchant|encantamento|essence|essencia)\b')

def parse_headers(raw):
    headers=[]; issues=[]; current=None; lines=[]
    def flush():
        if current is not None: headers.append(Header(*current,'\n'.join(lines)))
    for line in raw.splitlines():
        s=line.strip(); match=HEADER.match(s)
        if match:
            flush(); current=None; lines=[]; h=match[1]; n=norm(h)
            if SPECIAL.search(n): issues.append('Cabeçalho especial: '+h);continue
            # base implicit is not an explicit slot; no inference about non-base implicits.
            if re.search(r'\b(?:implicit|implicito)\b',n): continue
            side='prefix' if re.search(r'\b(?:prefix|prefixo)\b',n) else 'suffix' if re.search(r'\b(?:suffix|sufixo)\b',n) else None
            name=QUOTED.search(h); tier=TIER.search(n)
            if side and name: current=(side,name[1],int(tier[1]) if tier else None)
            else: issues.append('Cabeçalho não reconhecido: '+h)
        elif current is not None:
            if s.startswith('--------'): flush();current=None;lines=[]
            elif s:lines.append(s)
    flush()
    return headers,issues


def identify(raw,bases,mods,base_override=None):
    item=lc.item(raw); headers,issues=parse_headers(raw)
    if item['rarity']!='Rare' or item['flags'] or SPECIAL.search(norm(raw)): raise ValueError('Somente Rare comum identificado.')
    if not item['ilvl'] or not 1<=item['ilvl']<=100: raise ValueError('Item level ausente ou inválido.')
    # Override never proves translation; UI must obtain explicit confirmation.
    key,_=resolve_base(bases,base_override or item['base'])
    candidates=pool(bases,mods,key,item['ilvl'],[])
    byname={}
    for a in candidates:byname.setdefault((a.side,norm(a.name)),[]).append(a)
    rows=[]
    for h in headers:
        matches=byname.get((h.side,norm(h.name)),[])
        rows.append((h, matches))
    if not headers:issues.append('Sem cabeçalhos avançados; informe IDs manualmente.')
    return key,item,rows,issues


def weighted_selection(bases,mods,base,ilvl,existing,side,floor):
    # floor is display only; excluded outcomes still count in the denominator.
    if type(floor) is not int or not 0<=floor<=ilvl:raise ValueError('Nível mínimo inválido')
    full=pool(bases,mods,base,ilvl,existing,side)
    return full,[a for a in full if a.level>=floor]


def quote_currency(rows,name):
    matches=[r for r in rows if r.get('category')=='Currency' and norm(str(r.get('name','')))==norm(name)]
    if len(matches)!=1:raise ValueError('Cotação ausente ou ambígua: '+name)
    r=matches[0]; p=r.get('price'); u=r.get('unit')
    if not isinstance(p,(int,float)) or isinstance(p,bool) or not math.isfinite(p) or p<=0 or not isinstance(u,str) or not u:raise ValueError('Cotação inválida')
    return r


def convert(rows,amount,source,target):
    amount=lc.number(amount)
    a,b=quote_currency(rows,source),quote_currency(rows,target)
    if a['unit']!=b['unit']:raise ValueError('Unidades de referência incompatíveis')
    return amount*a['price']/b['price']


def one_step_decision(chance,cost,budget,trade=None):
    if not isinstance(chance,(int,float)) or not math.isfinite(chance) or not 0<chance<=1:raise ValueError('Chance inválida')
    cost=lc.number(cost);budget=lc.number(budget);trade=None if trade in (None,'') else lc.number(trade)
    return {'chance':chance,'cost':cost,'budget':budget,'trade':trade,'can_attempt':cost<=budget,'remaining':budget-cost if cost<=budget else None,'buy_within_budget':None if trade is None else trade<=budget,'note':'Uma única ação; não é custo esperado da receita. Compare item equivalente e todos os riscos antes de decidir.'}
