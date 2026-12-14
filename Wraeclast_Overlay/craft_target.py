"""Goal-first planning over ordinary Rare affixes, with explicit priced starting states.
Stat thresholds use the guaranteed minimum of ONE explicit mod, never roll odds or sums.
Catalog static pool is conservative; conditional tag unlocking is not discovered here.
"""
from fractions import Fraction as F
from dataclasses import dataclass
from time import monotonic
from craft_pool import pool, resolve_base, validate_state, NoEligibleAffixes
from craft_adaptive import solve, report as policy_report
from craft_methods import allowed, prepare_magic, bench_mod
from craft_sequence import money, SearchLimit

@dataclass(frozen=True)
class Candidate:
    base: str
    ilvl: int
    existing: tuple
    price: F
    groups: tuple
    policy: object
    fractured: tuple = ()
    preparation: tuple = ()  # name, guaranteed ordinary ID, essence cost
    bench: tuple = ()  # terminal crafted ID and cost; only with confirmed descriptor
    @property
    def chance(self):return self.policy.recipe.probability
    @property
    def attempt(self):return self.price+self.policy.recipe.expected_spend
    @property
    def max_capital(self):return self.price+self.policy.recipe.max_spend
    @property
    def restart(self):return self.attempt/self.chance if self.chance else None

def parse_goals(rows):
    if not isinstance(rows,(tuple,list)) or not 1<=len(rows)<=8:raise ValueError('Informe 1 a 8 objetivos de stat.')
    result=[]
    for row in rows:
        if not isinstance(row,(tuple,list)) or len(row)!=2:raise ValueError('Objetivo: stat_id; mínimo inteiro positivo')
        key,value=row
        if not isinstance(key,str) or not key.strip() or len(key)>200 or type(value) is not int or not 1<=value<=10**7:raise ValueError('Stat ID ou mínimo inválido')
        result.append((key.strip(),value))
    if len({k for k,_ in result})!=len(result):raise ValueError('Stat IDs repetidos')
    return tuple(result)

def goal_groups(bases,mods,base,ilvl,existing,goals,bench=None):
    goals=parse_goals(goals);validate_state(bases,mods,base,ilvl,existing)
    try:rows=pool(bases,mods,base,ilvl,())
    except NoEligibleAffixes:rows=[]
    stats={r.id:r.stats for r in rows}
    for k in existing:
        v=mods[k].get('stats')
        if not isinstance(v,list) or any(not isinstance(x,dict) or not isinstance(x.get('id'),str) or type(x.get('min')) is not int or type(x.get('max')) is not int or x['min']>x['max'] for x in v):raise ValueError('Stats inválidos no estado inicial')
        stats[k]=tuple((x['id'],x['min'],x['max']) for x in v)
    if bench is not None:
        prepared=bench_mod(bases,mods,base,ilvl,bench);stats[prepared[0]]=prepared[3]
    groups=[]
    for key,threshold in goals:
        ids=tuple(sorted(k for k,ss in stats.items() if any(s==key and lo>=threshold for s,lo,_ in ss)))
        if not ids:raise ValueError(f'Sem afixo no pool estático ordinário ou bancada terminal confirmada com mínimo garantido: {key} >= {threshold}')
        if len(ids)>20:raise ValueError(f'Muitos candidatos para {key}; restrinja o objetivo.')
        groups.append(ids)
    return tuple(groups)

