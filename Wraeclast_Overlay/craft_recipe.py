"""Exact, bounded fixed-recipe scenarios on ordinary Rare 3P/3S items.
Uniform removal and weighted addition are explicit model assumptions, not patch validation.
No special modifiers, omens, metacrafts, roll values or automatic execution.
"""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from time import monotonic
from craft_pool import pool, validate_state, resolve_base, NoEligibleAffixes
from craft_sequence import money, SearchLimit

ACTIONS={'add':'Exalted Orb','remove':'Orb of Annulment','replace':'Chaos Orb'}
@dataclass(frozen=True)
class Recipe:
    outcomes: tuple # (reason, actions performed, cost, probability)
    states: int
    @property
    def probability(self):return sum((p for r,_,_,p in self.outcomes if r=='success'),F())
    @property
    def expected_spend(self):return sum((c*p for _,_,c,p in self.outcomes),F())
    @property
    def max_spend(self):return max(c for _,_,c,_ in self.outcomes)
    @property
    def protected_loss(self):return sum((p for r,_,_,p in self.outcomes if r=='protected_loss'),F())


def solve(bases,mods,base,ilvl,existing,required,forbidden,protected,actions,costs,budget,*,game,confirmed=False,cancel=None,max_states=1500,timeout=8):
    if confirmed is not True:raise ValueError('Confirme o modelo condicional e os IDs ordinários.')
    if game not in ('PoE 1','PoE 2'):raise ValueError('Jogo inválido')
    if not isinstance(actions,(tuple,list)) or not 1<=len(actions)<=4 or any(a not in ACTIONS for a in actions):raise ValueError('Use 1 a 4 ações suportadas')
    if game=='PoE 1' and 'replace' in actions:raise ValueError('Chaos de substituição não se aplica ao PoE 1')
    if type(max_states) is not int or not 1<=max_states<=5000 or not 0<timeout<=30:raise ValueError('Limites inválidos')
    def ids(values):
        if not isinstance(values,(tuple,list,set,frozenset)) or len(values)>20 or any(not isinstance(x,str) or not x for x in values):raise ValueError('IDs inválidos')
        if len(values)!=len(set(values)):raise ValueError('IDs repetidos')
        return frozenset(values)
    initial=ids(existing);wanted=ids(required);bad=ids(forbidden);keep=ids(protected)
    if not initial or not (wanted or bad) or wanted&bad or keep&bad or not keep<=initial:raise ValueError('Objetivo, proteção ou estado inicial incompatível')
    base,_=resolve_base(bases,base)
    validate_state(bases,mods,base,ilvl,tuple(initial))
    for k in wanted|bad:
        validate_state(bases,mods,base,ilvl,(k,))
    if not isinstance(costs,dict) or set(actions)-set(costs):raise ValueError('Informe custos de todas as ações')
    prices={a:money(costs[a]) for a in set(actions)};budget=money(budget)
    start=monotonic();visited=0;memo={};prefix=[F()]
    for a in actions:prefix.append(prefix[-1]+prices[a])
    def check():
        if cancel is not None and cancel.is_set():raise SearchLimit('Cancelado; sem distribuição parcial')
        if monotonic()-start>=timeout:raise SearchLimit('Tempo excedido; reduza o horizonte')
    def additions(state):
        try:rows=pool(bases,mods,base,ilvl,state)
        except NoEligibleAffixes as exc:raise ValueError('Pool de adição vazio; modelo/catálogo não confirmado') from exc
        total=sum((r.weight for r in rows),F())
        for r in rows:
            check();yield tuple(sorted((*state,r.id))),r.weight/total
    def walk(state,i):
        nonlocal visited
        check();key=(state,i)
        if key in memo:return memo[key]
        visited+=1
        if visited>max_states:raise SearchLimit('Limite de estados; reduza o horizonte. Sem resultado parcial.')
        current=set(state)
        def terminal(reason):return {(reason,i):F(1)}
        if not keep<=current:out=terminal('protected_loss')
        elif wanted<=current and not bad&current:out=terminal('success')
        elif i==len(actions):out=terminal('horizon')
        elif prefix[i+1]>budget:out=terminal('budget')
        else:
            a=actions[i]
            if (a=='add' and len(state)==6) or (a!='add' and not state):out=terminal('inapplicable')
            else:
                out=defaultdict(F)
                def branch(s,p):
                    for k,v in walk(s,i+1).items():out[k]+=p*v
                if a=='add':
                    for s,p in additions(state):branch(s,p)
                else:
                    weight=F(1,len(state))
                    for k in state:
                        check();remaining=tuple(x for x in state if x!=k)
                        if a=='remove':branch(remaining,weight)
                        elif k in keep:
                            # Entire Chaos action is paid; loss of original protected roll
                            # remains a failure even if the same ID is regenerated.
                            # Check whether replacement is modelled even on a losing path.
                            for _,p in additions(remaining):out['protected_loss',i+1]+=weight*p
                        else:
                            for s,p in additions(remaining):branch(s,weight*p)
                out=dict(out)
        memo[key]=out;return out
    dist=walk(tuple(sorted(initial)),0);check()
    if sum(dist.values())!=1:raise RuntimeError('Distribuição incompleta')
    return Recipe(tuple((r,i,prefix[i],p) for (r,i),p in sorted(dist.items())),visited)


def report(plan,unit):
    reasons={'success':'objetivo atingido','protected_loss':'perda de afixo protegido','horizon':'fim da receita','budget':'limite de orçamento','inapplicable':'ação inaplicável'}
    return '\n'.join([f'Chance condicional: {float(plan.probability):.4%}',f'Risco de perder protegido: {float(plan.protected_loss):.4%}',f'Gasto médio incremental: {float(plan.expected_spend):.6g} {unit}',f'Gasto máximo: {float(plan.max_spend):.6g} {unit}',f'Estados: {plan.states}',*[f'{i} ação(ões) | {reasons[r]} | {float(p):.4%} | {float(c):.6g} {unit}' for r,i,c,p in plan.outcomes],'Modelo: remoção uniforme dos IDs explícitos, adição ponderada, sem efeitos especiais; não validado no patch real. Proteção é condição de parada, não imunidade. Não considera rolls, revenda ou custo da base. Execute somente manualmente e reavalie cada estado.'])


def economics(plan,base_value,success_value,failure_value,protected_loss_value):
    """Net resale scenario; no valuation inferred from IDs or listing asks."""
    base,hit,miss,lost=map(money,(base_value,success_value,failure_value,protected_loss_value))
    if not isinstance(plan,Recipe) or not plan.outcomes or sum(r[3] for r in plan.outcomes)!=1:raise ValueError('Distribuição inválida')
    values={'success':hit,'protected_loss':lost,'horizon':miss,'inapplicable':miss,'budget':miss}
    outcomes=[]
    for reason,i,c,p in plan.outcomes:
        if reason not in values or c<0 or p<0:raise ValueError('Distribuição inválida')
        outcomes.append((p,(values[reason] if i else base)-base-c))
    profit=sum((p*v for p,v in outcomes),F());risk=sum((p for p,v in outcomes if v<0),F())
    return {'profit':profit,'risk':risk,'capital':base+plan.max_spend,'worst':min(v for _,v in outcomes),'best':max(v for _,v in outcomes)}
