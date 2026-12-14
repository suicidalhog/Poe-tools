"""Conditional craft economics; values are user-supplied net resale scenarios.

No market inference, no automatic execution, no independent-reset assumptions.
"""
from dataclasses import dataclass
from fractions import Fraction
from craft_sequence import Plan, money

@dataclass(frozen=True)
class Profit:
    probability: Fraction
    expected_proceeds: Fraction
    expected_spend: Fraction
    expected_profit: Fraction
    loss_probability: Fraction
    flat_probability: Fraction
    gain_probability: Fraction
    worst_profit: Fraction
    best_profit: Fraction
    capital_at_risk: Fraction
    break_even_success: Fraction | None
    return_on_expected_cost: Fraction | None


def evaluate(plan, base_value, success_value, failure_value):
    """Net profit vs selling the starting item now (or purchasing at base_value).

    All amounts in one currency. Sale values are constant conditional scenarios,
    net of any costs/fees the user wishes to model. Zero is explicit, not missing.
    No inference from target IDs about market value or numerical rolls.
    """
    base, hit, miss = map(money, (base_value, success_value, failure_value))
    if not isinstance(plan, Plan) or len(plan.success)!=len(plan.failure) or not plan.success:
        raise ValueError('Distribuição inválida')
    if any(not isinstance(p, Fraction) or p<0 for p in (*plan.success,*plan.failure)) or sum(plan.success)+sum(plan.failure)!=1:
        raise ValueError('Distribuição inválida ou incompleta')
    if plan.action_cost<0 or plan.maximum_spend>plan.budget:
        raise ValueError('Custos ou orçamento inválidos')
    outcomes=[]
    for i,(a,b) in enumerate(zip(plan.success,plan.failure)):
        for mass, resale in ((a,hit),(b,miss)):
            if mass:outcomes.append((mass,(resale if i else base)-base-i*plan.action_cost))
    prob=plan.probability
    hit_sold=prob-plan.success[0]
    miss_sold=1-prob-plan.failure[0]
    unchanged=plan.success[0]+plan.failure[0]
    proceeds=hit_sold*hit+miss_sold*miss+unchanged*base
    cost=base+plan.expected_spend
    profit=proceeds-cost
    loss=sum((p for p,v in outcomes if v<0),Fraction())
    flat=sum((p for p,v in outcomes if not v),Fraction())
    gain=1-loss-flat
    # Zero-action outcomes keep the original item, so their value cannot depend on the hypothetical resale.
    threshold=max(Fraction(),(cost-miss_sold*miss-unchanged*base)/hit_sold) if hit_sold else None
    return Profit(prob,proceeds,plan.expected_spend,profit,loss,flat,gain,
                  min(v for _,v in outcomes),max(v for _,v in outcomes),
                  base+plan.maximum_spend,threshold,profit/cost if cost else None)


def ranking(candidates):
    """Rank (horizon, Profit) only within identical user valuation assumptions.

    No-craft is a zero incremental-profit / zero-risk comparison, not a recipe.
    """
    return sorted(candidates,key=lambda x:(-x[1].expected_profit,x[1].loss_probability,x[1].capital_at_risk,x[0]))


def format_profit(result, unit):
    def amt(x):return f'{float(x):.6g} {unit}'
    def pct(x):return f'{float(x):.4%}'
    return '\n'.join([
        'CRAFT PROFIT SCANNER — cenário informado, não cotação de mercado',
        f'Valor médio líquido de saída: {amt(result.expected_proceeds)}',
        f'Lucro incremental esperado: {amt(result.expected_profit)}',
        f'Chance de prejuízo: {pct(result.loss_probability)} | empate: {pct(result.flat_probability)} | lucro: {pct(result.gain_probability)}',
        f'Pior / melhor resultado modelado: {amt(result.worst_profit)} / {amt(result.best_profit)}',
        f'Capital máximo comprometido (base + ações): {amt(result.capital_at_risk)}',
        'Valor líquido de sucesso para equilíbrio: '+(amt(result.break_even_success) if result.break_even_success is not None else 'indefinido; sem sucesso após adição'),
        'Retorno sobre custo médio: '+(pct(result.return_on_expected_cost) if result.return_on_expected_cost is not None else 'indefinido; custo médio zero'),
        'Referência: vender a base agora (lucro incremental 0). Orçamento do solver cobre somente ações, não a base.',
        'Valores de revenda líquidos manuais e constantes para sucesso/falha após adição; sem ação, valor da base preservado. Risco é condicional a esses valores e ao modelo; não inclui variação de rolls, liquidez, prazo de venda ou reinvestimento.'])