def compare(bases,mods,candidates,goals,costs,budget,*,game,confirmed=False,horizon=3,cancel=None,timeout=15,special=False):
    if confirmed is not True:raise ValueError('Confirme estados Rare ordinários e hipóteses de peso/remoção.')
    goals=parse_goals(goals);budget=money(budget)
    if not isinstance(candidates,list) or not 1<=len(candidates)<=8:raise ValueError('Informe de 1 a 8 estados iniciais.')
    if game not in ('PoE 1','PoE 2') or type(horizon) is not int or not 1<=horizon<=4 or not 0<timeout<=30:raise ValueError('Jogo ou limite inválido')
    if type(special) is not bool or not isinstance(costs,dict):raise ValueError('Custos ou confirmação inválidos')
    actions=tuple(costs)
    if (not actions and not all(isinstance(c,dict) and 'bench' in c for c in candidates)) or any(a not in allowed(game,special) for a in actions):raise ValueError('Ações inválidas')
    for value in costs.values():money(value)
    start=monotonic();valid=[];issues=[];seen=set()
    for i,c in enumerate(candidates,1):
        if cancel is not None and cancel.is_set():raise SearchLimit('Cancelado; sem ranking parcial.')
        remaining=timeout-(monotonic()-start)
        if remaining<=0:raise SearchLimit('Tempo total excedido; sem ranking parcial.')
        try:
            if not isinstance(c,dict) or set(c)-{'base','ilvl','existing','price','fractured','preparation','bench'} or not {'base','ilvl','existing','price'}<=set(c) or not isinstance(c['base'],str) or not isinstance(c['existing'],list) or not 1<=len(c['existing'])<=6 or any(not isinstance(x,str) or not x for x in c['existing']):raise ValueError('Estado inicial inválido')
            base,_=resolve_base(bases,c['base']);level=c['ilvl'];state=tuple(sorted(c['existing']));price=money(c['price'])
            fr=c.get('fractured',[])
            if not isinstance(fr,list) or len(fr)>1 or any(not isinstance(x,str) or x not in state for x in fr) or fr and (not special or game!='PoE 2'):raise ValueError('Fratura natural existente não confirmada')
            prep=()
            if 'preparation' in c:
                if fr or not special or game!='PoE 2':raise ValueError('Essence Magic: confirme PoE 2, sem fratura ou craft anterior.')
                state,prep=prepare_magic(bases,mods,base,level,state,c['preparation']);price+=prep[2]
            bench=c.get('bench');bench_info=()
            if bench is not None:
                if game!='PoE 1' or fr or prep:raise ValueError('Bancada terminal requer PoE 1 e estado Rare ordinário sem preparação/fratura')
                prepared=bench_mod(bases,mods,base,level,bench);bench_info=(prepared[0],prepared[4])
            signature=(base,level,state,price,tuple(fr),prep,bench_info)
            if signature in seen:raise ValueError('Candidato repetido')
            seen.add(signature)
            if price>budget:raise ValueError('Aquisição excede orçamento')
            groups=goal_groups(bases,mods,base,level,state,goals,bench)
            remaining=timeout-(monotonic()-start)
            if remaining<=0:raise SearchLimit('Tempo total excedido')
            # All amounts are finite decimal inputs; convert exact budget difference without float.
            from decimal import Decimal
            left=budget-price;left=str(Decimal(left.numerator)/Decimal(left.denominator))
            p=solve(bases,mods,base,level,state,[],[],[],actions,costs,left,game=game,confirmed=True,horizon=horizon,goal_groups=groups,cancel=cancel,timeout=min(remaining,8),special=special,fractured=fr,bench=bench)
            valid.append(Candidate(base,level,state,price,groups,p,tuple(fr),prep,bench_info))
        except SearchLimit:raise
        except ValueError as e:issues.append((i,str(e)))
    valid.sort(key=lambda c:(-c.chance,c.restart is None,c.restart if c.restart is not None else F(),c.attempt,c.base,c.ilvl,c.existing,c.fractured))
    # Non-dominated across chance and mean attempt cost, within evaluated policies only.
    front=tuple(c for c in valid if c.chance and not any(d.chance>=c.chance and d.attempt<=c.attempt and (d.chance>c.chance or d.attempt<c.attempt) for d in valid))
    return tuple(valid),front,tuple(issues)

def search_stats(mods,term,limit=80):
    if not isinstance(term,str) or not 2<=len(term.strip())<=160:raise ValueError('Informe parte do nome ou ID do stat (2–160 caracteres)')
    term=term.strip().casefold();found=[]
    for key,m in mods.items():
        if not isinstance(m,dict) or m.get('domain')!='item' or m.get('generation_type') not in ('prefix','suffix'):continue
        for s in m.get('stats',[]) or []:
            if not isinstance(s,dict) or not isinstance(s.get('id'),str):continue
            if term in s['id'].casefold() or term in str(m.get('name','')).casefold() or term in key.casefold():
                found.append((s['id'],s.get('min'),s.get('max'),key,str(m.get('name','')),m['generation_type'],m.get('is_essence_only')))
                if len(found)>=limit:return tuple(found)
    return tuple(found)

