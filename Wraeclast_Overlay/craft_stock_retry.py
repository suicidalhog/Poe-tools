"""Bounded repeated fixed-policy accounting with finite consumable inventory.
Reserve the worst cash branch before each attempt. Success and consumption are
jointly distributed; never infer independence. No salvage, stock writes or game inputs.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from time import monotonic
from craft_sequence import money, SearchLimit
from craft_recipe import ACTIONS
from craft_methods import OMENS, materials
from craft_inventory import BENCH, cash_plan


def prepare(candidate,cov,ordinary,omens,check):
    """Validated joint terminal branches, prices and stock for a fixed policy."""
    joint=candidate.policy.outcome_paths
    if not joint:raise SearchLimit('Distribuição conjunta indisponível; sem estimativa de reinícios com estoque.')
    rates={ACTIONS[a]:money(v) for a,v in ordinary.items()}
    rates.update({OMENS[a][2]:money(v) for a,v in omens.items()})
    base=candidate.price;essence=candidate.preparation[0] if candidate.preparation else None
    if essence:
        rates[essence]=candidate.preparation[2];base-=rates[essence]
    if candidate.bench:rates[BENCH]=candidate.bench[1]
    names=tuple(sorted(m['name'] for m in cov['materials']))
    if len(set(names))!=len(names) or base<0 or any(n not in rates for n in names):raise ValueError('Cobertura ou preço inválido')
    stock_by_name={m['name']:m['available'] for m in cov['materials']}
    if any(n is not None and (type(n) is not int or n<0) for n in stock_by_name.values()):raise ValueError('Estoque inválido')
    stock=tuple(0 if n==BENCH else stock_by_name[n] or 0 for n in names)
    # Stock beyond the maximum possible consumption is immaterial to this horizon.
    # Do not clip it: output reflects the actual confirmed stock consumed.
    marginal=defaultdict(F);recipe=defaultdict(F);branches=defaultdict(F)
    for reason,bag,p in joint:
        check()
        if p<=0 or reason not in ('success','protected_loss','horizon'):raise ValueError('Resultado conjunto inválido')
        needed=Counter(n for a in bag for n in materials(a))
        if essence:needed[essence]+=1
        if set(needed)-set(names):raise ValueError('Material não identificado')
        counts=tuple(needed[n] for n in names)
        gross=base+sum((q*rates[n] for q,n in zip(counts,names)),F())
        marginal[bag]+=p;recipe[reason,len(bag),gross-candidate.price]+=p
        branches[reason=='success',counts,gross]+=p
    expected_recipe=defaultdict(F)
    for reason,i,c,p in candidate.policy.recipe.outcomes:expected_recipe[reason,i,c]+=p
    if sum(branches.values(),F())!=1 or dict(marginal)!=dict(candidate.policy.action_paths) or dict(recipe)!=dict(expected_recipe):
        raise ValueError('Distribuição conjunta não corresponde à política')
    prices=tuple(rates[n] for n in names)
    return names,stock,prices,branches


def evaluate(candidate, cov, ordinary, omens, budget, *, attempts=10, cancel=None, timeout=2):
    budget=money(budget) if not isinstance(budget,F) else budget
    if budget<0 or type(attempts) is not int or not 1<=attempts<=20 or not 0<timeout<=10:
        raise ValueError('Limites de reinício com estoque inválidos')
    start=monotonic();work=0
    def check():
        nonlocal work
        work+=1
        if work>30000 or monotonic()-start>=timeout or (cancel is not None and cancel.is_set()):
            raise SearchLimit('Limite/cancelamento de reinícios com estoque; sem estimativa parcial.')
    names,stock,prices,branches=prepare(candidate,cov,ordinary,omens,check)
    live={(F(),stock):F(1)};success=spend=economic=started=terminal=maximum=F()
    initial_reserve=None;cache={}
    for _ in range(attempts):
        next_live=defaultdict(F)
        for (paid,remaining),mass in live.items():
            check()
            if remaining not in cache:
                options=[]
                for (hit,counts,gross),p in branches.items():
                    check();used=tuple(min(a,b) for a,b in zip(remaining,counts))
                    cash=gross-sum((q*v for q,v in zip(used,prices)),F())
                    after=tuple(a-b for a,b in zip(remaining,used))
                    if cash<0:raise RuntimeError('Desembolso negativo')
                    options.append((hit,after,gross,cash,p))
                cache[remaining]=(max(o[3] for o in options),options)
            reserve,options=cache[remaining]
            if initial_reserve is None:initial_reserve=reserve
            if paid+reserve>budget:
                terminal+=mass;maximum=max(maximum,paid);continue
            started+=mass
            for hit,after,gross,cash,p in options:
                check();w=mass*p;new_paid=paid+cash
                spend+=w*cash;economic+=w*gross
                if hit:
                    success+=w;terminal+=w;maximum=max(maximum,new_paid)
                else:next_live[new_paid,after]+=w
        live=next_live
        if not live:break
    terminal+=sum(live.values(),F())
    maximum=max(maximum,max((paid for paid,_ in live),default=F()))
    if terminal!=1 or not 0<=success<=1 or not 0<=spend<=maximum<=budget or economic<spend:
        raise RuntimeError('Invariantes de orçamento com estoque violadas')
    return dict(chance=success,expected_spend=spend,maximum_spend=maximum,expected_economic=economic,
                expected_stock_value=economic-spend,expected_attempts=started,reserve=initial_reserve,attempt_cap=attempts)


def plan(rows, coverage, ordinary, omens, unit, budget, *, cancel=None, timeout=2):
    # Validate the same prices/coverage against the original policy before starting.
    cash=cash_plan(rows,coverage,ordinary,omens,unit)
    start=monotonic();out=[]
    for i,(candidate,cov,one) in enumerate(zip(rows,coverage['candidates'],cash['candidates']),1):
        try:
            remaining=timeout-(monotonic()-start)
            if remaining<=0 or not one['available']:raise SearchLimit('Limite de cálculo ou distribuição indisponível.')
            r=evaluate(candidate,cov,ordinary,omens,budget,cancel=cancel,timeout=remaining)
            if r['reserve']!=one['maximum']:raise ValueError('Reserva diverge da tentativa individual')
            out.append(dict(index=i,available=True,**r))
        except SearchLimit as exc:
            out.append(dict(index=i,available=False,reason=str(exc)))
    return dict(unit=unit,candidates=out)


def report(result):
    u=result['unit'];lines=['REINÍCIOS COM ESTOQUE FINITO — mesma política, até 10 tentativas, orçamento de desembolso']
    for r in result['candidates']:
        if not r['available']:
            lines.append(f"{r['index']}. {r['reason']}");continue
        lines.append(f"{r['index']}. Chance acumulada {float(r['chance']):.3%} | desembolso médio total {float(r['expected_spend']):.6g} {u} | máximo total {float(r['maximum_spend']):.6g} {u} | custo econômico médio total {float(r['expected_economic']):.6g} {u} | estoque utilizado (valor médio) {float(r['expected_stock_value']):.6g} {u} | tentativas médias {float(r['expected_attempts']):.4g} | reserva inicial {float(r['reserve']):.6g} {u}")
    lines.append('Reserva o pior ramo de desembolso com estoque restante antes de iniciar cada tentativa. Compra nova base em cada tentativa, sem revenda ou reposição de estoque. Cada alternativa usa o mesmo inventário inicial separadamente. Não altera a política, não consome stash real, não garante disponibilidade. Orçamento de desembolso não limita o custo econômico total.')
    return '\n'.join(lines)
