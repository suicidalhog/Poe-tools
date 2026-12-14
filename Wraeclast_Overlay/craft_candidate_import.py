"""Propose ordinary Rare starting states from a single authorized offer export.
Candidate IDs come from unambiguous advanced headers only, never inferred from rolls.
Review required; no actual buy, global search or proof of exact hidden state.
"""
from dataclasses import dataclass
from time import monotonic
from decimal import Decimal
from market_history import freshness
from craft_sequence import SearchLimit,money
from craft_pool import validate_state
import craft_intelligence as ci
import lootcraft as lc

@dataclass(frozen=True)
class Proposal:
    rows:tuple
    reviewed:int
    eligible:int
    excluded:int
    source:str
    observed_at:float
    unit:str

    def lines(self):
        return '\n'.join(f'{base};{level};{",".join(ids)};{format(Decimal(str(price)),"f")}' for base,level,ids,price,_ in self.rows)


def propose(snapshot,bases,mods,compatible,game,league,unit,budget,max_ilvl,confirmed=False,now=None,cancel=None,timeout=12):
    if confirmed is not True:raise ValueError('Confirme origem, catálogo e patch antes de propor candidatos.')
    if (snapshot['game'],snapshot['league'],snapshot['unit'])!=(game,league,unit) or not freshness(game,snapshot['observed_at'],now):raise ValueError('Coleta incompatível ou expirada.')
    if type(max_ilvl) is not int or not 1<=max_ilvl<=100 or not 0<timeout<=30:raise ValueError('Limites inválidos')
    budget=money(budget);lookup={key:level for key,name,level,ids in compatible};names={name.casefold() for key,name,level,ids in compatible}
    start=monotonic();pool={}
    def check():
        if (cancel is not None and cancel.is_set()) or monotonic()-start>=timeout:raise SearchLimit('Busca de candidatos cancelada ou excedeu prazo; sem ranking parcial.')
    # Deduplicate exact item text before expensive catalog lookups. Inspect at most
    # 40 cheapest compatible texts, output at most eight distinct modeled states.
    for sig,raw,price in snapshot.get('advanced_acquisitions',[]):
        check();it=lc.item(raw)
        try:cost=money(price)
        except ValueError:continue
        if it['base'].casefold() not in names or it['ilvl']>max_ilvl or cost>budget:continue
        if sig not in pool or price<pool[sig][1]:pool[sig]=(raw,price)
    rows={};excluded=0;reviewed=0
    for sig,(raw,price) in sorted(pool.items(),key=lambda r:(r[1][1],r[0]))[:40]:
        check();reviewed+=1
        try:
            key,it,headers,issues=ci.identify(raw,bases,mods)
            if key not in lookup or it['ilvl']<lookup[key] or issues or not 1<=len(headers)<=6:raise ValueError('Afixos incompletos ou base/ilvl incompatível')
            # A tier label alone cannot resolve duplicate catalog names. A missing
            # header body is incomplete. The export itself declares text complete.
            if any(not h.text or len(matches)!=1 for h,matches in headers):raise ValueError('Cabeçalho ambíguo ou sem conteúdo')
            ids=tuple(sorted(matches[0].id for h,matches in headers))
            if len(set(ids))!=len(ids):raise ValueError('Afixo repetido')
            if any(';' in v or ',' in v or '\n' in v for v in (key,*ids)):raise ValueError('ID não representável no painel')
            validate_state(bases,mods,key,it['ilvl'],ids)
            state=(key,it['ilvl'],ids)
            if state not in rows or price<rows[state][3]:rows[state]=(*state,price,sig)
        except ValueError:excluded+=1
    check()
    return Proposal(tuple(sorted(rows.values(),key=lambda r:(r[3],r[0],r[1],r[2]))[:8]),reviewed,len(pool),excluded,snapshot['source'],snapshot['observed_at'],unit)


def report(p):
    return '\n'.join(['PROPOSTA DE ESTADOS INICIAIS RARE — REVISÃO OBRIGATÓRIA',f'{p.reviewed}/{p.eligible} textos mais baratos inspecionados; {p.excluded} recusados; até 8 estados distintos.',f'Fonte declarada: {p.source} | timestamp {p.observed_at:g} | {p.unit}', 'Somente cabeçalhos avançados com nome/lado únicos no pool. Tier, roll, estado oculto, patch e disponibilidade não comprovados. Não é busca global.',p.lines() or '(Nenhum candidato inequívoco)', 'Confirme os IDs/estados e o preço anunciado antes de aplicar. O solver compara somente estes estados e ações suportadas.'])