def report(rows,front,issues,unit):
    out=['Ranking por chance; depois custo esperado por sucesso em tentativas independentes, sem revenda.', 'Comparação restrita aos estados Rare informados ou preparados por uma Essence Magic confirmada no PoE 2; políticas de chance máxima e horizonte escolhido.', 'Metas: um afixo explícito com mínimo garantido por stat; não soma rolls, não inclui implicits nem estima chance de roll.', 'Pool estático de afixos ordinários; Omens direcionais e fratura natural existente somente com confirmação. Desbloqueios por tags futuras não contemplados.']
    for i,c in enumerate(rows,1):
        retry='N/D' if c.restart is None else f'{float(c.restart):.4g} {unit}'
        out.append(f'\n{i}. {c.base} | ilvl {c.ilvl} | '+('Pareto ' if c in front else '')+f'Chance {float(c.chance):.3%} | custo médio/tentativa {float(c.attempt):.4g} {unit} | capital máximo/tentativa {float(c.max_capital):.4g} {unit} | custo médio até sucesso (reinício): {retry}')
        if c.preparation:
            name,key,price=c.preparation;out.append(f'Preparação Magic → Rare: 1 × {name}, ID garantido confirmado {key}, custo {float(price):.6g} {unit} incluído na aquisição (horizonte conta apenas ações seguintes).')
        if c.bench:out.append(f'Bancada final candidata: {c.bench[0]} | custo {float(c.bench[1]):g} {unit}; somente se completar todas as metas e houver slot/grupo compatível.')
        out.append('Fratura declarada: '+(', '.join(c.fractured) or 'nenhuma'));out.append('Grupos alvo: '+' / '.join(', '.join(g) for g in c.groups));out.append(policy_report(c.policy,unit))
    for i,reason in issues:out.append(f'Candidato {i} excluído: {reason}')
    if not rows:out.append('Nenhum candidato calculável.')
    out.append('Não é garantia de craft real nem de menor custo global. Cada reinício exige comprar estado idêntico pelo mesmo preço. Custos sem revenda, taxas ou alteração de mercado.')
    return '\n'.join(out)


def discover_bases(bases,mods,item_class,max_ilvl,goals,*,cancel=None,timeout=12):
    """Static joint feasibility, lowest eligible ilvl per catalog base.
    Not a craft path: does not infer price, physical DPS or dynamic tag unlocking.
    """
    goals=parse_goals(goals)
    if not isinstance(item_class,str) or not item_class.strip() or len(item_class)>80 or type(max_ilvl) is not int or not 1<=max_ilvl<=100 or not 0<timeout<=30:raise ValueError('Classe de item ou limite inválido')
    matches=sorted(k for k,b in bases.items() if isinstance(b,dict) and str(b.get('item_class','')).casefold()==item_class.strip().casefold() and b.get('domain')=='item' and b.get('release_state','released')=='released')
    if not matches:raise ValueError('Classe exata não encontrada no catálogo.')
    if len(matches)>60:raise ValueError('Mais de 60 bases; use uma classe de item mais específica.')
    start=monotonic();nodes=0;out=[];issues=[]
    def check():
        if cancel is not None and cancel.is_set():raise SearchLimit('Busca de bases cancelada.')
        if monotonic()-start>=timeout:raise SearchLimit('Tempo total da busca de bases excedido; sem ranking parcial.')
    for base in matches:
        check()
        try:
            groups=goal_groups(bases,mods,base,max_ilvl,(),goals)
            levels=sorted({max(1,mods[k]['required_level']) for g in groups for k in g})
            for level in levels:
                check();eligible=tuple(tuple(k for k in g if mods[k]['required_level']<=level) for g in groups)
                if any(not g for g in eligible):continue
                seen=set()
                def find(chosen):
                    nonlocal nodes
                    check();nodes+=1
                    if nodes>30000:raise SearchLimit('Busca de bases excedeu 30 mil estados; reduza objetivos.')
                    if chosen in seen:return None
                    seen.add(chosen)
                    pending=[g for g in eligible if not chosen.intersection(g)]
                    if not pending:return tuple(sorted(chosen))
                    for k in min(pending,key=len):
                        cand=chosen|{k}
                        try:validate_state(bases,mods,base,level,tuple(cand))
                        except ValueError:continue
                        result=find(cand)
                        if result is not None:return result
                    return None
                found=find(frozenset())
                if found is not None:
                    out.append((base,str(bases[base].get('name',base)),level,found));break
            else:issues.append((base,'Sem combinação estática compatível de grupos/slots.'))
        except SearchLimit:raise
        except ValueError as e:issues.append((base,str(e)))
    check()
    return tuple(sorted(out,key=lambda x:(x[2],x[1],x[0]))),tuple(issues)


