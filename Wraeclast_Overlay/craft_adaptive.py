"""Bounded adaptive policies for ordinary Rare crafting, not a game-rule oracle.
All weights and removal assumptions are those of the existing conditional model.
Opt-in PoE2 side-control and existing single natural fracture; no roll simulation or automatic execution.
"""
from collections import defaultdict
from bounded_cache import BranchCache
from dataclasses import dataclass
from fractions import Fraction as F
from time import monotonic
from craft_pool import pool, validate_state, resolve_base, NoEligibleAffixes
from craft_recipe import Recipe, economics
from craft_methods import LABELS as ACTIONS, allowed, operation, shopping, materials, bench_mod, bench_available
from craft_sequence import money, SearchLimit

@dataclass(frozen=True)
class Adaptive:
    recipe: Recipe
    first: str
    decisions: tuple  # (state IDs, actions left, spent, next action)
    objective: str
    transitions: int
    usage: tuple = ()  # action, exact expected count
    maximum_materials: tuple = ()  # individual maxima across reachable paths
    action_paths: tuple = ()  # (sorted action multiset, exact probability); empty if optional limit reached
    outcome_paths: tuple = ()  # (terminal reason, sorted action multiset, exact probability)


def solve(bases,mods,base,ilvl,existing,required,forbidden,protected,actions,costs,budget,*,game,
          confirmed=False,horizon=3,objective='chance',resale=None,cancel=None,max_states=1500,max_edges=30000,timeout=8,goal_groups=(),special=False,fractured=(),bench=None):
    if confirmed is not True:raise ValueError('Confirme o modelo ordinário condicional.')
    if game not in ('PoE 1','PoE 2') or objective not in ('chance','profit'):raise ValueError('Jogo ou objetivo inválido')
    if type(horizon) is not int or not 1<=horizon<=4 or type(max_states) is not int or not 1<=max_states<=5000 or type(max_edges) is not int or not 1<=max_edges<=100000 or not 0<timeout<=30:raise ValueError('Limites inválidos')
    if type(special) is not bool or not isinstance(actions,(list,tuple,set)) or (not actions and bench is None) or any(a not in allowed(game,special) for a in actions):raise ValueError('Ações incompatíveis ou método especial não confirmado')
    actions=tuple(a for a in ACTIONS if a in actions)
    def ids(v):
        if not isinstance(v,(tuple,list,set,frozenset)) or len(v)>20 or any(not isinstance(k,str) or not k for k in v) or len(v)!=len(set(v)):raise ValueError('IDs inválidos')
        return frozenset(v)
    initial,wanted,bad,keep,locked=map(ids,(existing,required,forbidden,protected,fractured))
    if locked and (game!='PoE 2' or not special or len(locked)!=1 or not locked<=initial):raise ValueError('Fratura: confirme uma única fratura natural existente em Rare PoE 2.')
    if not isinstance(goal_groups,(tuple,list)) or len(goal_groups)>12:raise ValueError('Grupos alvo inválidos')
    groups=tuple(ids(g) for g in goal_groups)
    if any(not g or g<=bad for g in groups):raise ValueError('Grupo alvo vazio ou proibido')
    if not initial or not (wanted or bad or groups) or wanted&bad or keep&bad or not keep<=initial:raise ValueError('Objetivo ou estado incompatível')
    base,_=resolve_base(bases,base);validate_state(bases,mods,base,ilvl,tuple(initial))
    prepared=None
    if bench is not None:
        if game!='PoE 1':raise ValueError('Bancada terminal somente PoE 1')
        prepared=bench_mod(bases,mods,base,ilvl,bench)
        if prepared[0] in bad or prepared[0] in initial:raise ValueError('Bancada conflita com estado ou objetivos')
    for k in wanted|bad|frozenset().union(*groups):
        if prepared is None or k!=prepared[0]:validate_state(bases,mods,base,ilvl,(k,))
    if not isinstance(costs,dict) or set(actions)-set(costs):raise ValueError('Custos ausentes')
    prices={a:money(costs[a]) for a in actions};budget=money(budget)
    if prepared is not None:actions=(*actions,'bench');prices['bench']=prepared[4]
    if objective=='profit':
        if not isinstance(resale,(tuple,list)) or len(resale)!=4:raise ValueError('Informe os quatro valores líquidos de revenda')
        baseval,hit,miss,lost=map(money,resale)
    else:baseval=hit=miss=lost=F()
    start=monotonic();memo={};choices={};chosen_edges={};edge_count=0;visited=0;pool_cache=BranchCache()
    def check():
        if cancel is not None and cancel.is_set():raise SearchLimit('Cancelado; sem política parcial.')
        if monotonic()-start>=timeout:raise SearchLimit('Tempo excedido; reduza horizonte. Sem política parcial.')
    def additions(state,side='both'):
        cachekey=(state,side)
        check()
        cached=pool_cache.get(cachekey)
        if cached is not None:return cached
        try:rows=pool(bases,mods,base,ilvl,state,side=side)
        except NoEligibleAffixes:rows=[]
        check()
        if len(rows)>max_edges:raise SearchLimit('Pool excede limite de transições')
        total=sum((r.weight for r in rows),F())
        result=tuple((tuple(sorted((*state,r.id))),r.weight/total) for r in rows) if total else ()
        pool_cache.put(cachekey,result)
        return result
    def transitions(state,a):
        if a=='bench':
            if prepared is None or not bench_available(bases,mods,base,ilvl,state,prepared):return ()
            final=tuple(sorted((*state,prepared[0])));now=set(final)
            if not (wanted<=now and not bad&now and keep<=now and all(g&now for g in groups)):return ()
            return ((final,False,F(1)),)
        kind,side=operation(a)
        if kind=='add':
            options=additions(state,side) if len(state)<6 else ()
            if len(options)>max_edges-edge_count:raise SearchLimit('Limite de transições; sem política parcial.')
            return tuple((s,False,p) for s,p in options)
        removable=tuple(k for k in state if k not in locked and (side=='both' or mods[k]['generation_type']==side))
        if not removable:return ()
        out=[];w=F(1,len(removable))
        for k in removable:
            check();remaining=tuple(x for x in state if x!=k)
            if kind=='remove':out.append((remaining,k in keep,w))
            else:
                options=additions(remaining)
                # Never renormalize away a removal whose replacement is unknown.
                if not options:return ()
                if len(out)+len(options)>max_edges-edge_count:raise SearchLimit('Limite de transições; sem política parcial.')
                out.extend((s,k in keep,w*p) for s,p in options)
        return tuple(out)
    # Each distribution: (reason, steps performed, total spend) -> exact mass.
    def score(dist):
        p=sum((v for (r,_,_),v in dist.items() if r=='success'),F())
        loss=sum((v for (r,_,_),v in dist.items() if r=='protected_loss'),F())
        spend=sum((c*v for (_,_,c),v in dist.items()),F())
        if objective=='chance':return p,-loss,-spend
        profits=[(((hit if r=='success' else lost if r=='protected_loss' else miss) if i else baseval)-baseval-c,v) for (r,i,c),v in dist.items()]
        expected=sum((v*w for v,w in profits),F());risk=sum((w for v,w in profits if v<0),F())
        return expected,-risk,p,-loss,-spend
    def walk(key):
        nonlocal visited,edge_count
        check()
        if key in memo:return memo[key]
        visited+=1
        if visited>max_states:raise SearchLimit('Limite de estados; sem política parcial.')
        state,left,spent,broken=key;step=horizon-left;now=set(state)
        reason='protected_loss' if broken or not keep<=now else 'success' if wanted<=now and not bad&now and all(g&now for g in groups) else 'horizon'
        best={(reason,step,spent):F(1)};bestscore=score(best);decision='stop';edges=()
        if reason=='horizon' and left:
            for a in actions:
                check();newcost=spent+prices[a]
                if newcost>budget:continue
                branches=transitions(state,a)
                if not branches:continue
                edge_count+=len(branches)
                if edge_count>max_edges:raise SearchLimit('Limite de transições; sem política parcial.')
                if sum(p for _,_,p in branches)!=1:raise RuntimeError('Transições incompletas')
                nextkeys=tuple(((s,left-1,newcost,b),p) for s,b,p in branches)
                dist=defaultdict(F)
                for child,p in nextkeys:
                    check()
                    for outcome,v in walk(child).items():dist[outcome]+=p*v
                rank=score(dist)
                if rank>bestscore:best,bestscore,decision,edges=dict(dist),rank,a,nextkeys
        memo[key]=best;choices[key]=decision;chosen_edges[key]=edges
        return best
    root=(tuple(sorted(initial)),horizon,F(),False);dist=walk(root);pool_cache.clear();check()
    if sum(dist.values())!=1:raise RuntimeError('Distribuição incompleta')
    reachable=set();pending=[root]
    while pending:
        check();key=pending.pop()
        if key in reachable:continue
        reachable.add(key);pending.extend(k for k,_ in chosen_edges[key])
    for key in tuple(memo):
        if key not in reachable:
            del memo[key],choices[key],chosen_edges[key]
    policy=tuple((s,l,c,choices[(s,l,c,b)]) for s,l,c,b in sorted(reachable,key=lambda k:(-k[1],k[2],k[0],k[3])) if choices[(s,l,c,b)]!='stop')
    recipe=Recipe(tuple((r,i,c,p) for (r,i,c),p in sorted(dist.items())),visited)
    # Propagate probability over the chosen DAG (each edge decrements remaining steps).
    mass={root:F(1)};usage=defaultdict(F)
    for key in sorted(reachable,key=lambda k:-k[1]):
        check();p=mass.get(key,F())
        if choices[key]!='stop':usage[choices[key]]+=p
        for child,w in chosen_edges[key]:mass[child]=mass.get(child,F())+p*w
    if sum(usage.values(),F())!=sum(i*p for _,i,_,p in recipe.outcomes):raise RuntimeError('Contagem de materiais inconsistente')
    if sum((prices[k]*v for k,v in usage.items()),F())!=recipe.expected_spend:raise RuntimeError('Custo de materiais inconsistente')
    # Maximum number of each physical material along any reachable branch.
    # Maxima for different materials need not occur in the same branch.
    maxima={}
    for key in sorted(reachable,key=lambda k:k[1]):
        check();current={}
        for child,p in chosen_edges[key]:
            if p>0:
                for name,n in maxima[child].items():current[name]=max(current.get(name,0),n)
        if choices[key]!='stop':
            for name in materials(choices[key]):current[name]=current.get(name,0)+1
        maxima[key]=current
    upper=tuple(sorted(maxima[root].items()))
    # Optional bounded distribution of action multisets. Do not invalidate a solved
    # policy if the additional accounting exceeds its independent work allowance.
    bags={};work=0;complete=True
    for key in sorted(reachable,key=lambda k:k[1]):
        if cancel is not None and cancel.is_set():raise SearchLimit('Cancelado; sem política parcial.')
        if monotonic()-start>=timeout or work>100000:
            complete=False;break
        action=choices[key];acc=defaultdict(F)
        if action=='stop':
            reason=next(iter(memo[key]))[0]
            acc[(reason,())]=F(1)
        else:
            for child,p in chosen_edges[key]:
                for (reason,bag),weight in bags[child].items():
                    work+=1
                    if work>100000 or monotonic()-start>=timeout:
                        complete=False;break
                    acc[(reason,tuple(sorted((*bag,action))))]+=p*weight
                if not complete:break
        if not complete:break
        bags[key]=dict(acc)
    joint=tuple((reason,bag,p) for (reason,bag),p in sorted(bags[root].items())) if complete else ()
    marginal=defaultdict(F); joint_recipe=defaultdict(F)
    for reason,bag,p in joint:
        marginal[bag]+=p
        joint_recipe[reason,len(bag),sum((prices[a] for a in bag),F())]+=p
    if joint and dict(joint_recipe)!=dist:raise RuntimeError('Distribuição conjunta inconsistente')
    paths=tuple(sorted(marginal.items()))
    if paths and (sum(p for _,p in paths)!=1 or sum((sum((prices[a] for a in bag),F())*p for bag,p in paths),F())!=recipe.expected_spend or max(sum((prices[a] for a in bag),F()) for bag,p in paths)!=recipe.max_spend):
        raise RuntimeError('Distribuição de consumo inconsistente')
    result=Adaptive(recipe,choices[root],policy,objective,edge_count,tuple(sorted(usage.items())),upper,paths,joint)
    if any(n>maxima[root].get(name,0) for name,n in shopping(result)):raise RuntimeError('Reserva de materiais inconsistente')
    return result


