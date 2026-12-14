"""Conservative per-attempt material coverage against a user-confirmed inventory.
No account reads, stock mutation, price deductions or purchase actions.
"""
from collections import Counter
from craft_recipe import ACTIONS
from craft_methods import OMENS
from stash_review import parse

BENCH = 'Receita de bancada confirmada (custo informado)'


def coverage(rows, doc, game, league, confirmed=False):
    if confirmed is not True:
        raise ValueError('Confirme a origem, quantidades e disponibilidade do inventário.')
    origin, entries = parse(doc, game, league)
    stock = Counter()
    for item in entries:
        if item['kind'] == 'exchange':
            stock[item['category'], item['name']] += item['quantity']
    results = []
    for index, candidate in enumerate(rows, 1):
        needed = Counter(dict(candidate.policy.maximum_materials))
        essence = candidate.preparation[0] if candidate.preparation else None
        if essence:
            needed[essence] += 1
        materials = []
        for name, count in sorted(needed.items()):
            if type(count) is not int or count <= 0:
                raise ValueError('Quantidade máxima inválida na política.')
            if name in ACTIONS.values():
                category = 'Currency'
            elif game == 'PoE 2' and name in [v[2] for v in OMENS.values()]:
                category = 'Ritual'
            elif game == 'PoE 2' and name == essence:
                category = 'Essences'
            else:
                category = None  # e.g. bench cost isn't a material identity
            have = stock[category, name] if category is not None else None
            materials.append(dict(name=name, category=category, required=count,
                                  available=have, missing=max(0, count-have) if have is not None else None))
        results.append(dict(index=index, base=candidate.base, ilvl=candidate.ilvl,
                            materials=materials, covered=all(m['missing']==0 for m in materials)))
    return dict(source=origin, candidates=results)


def report(result):
    lines = ['COBERTURA DE MATERIAIS — inventário declarado, uma tentativa por alternativa',
             'Origem declarada: '+result['source'],
             'Alternativas independentes: o mesmo estoque é reutilizado na comparação, não reservado entre candidatos.']
    for c in result['candidates']:
        lines.append(f"\n{c['index']}. {c['base']} | ilvl {c['ilvl']}")
        for m in c['materials']:
            if m['missing'] is None:
                lines.append(f"{m['name']}: até {m['required']} | composição desconhecida; conferir manualmente")
            else:
                lines.append(f"{m['name']}: até {m['required']} | estoque informado {m['available']} | faltam até {m['missing']}")
        lines.append('Materiais identificados cobertos para uma tentativa.' if c['covered'] else 'Há falta ou material sem identificação completa.')
    lines.append('Máximos individuais podem ocorrer em ramos diferentes. Não inclui aquisição da base, reinícios, outros crafts nem disponibilidade real. Não reduz o custo econômico do solver nem confirma que o inventário está atualizado.')
    return '\n'.join(lines)


def cash_plan(rows, result, ordinary, omens, unit):
    """One fixed policy, one attempt: exact cash distribution from action multisets.
    Uses the same confirmed prices as the solver, never reprices or consumes stash.
    Bench composition remains unknown and its full declared charge is reserved.
    """
    from fractions import Fraction as F
    from craft_sequence import money
    from craft_methods import materials as action_materials
    if not isinstance(unit,str) or not unit.strip() or len(unit)>40:
        raise ValueError('Moeda inválida')
    prices={ACTIONS[a]:money(v) for a,v in ordinary.items()}
    prices.update({OMENS[a][2]:money(v) for a,v in omens.items()})
    if len(rows)!=len(result['candidates']):raise ValueError('Cobertura incompatível')
    out=[]
    for i,(candidate,cov) in enumerate(zip(rows,result['candidates']),1):
        if (cov['index'],cov['base'],cov['ilvl'])!=(i,candidate.base,candidate.ilvl):raise ValueError('Cobertura incompatível')
        paths=candidate.policy.action_paths
        if not paths:
            out.append(dict(index=i,available=False,reason='Limite de distribuição de consumo; sem estimativa de desembolso.'));continue
        rate=dict(prices);base=candidate.price
        essence=candidate.preparation[0] if candidate.preparation else None
        if essence:
            rate[essence]=candidate.preparation[2];base-=rate[essence]
        if candidate.bench:rate[BENCH]=candidate.bench[1]
        if base<0:raise ValueError('Aquisição inválida')
        stock={m['name']:m['available'] or 0 for m in cov['materials']}
        expected=F();maximum=F();economic=F();economic_max=F();mass=F()
        for bag,prob in paths:
            needed=Counter(n for a in bag for n in action_materials(a))
            if essence:needed[essence]+=1
            if any(n not in rate or n not in stock for n in needed):raise ValueError('Preço ou cobertura de material ausente')
            gross=base+sum((qty*rate[n] for n,qty in needed.items()),F())
            cash=base+sum((max(0,qty-stock[n])*rate[n] for n,qty in needed.items()),F())
            expected+=prob*cash;maximum=max(maximum,cash);economic+=prob*gross;economic_max=max(economic_max,gross);mass+=prob
        if mass!=1 or economic!=candidate.attempt or economic_max!=candidate.max_capital or expected>economic or maximum>economic_max:
            raise ValueError('Preços ou distribuição não correspondem à política; recalcule.')
        out.append(dict(index=i,available=True,expected=expected,maximum=maximum,economic=economic,economic_max=economic_max,stock_value=economic-expected))
    return dict(unit=unit,candidates=out)


def cash_report(result):
    u=result['unit'];lines=['DESEMBOLSO ESTIMADO — mesma política, preços confirmados, uma tentativa']
    for c in result['candidates']:
        if not c['available']:
            lines.append(f"{c['index']}. {c['reason']}");continue
        lines.append(f"{c['index']}. Desembolso médio {float(c['expected']):.6g} {u} | máximo {float(c['maximum']):.6g} {u} | custo econômico médio {float(c['economic']):.6g} {u} | valor médio do estoque utilizado {float(c['stock_value']):.6g} {u}")
    lines.append('Base sempre considerada adquirida pelo preço informado. Bancada sem composição: custo integral reservado. Não representa preço ao vivo; não reotimiza política, orçamento ou reinícios, não reserva estoque. Alternativas independentes. O custo econômico permanece inalterado.')
    return '\n'.join(lines)
