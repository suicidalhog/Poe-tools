"""Conservative ready-item candidates from a single imported authorized collection.
Uses unique advanced headers and catalog minima, not measured rolls or a valuation.
A human must verify all actual stats, base, patch and additional requirements.
"""
from dataclasses import dataclass
from time import monotonic
from craft_sequence import SearchLimit, money
from craft_pool import validate_state, resolve_base
from craft_target import parse_goals
from market_history import freshness
from market_comparables import fingerprint
from craft_intelligence import identify
import lootcraft as lc

@dataclass(frozen=True)
class ReadyOffer:
    base: str
    ilvl: int
    ids: tuple
    price: float
    signature: str
    raw: str

@dataclass(frozen=True)
class Result:
    rows: tuple
    matched: int
    reviewed: int
    excluded: int
    source: str
    observed_at: float
    unit: str


def search(snapshot,bases,mods,baseclass,max_ilvl,goals,game,league,unit,confirmed=False,now=None,cancel=None,timeout=12):
    if confirmed is not True:raise ValueError('Confirme catálogo, patch e origem autorizada.')
    if (snapshot['game'],snapshot['league'],snapshot['unit'])!=(game,league,unit) or not freshness(game,snapshot['observed_at'],now):raise ValueError('Coleta incompatível ou expirada.')
    if not isinstance(baseclass,str) or not baseclass.strip() or type(max_ilvl) is not int or not 1<=max_ilvl<=100 or not 0<timeout<=30:raise ValueError('Classe ou limites inválidos.')
    goals=parse_goals(goals);start=monotonic();unique={};result=[];excluded=0
    def check():
        if (cancel is not None and cancel.is_set()) or monotonic()-start>=timeout:raise SearchLimit('Busca de compra pronta cancelada ou tempo excedido; sem ranking parcial.')
    base_cache={}
    for sig,raw,price in snapshot.get('advanced_acquisitions',[]):
        check()
        try:
            it=lc.item(raw);money(price)
            if it['ilvl'] is None or it['ilvl']>max_ilvl or fingerprint(raw)!=sig:continue
            name=it['base']
            if name not in base_cache:
                try:base_cache[name]=resolve_base(bases,name)[1].get('item_class')
                except ValueError:base_cache[name]=None
            if base_cache[name]!=baseclass:continue
        except ValueError:continue
        if sig not in unique or price<unique[sig][1]:unique[sig]=(raw,price)
    # Bound expensive catalog scans, explicitly disclose the scope of inspection.
    for sig,(raw,price) in sorted(unique.items(),key=lambda r:(r[1][1],r[0]))[:80]:
        check()
        try:
            key,it,headers,issues=identify(raw,bases,mods)
            if bases[key]['item_class']!=baseclass or issues or not 1<=len(headers)<=6:raise ValueError('Classe ou cabeçalhos incompatíveis')
            if any(not h.text or len(matches)!=1 for h,matches in headers):raise ValueError('Afixo ambíguo')
            affixes=[matches[0] for _,matches in headers];ids=tuple(sorted(a.id for a in affixes))
            validate_state(bases,mods,key,it['ilvl'],ids)
            # Same semantics as goal solver: ONE mod with guaranteed catalog minimum per stat.
            if not all(any(s==stat and lo>=minimum for a in affixes for s,lo,_ in a.stats) for stat,minimum in goals):raise ValueError('Metas não comprovadas pelo mínimo do catálogo')
            result.append(ReadyOffer(key,it['ilvl'],ids,price,sig,raw))
        except ValueError:excluded+=1
    check()
    return Result(tuple(result[:10]),len(result),min(len(unique),80),excluded,snapshot['source'],snapshot['observed_at'],unit)


def report(r):
    return '\n'.join(['COMPRA PRONTA — candidatos para revisão, não avaliação de preço',f'{r.reviewed} textos mais baratos inspecionados (máx. 80); {r.matched} candidatos; {r.excluded} recusados; até 10 exibidos.',f'Fonte declarada: {r.source} | timestamp {r.observed_at:g} | {r.unit}', 'Apenas Rare comum, cabeçalhos de IDs únicos e mínimos do catálogo. Confira texto, rolls, base, patch, disponibilidade e requisitos adicionais. Não é busca global nem mediana.',*[f'{i}. {x.base} | ilvl {x.ilvl} | {x.price:g} {r.unit} | IDs {", ".join(x.ids)} | {x.signature[:12]}\n{x.raw}' for i,x in enumerate(r.rows,1)],'Nenhuma compra automática. O menor anúncio é apenas um cenário de aquisição.'])
