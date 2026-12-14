"""Exact finite-budget evaluation of a fixed policy repeated on identical new bases.
Reserve maximum cost before starting each attempt; no salvage or partial attempts.
"""
from fractions import Fraction as F
from collections import defaultdict
from time import monotonic
from craft_sequence import money,SearchLimit


def evaluate(recipe,price,budget,*,attempts=10,cancel=None,timeout=2):
    price=money(price) if not isinstance(price,F) else price
    budget=money(budget) if not isinstance(budget,F) else budget
    if price<0 or budget<0 or type(attempts) is not int or not 1<=attempts<=20 or not 0<timeout<=10:raise ValueError('Limites de reinício inválidos')
    if not recipe.outcomes or sum(p for _,_,_,p in recipe.outcomes)!=1 or any(c<0 or p<0 for _,_,c,p in recipe.outcomes):raise ValueError('Distribuição inválida')
    maxcost=price+recipe.max_spend;branches=defaultdict(F)
    for reason,_,cost,p in recipe.outcomes:branches[reason=='success',price+cost]+=p
    live={F():F(1)};success=spend=started=F();begin=monotonic();visits=0
    for i in range(attempts):
        next_live=defaultdict(F)
        for paid,mass in live.items():
            if (cancel is not None and cancel.is_set()) or monotonic()-begin>timeout:raise SearchLimit('Limite de reinícios; sem estimativa parcial.')
            if paid+maxcost>budget:continue
            started+=mass
            for (hit,cost),p in branches.items():
                visits+=1
                if visits>30000:raise SearchLimit('Limite de estados de reinício; sem estimativa parcial.')
                if not p:continue
                w=mass*p;spend+=w*cost
                if hit:success+=w
                else:next_live[paid+cost]+=w
        live=next_live
        if not live:break
    if not 0<=success<=1 or spend>budget:raise RuntimeError('Invariantes de orçamento violadas')
    return {'chance':success,'expected_spend':spend,'expected_attempts':started,'reserve':maxcost,'attempt_cap':attempts}