def compare_caps(bases,mods,candidates,goals,costs,budget,*,game,confirmed=False,special=False,horizon=3,cancel=None,timeout=25):
    """Evaluate policies under four spend caps, then retries with full budget.
    Finite sample of policies, not a global minimum-cost or optimal retry solver.
    All four cap searches must finish; no silently truncated ranking.
    """
    from craft_retry import evaluate
    from decimal import Decimal
    if not 0<timeout<=30:raise ValueError('Limite inválido')
    total=money(budget);start=monotonic();rows=[];issues=[];seen=set()
    caps=sorted({F((total*percent*10**8)//100,10**8) for percent in (25,50,75,100)})
    def left():
        if cancel is not None and cancel.is_set():raise SearchLimit('Comparação cancelada; sem ranking parcial.')
        remaining=timeout-(monotonic()-start)
        if remaining<=0:raise SearchLimit('Comparação excedeu limite; sem ranking parcial.')
        return remaining
    for cap in caps:
        v=str(Decimal(cap.numerator)/Decimal(cap.denominator))
        valid,_,rejected=compare(bases,mods,candidates,goals,costs,v,game=game,confirmed=confirmed,special=special,horizon=horizon,cancel=cancel,timeout=left())
        issues.extend((cap,i,reason) for i,reason in rejected)
        for c in valid:
            if not c.chance:continue
            sig=(c.base,c.ilvl,c.existing,c.fractured,c.preparation,c.price,c.policy.recipe.outcomes,c.policy.decisions)
            if sig in seen:continue
            seen.add(sig)
            retry=evaluate(c.policy.recipe,c.price,total,cancel=cancel,timeout=min(2,left()))
            rows.append((cap,c,retry))
    left()
    rows.sort(key=lambda r:(-r[2]['chance'],r[2]['expected_spend'],r[1].max_capital,r[0]))
    front=tuple(r for r in rows if not any(q[2]['chance']>=r[2]['chance'] and q[2]['expected_spend']<=r[2]['expected_spend'] and (q[2]['chance']>r[2]['chance'] or q[2]['expected_spend']<r[2]['expected_spend']) for q in rows))
    return tuple(rows),front,tuple(issues)


def cap_report(rows,front,issues,unit):
    out=['Comparação econômica de políticas sob limites de 25/50/75/100% do orçamento.', 'Chance acumulada usa TODO o orçamento, até 10 tentativas idênticas e reserva do gasto máximo antes de cada tentativa. Pareto entre chance acumulada e gasto médio total. Não é ótimo global nem garantia de lucro.']
    for cap,c,ev in rows:
        out.append(f'\n{c.base} ilvl {c.ilvl} | teto {float(cap):.4g} {unit} | '+('Pareto | ' if (cap,c,ev) in front else '')+f'chance acumulada {float(ev["chance"]):.3%} | gasto médio total {float(ev["expected_spend"]):.4g} {unit} | capital máximo/tentativa {float(c.max_capital):.4g} {unit}')
        out.append(report((c,),(),(),unit))
    if not rows:out.append('Nenhuma política com chance positiva no modelo e limites avaliados.')
    for cap,i,why in issues:out.append(f'Teto {float(cap):.4g} {unit}, candidato {i} excluído: {why}')
    return '\n'.join(out)
