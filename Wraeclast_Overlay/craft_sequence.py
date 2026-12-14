"""Bounded exact search for repeated ordinary weighted additions (not full game rules)."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from time import monotonic
from craft_pool import pool, NoEligibleAffixes, resolve_base


class SearchLimit(ValueError):
    pass


def money(value):
    try:
        if isinstance(value, bool): raise ValueError()
        d = Decimal(str(value).strip().replace(',', '.'))
        if not d.is_finite() or not 0 <= d <= 10**12 or d.as_tuple().exponent < -8:
            raise ValueError()
        return Fraction(d)
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise ValueError('Valor monetário inválido (0 a 10¹²; até 8 casas decimais)') from None


@dataclass(frozen=True)
class Plan:
    # Each index is the number of actions actually executed; early stop included.
    success: tuple
    failure: tuple
    action_cost: Fraction
    budget: Fraction
    trade: Fraction | None
    states: int
    max_actions: int
    mode: str

    @property
    def probability(self): return sum(self.success, Fraction())
    @property
    def expected_actions(self):
        return sum((i*(a+b) for i,(a,b) in enumerate(zip(self.success,self.failure))), Fraction())
    @property
    def expected_spend(self): return self.expected_actions*self.action_cost
    @property
    def maximum_spend(self):
        return max((i for i,(a,b) in enumerate(zip(self.success,self.failure)) if a or b), default=0)*self.action_cost


def solve(bases, mods, base, ilvl, existing, targets, *, game, mode='all', steps=2,
          action_cost, budget, trade=None, cancel=None, max_states=1200, timeout=8):
    """Exact distribution under the confirmed ordinary weighted-addition model.

    Only normal Rare 3P/3S, all existing modifiers preserved, no special effects.
    Stops on success, structural impossibility, or action/budget limit. No retries
    on a fresh base, no removals, no assumptions about numeric rolls or resale.
    Raises SearchLimit rather than silently truncating probability mass.
    """
    if game not in ('PoE 1','PoE 2') or mode not in ('all','any'):
        raise ValueError('Jogo ou objetivo inválido')
    if type(steps) is not int or not 1 <= steps <= 3:
        raise ValueError('Escolha entre 1 e 3 adições')
    if type(max_states) is not int or not 1 <= max_states <= 5000 or not 0 < timeout <= 30:
        raise ValueError('Limites de cálculo inválidos')
    if not isinstance(existing,(tuple,list)) or not isinstance(targets,(tuple,list,set)):
        raise ValueError('IDs inválidos')
    if any(not isinstance(x,str) or not x for x in [*existing,*targets]):
        raise ValueError('IDs inválidos')
    wanted=frozenset(targets)
    if not wanted or len(wanted)>20: raise ValueError('Selecione de 1 a 20 IDs alvo')
    cost=money(action_cost); budget=money(budget); trade=None if trade in (None,'') else money(trade)
    cap=min(steps,6-len(existing),int(budget//cost) if cost else steps)
    start=monotonic(); visited=0; memo={}
    base,_=resolve_base(bases,base)
    def check():
        if cancel is not None and cancel.is_set(): raise SearchLimit('Cálculo cancelado; sem resultado parcial.')
        if monotonic()-start>=timeout: raise SearchLimit('Limite de tempo; reduza para 1 ou 2 adições. Sem resultado parcial.')
    check()
    # Validate root before any early success/budget decision. Never turn a malformed
    # catalog into zero odds. A root with no pool is not a calculable scenario.
    root=pool(bases,mods,base,ilvl,existing,'both')
    initial=tuple(sorted(existing)); initial_set=set(initial)
    if not wanted <= ({a.id for a in root}|initial_set):
        raise ValueError('Alvo não está presente nem elegível no pool inicial')
    if cap<0: raise ValueError('Estado inicial inválido')
    groups={a.id:set(a.groups) for a in root}; sides={a.id:a.side for a in root}
    for k in initial:
        groups[k]=set(mods[k]['groups']);sides[k]=mods[k]['generation_type']
    def terminal(success):
        return ((Fraction(int(success)),),(Fraction(int(not success)),))
    def walk(state, left):
        nonlocal visited
        check(); key=(state,left)
        if key in memo:return memo[key]
        visited+=1
        if visited>max_states:raise SearchLimit('Limite de estados; reduza para 1 ou 2 adições. Sem resultado parcial.')
        occupied=set(state); missing=wanted-occupied
        hit=not missing if mode=='all' else bool(wanted&occupied)
        if hit:return terminal(True)
        if not left:return terminal(False)
        blocked=set().union(*(set(mods[k]['groups']) for k in state))
        counts={s:sum(mods[k]['generation_type']==s for k in state) for s in ('prefix','suffix')}
        possible={k for k in missing if not groups[k]&blocked and counts[sides[k]]<3}
        if not possible or (mode=='all' and (possible!=missing or len(missing)>left or any(sum(sides[k]==s for k in missing)>3-counts[s] for s in counts))):
            return terminal(False)
        if mode=='all':
            seen=set()
            for k in missing:
                if groups[k]&seen:return terminal(False)
                seen.update(groups[k])
        if state==initial:rows=root
        else:
            try:rows=pool(bases,mods,base,ilvl,state,'both')
            except NoEligibleAffixes as exc:
                # A non-full state with an empty pool may mean an incompatible catalog.
                raise ValueError('Pool intermediário vazio; modelo/catálogo não confirmado.') from exc
        total=sum((r.weight for r in rows),Fraction())
        yes=[Fraction() for _ in range(left+1)];no=yes.copy()
        for r in rows:
            check(); weight=r.weight/total
            a,b=walk(tuple(sorted((*state,r.id))),left-1)
            for i,v in enumerate(a):yes[i+1]+=v*weight
            for i,v in enumerate(b):no[i+1]+=v*weight
        result=(tuple(yes),tuple(no));memo[key]=result;return result
    a,b=walk(initial,cap);check()
    if sum(a)+sum(b)!=1:raise RuntimeError('Distribuição incompleta')
    return Plan(a,b,cost,budget,trade,visited,cap,mode)
