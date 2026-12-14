"""Choose among already solved policies after failed attempts, with finite stock.
Exact rational DP in the specified model, bounded work. No game or stash writes.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from time import monotonic
from craft_sequence import money, SearchLimit
from craft_stock_retry import prepare
from craft_inventory import cash_plan, BENCH

@dataclass(frozen=True)
class Value:
    chance:F=F(0)
    cash:F=F(0)
    economic:F=F(0)
    maximum:F=F(0)
    attempts:F=F(0)
    first:int|None=None
    reserve:F=F(0)


def optimize(rows,coverage,ordinary,omens,unit,budget,*,attempts=10,timeout=2,cancel=None,max_work=50000,trade=None,shopping_max_work=50000):
    """Maximize chance, then minimize expected cash and economic cost.

    Optional trade is a hypothetical always-available compatible ready item at a fixed price.
    All policies must target the same confirmed goals (caller contract). A new
    base is purchased after failure; no salvage. Reserve the worst cash branch
    before starting. The optimized menu is finite, not a global crafting solver.
    """
    if not 1<=len(rows)<=16 or type(attempts) is not int or not 1<=attempts<=10 or not 0<timeout<=10 or type(max_work) is not int or not 1<=max_work<=200000:
        raise ValueError('Limites da otimização de estoque inválidos')
    if type(shopping_max_work) is not int or not 1<=shopping_max_work<=50000:raise ValueError('Limite de lista de compras inválido')
    budget=money(budget);trade=money(trade) if trade is not None else None;start=monotonic();work=0
    def check():
        nonlocal work
        work+=1
        if work>max_work or monotonic()-start>=timeout or (cancel is not None and cancel.is_set()):
            raise SearchLimit('Limite/cancelamento da seleção de estratégias; sem ranking parcial.')
    check()
    individual=cash_plan(rows,coverage,ordinary,omens,unit)
    all_stock={};all_prices={};prepared=[]
    for c,cov,one in zip(rows,coverage['candidates'],individual['candidates']):
        check()
        if not one['available']:raise SearchLimit('Distribuição incompleta em uma alternativa; sem ranking completo.')
        names,stock,prices,branches=prepare(c,cov,ordinary,omens,check)
        for n,s,p in zip(names,stock,prices):
            if n in all_stock and all_stock[n]!=s:raise ValueError('Inventário divergente entre alternativas')
            if n!=BENCH and n in all_prices and all_prices[n]!=p:raise ValueError('Preço unitário divergente entre alternativas')
            all_stock[n]=s;all_prices[n]=p
        prepared.append((names,prices,branches))
    names=tuple(sorted(all_stock));stock=tuple(all_stock[n] for n in names);index={n:i for i,n in enumerate(names)}
    menu=[]
    for local,prices,branches in prepared:
        idx=tuple(index[n] for n in local);menu.append((idx,prices,tuple(branches.items())))
    @lru_cache(maxsize=None)
    def options(i,remaining):
        idx,prices,branches=menu[i];out=[]
        for (hit,counts,gross),p in branches:
            check();after=list(remaining);cash=gross
            for j,n,price in zip(idx,counts,prices):
                used=min(n,after[j]);cash-=used*price;after[j]-=used
            if cash<0:raise RuntimeError('Desembolso negativo')
            out.append((hit,tuple(after),gross,cash,p,counts))
        return max(o[3] for o in out),tuple(out)
    @lru_cache(maxsize=None)
    def solve(left,remaining,cap):
        check();best=Value(F(1),trade,trade,trade,F(),0,trade) if trade is not None and trade<=cap else Value()
        if not left:return best
        for i in range(len(menu)):
            check();reserve,branches=options(i,remaining)
            if reserve>cap:continue
            chance=cash=econ=maximum=F();num=F(1)
            for hit,after,gross,paid,p,_ in branches:
                check();v=Value() if hit else solve(left-1,after,cap-paid)
                chance+=p*(1 if hit else v.chance);cash+=p*(paid+v.cash);econ+=p*(gross+v.economic);maximum=max(maximum,paid+v.maximum);num+=p*v.attempts
            candidate=Value(chance,cash,econ,maximum,num,i+1,reserve)
            if (chance,-cash,-econ,-maximum,-num)>(best.chance,-best.cash,-best.economic,-best.maximum,-best.attempts):best=candidate
        return best
    v=solve(attempts,stock,budget)
    if not 0<=v.chance<=1 or not 0<=v.cash<=v.maximum<=budget or v.economic<v.cash or not 0<=v.attempts<=attempts:
        raise RuntimeError('Invariantes de otimização de estoque violadas')
    # Show the next choice for distinct observable failure states of the first
    # attempt. This is a read-only guide; no branch is executed automatically.
    follow={}
    if v.first is not None and v.first!=0:
        for hit,after,gross,paid,p,_ in options(v.first-1,stock)[1]:
            if hit:continue
            k=(after,paid);follow[k]=follow.get(k,F())+p
    next_steps=[]
    for (after,paid),p in sorted(follow.items(),key=lambda kv:(-kv[1],kv[0]))[:10]:
        nxt=solve(attempts-1,after,budget-paid)
        next_steps.append(dict(probability=p,spent=paid,budget_left=budget-paid,consumed=tuple((n,a-b) for n,a,b in zip(names,stock,after) if a>b),next=nxt.first))
    check()
    # Account for purchases only along the chosen policy, without modifying the
    # optimizer or assuming that individual material maxima occur together.
    shopping_start=monotonic();shopping_work=0
    def shopping_check():
        nonlocal shopping_work
        shopping_work+=1
        if (cancel is not None and cancel.is_set()) or shopping_work>shopping_max_work or monotonic()-shopping_start>=1.5:
            raise SearchLimit('Limite/cancelamento da lista de compras.')
    @lru_cache(maxsize=None)
    def purchases(left,remaining,cap):
        shopping_check();choice=solve(left,remaining,cap).first
        if choice is None:return {}
        if choice==0:return {("ready",0):(F(1),1,F(1),trade)}
        i=choice-1;idx,prices,_=menu[i];total={}
        for hit,after,gross,paid,p,counts in options(i,remaining)[1]:
            shopping_check();immediate={}
            # Base charges are kept per candidate, even for equal base names:
            # different initial affix states, item levels or prices are not interchangeable.
            base=gross-sum((q*price for q,price in zip(counts,prices)),F())
            immediate['base',choice]=(1,base)
            for j,q,price in zip(idx,counts,prices):
                n=max(0,q-remaining[j]);key=('bench',choice) if names[j]==BENCH else ('material',names[j])
                if n:immediate[key]=(n,n*price)
            if sum((cost for n,cost in immediate.values()),F())!=paid:raise RuntimeError('Compras não correspondem ao desembolso')
            later={} if hit else purchases(left-1,after,cap-paid)
            for key in immediate.keys()|later.keys():
                shopping_check();n,cost=immediate.get(key,(0,F()));mean,maximum,prob,ec=later.get(key,(F(),0,F(),F()))
                a,b,c,d=total.get(key,(F(),0,F(),F()))
                total[key]=(a+p*(n+mean),max(b,n+maximum),c+p*(1 if n else prob),d+p*(cost+ec))
        return total
    shopping=None
    try:
        totals=purchases(attempts,stock,budget)
        if sum((x[3] for x in totals.values()),F())!=v.cash:raise RuntimeError('Lista de compras inconsistente com desembolso médio')
        shopping=tuple(dict(kind=k[0],key=k[1],expected=x[0],maximum=x[1],probability=x[2],expected_cost=x[3]) for k,x in sorted(totals.items()))
    except SearchLimit:
        if cancel is not None and cancel.is_set():raise
    return dict(trade=trade,shopping=shopping,next_steps=tuple(next_steps),failure_states=len(follow),unit=unit,attempt_cap=attempts,first=v.first,chance=v.chance,expected_spend=v.cash,maximum_spend=v.maximum,expected_economic=v.economic,expected_stock_value=v.economic-v.cash,expected_attempts=v.attempts,reserve=v.reserve,states=solve.cache_info().currsize)


def report(r):
    u=r['unit'];first='Comprar pronto (hipótese de disponibilidade)' if r['first']==0 else f"Alternativa {r['first']}" if r['first'] is not None else 'Não iniciar: nenhuma estratégia com chance positiva dentro dos limites.' 
    lines=['SELEÇÃO DE ESTRATÉGIAS COM ESTOQUE — menu de políticas já calculadas',f'Primeira escolha: {first}',f"Chance acumulada {float(r['chance']):.3%} | desembolso médio {float(r['expected_spend']):.6g} {u} | máximo {float(r['maximum_spend']):.6g} {u} | custo econômico médio {float(r['expected_economic']):.6g} {u}",f"Reserva inicial {float(r['reserve']):.6g} {u} | tentativas médias {float(r['expected_attempts']):.4g} | limite {r['attempt_cap']} | estados {r['states']}"]
    if r.get('trade') is not None:lines.insert(1,f"CENÁRIO COM COMPRA PRONTA — {float(r['trade']):.6g} {u}; supõe item compatível, disponível pelo preço informado inclusive após falhas. Chance inclui compra, não apenas craft. Pode comprar após o limite de tentativas. Não é garantia de aquisição.")
    if r['next_steps']:
        lines.append(f"Após falha da primeira tentativa ({len(r['next_steps'])}/{r['failure_states']} estados; probabilidades incondicionais):")
        for x in r['next_steps']:
            used=', '.join(f'{n} × {q}' for n,q in x['consumed']) or 'nenhum'
            next_choice='comprar pronto' if x['next']==0 else f"alternativa {x['next']}" if x['next'] is not None else 'parar'
            lines.append(f"  {float(x['probability']):.3%} | estoque usado: {used} | gasto {float(x['spent']):.6g} {u} | saldo {float(x['budget_left']):.6g} {u} → {next_choice}")
    lines.append('LISTA DE COMPRAS CONDICIONAL — política adaptativa, todas as tentativas')
    if r.get('shopping') is None:lines.append('Indisponível: limite de contabilização; nenhuma lista parcial.')
    elif not r['shopping']:lines.append('Nenhuma compra planejada.')
    else:
        for x in r['shopping']:
            name=f"Base da alternativa {x['key']}" if x['kind']=='base' else f"Bancada da alternativa {x['key']} (composição desconhecida)" if x['kind']=='bench' else 'Equipamento pronto (hipótese)' if x['kind']=='ready' else x['key']
            lines.append(f"  {name} | média {float(x['expected']):.4g} | até {x['maximum']} | chance de precisar {float(x['probability']):.3%} | desembolso médio {float(x['expected_cost']):.6g} {u}")
    lines.append('Compre apenas conforme os ramos observados. Máximos individuais não são simultâneos; não somar como orçamento de compra antecipada. Bases por alternativa e cobranças de bancada não são currencies. Sem garantia de disponibilidade ou preço.')
    lines.append('Maximiza chance e desempata por menor desembolso e custo econômico médios; pode trocar de alternativa após falha conforme saldo e estoque. Resultado teórico da política de escolha, não um roteiro automático. Confira o estado real após falha; a tabela mostra apenas o próximo passo previsto. Um novo cálculo com orçamento alterado pode gerar outras políticas. Não reotimiza ações dentro de cada craft; sem revenda, execução de compras ou consumo real de estoque.')
    return '\n'.join(lines)