def sensitivity(plan,resale,percent=20):
    """Reprice only the terminal net resale values; do not reoptimize the policy."""
    if type(percent) is not int or not 0<=percent<=100:raise ValueError('Variação inválida')
    base,hit,miss,lost=map(money,resale)
    results=[]
    for delta in (-percent,0,percent):
        factor=F(100+delta,100);profit=risk=F()
        for reason,i,c,p in plan.recipe.outcomes:
            sale=(hit if reason=='success' else lost if reason=='protected_loss' else miss)*factor if i else base
            value=sale-base-c;profit+=p*value
            if value<0:risk+=p
        results.append((delta,profit,risk))
    return tuple(results)


def report(plan,unit,resale=None):
    from craft_recipe import report as fixed_report
    out=[f'Próxima ação: {ACTIONS.get(plan.first,"Parar / não craftar")}',f'Objetivo: {plan.objective} | {plan.transitions} transições | {len(plan.decisions)} decisões alcançáveis',fixed_report(plan.recipe,unit)]
    if resale is not None:
        e=economics(plan.recipe,*resale)
        out.append(f'Lucro incremental esperado (revenda manual): {float(e["profit"]):+.6g} {unit} | risco de prejuízo {float(e["risk"]):.4%} | capital máximo {float(e["capital"]):.6g} {unit}')
        out.append('Sensibilidade da MESMA política: variação apenas na revenda líquida; custos fixos, sem reotimização.')
        out.extend(f'{d:+d}% revenda | lucro {float(p):+.6g} {unit} | risco {float(r):.4%}' for d,p,r in sensitivity(plan,resale))
    out.append('Política condicional: IDs presentes | ações restantes | gasto acumulado | próxima ação. Reavalie manualmente após cada operação.')
    out.extend(f'{";".join(s) or "(vazio)"} | {l} | {float(c):.6g} {unit} | {ACTIONS[a]}' for s,l,c,a in plan.decisions[:40])
    if len(plan.decisions)>40:out.append('Prévia limitada a 40 decisões; recalcule após cada ação.')
    out.append('Materiais esperados por tentativa (média, não quantidade máxima):')
    out.extend(f'{name}: {float(n):.6g}' for name,n in shopping(plan))
    out.append('Reserva conservadora de materiais por tentativa (máximos individuais; podem ocorrer em ramos diferentes):')
    out.extend(f'{name}: até {n}' for name,n in plan.maximum_materials)
    if not plan.maximum_materials:out.append('Nenhuma operação planejada.')
    out.append('Busca ótima apenas no horizonte, ações e modelo informados. Pool vazio torna a ação indisponível; catálogos incompletos podem excluir caminhos. Omens direcionais e fratura natural existente apenas quando confirmados no PoE 2. Bancada terminal PoE 1 somente quando explicitamente confirmada; sem multimod, metamod ou ações posteriores. Não inclui criação de fratura, Essences dentro da política, combinações de Omens ou outros especiais. Não é validação real.')
    return '\n'.join(out)
