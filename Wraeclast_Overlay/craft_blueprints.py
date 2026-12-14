"""Theoretical minimal goal bundles, not generated item text or crafting odds."""
from time import monotonic
from craft_pool import pool, resolve_base, NoEligibleAffixes
from craft_target import parse_goals,goal_groups
from craft_sequence import SearchLimit


def design(bases,mods,base,ilvl,goals,confirmed=False,*,cancel=None,timeout=8):
    if confirmed is not True:raise ValueError('Confirme as hipóteses e a origem do catálogo.')
    if not isinstance(base,str) or not base.strip() or not 0<timeout<=30:raise ValueError('Base ou limite inválido')
    start=monotonic();nodes=0
    def check():
        nonlocal nodes
        nodes+=1
        if nodes>15000 or monotonic()-start>=timeout or (cancel is not None and cancel.is_set()):raise SearchLimit('Busca de projetos excedida ou cancelada; sem resultado parcial.')
    check();goals=parse_goals(goals);base,record=resolve_base(bases,base.strip());groups=goal_groups(bases,mods,base,ilvl,(),goals)
    # Restrict eligibility checks to target mods plus implicit definitions. We do
    # not normalize weights or claim probabilities; unrelated affixes are omitted.
    ids=set().union(*map(set,groups));subset={k:mods[k] for k in ids|set(record['implicits'])}
    seen=set();found={}
    def walk(order):
        check();chosen=frozenset(order)
        if chosen in seen:return
        seen.add(chosen)
        if all(chosen.intersection(g) for g in groups):
            # Only irredundant goal bundles; never fabricate an existing Rare.
            if any(all((chosen-{k}).intersection(g) for g in groups) for k in chosen):return
            found[chosen]=order;return
        if len(order)>=6:return
        missing=set().union(*(set(g) for g in groups if not chosen.intersection(g)))
        try:eligible=pool(bases,subset,base,ilvl,order)
        except NoEligibleAffixes:return
        for affix in eligible:
            if affix.id in missing:walk((*order,affix.id))
    walk(());check()
    ordered=sorted(found.values(),key=lambda seq:(len(seq),max(mods[k]['required_level'] for k in seq),tuple(sorted(seq))))
    return dict(base=base,name=record.get('name',base),ilvl=ilvl,goals=goals,count=len(ordered),designs=[dict(order=seq,affixes=[dict(id=k,side=mods[k]['generation_type'],level=mods[k]['required_level'],stats=mods[k]['stats']) for k in seq]) for seq in ordered[:12]])


def report(result):
    lines=[f"PROJETOS TEÓRICOS — {result['name']} ({result['base']}) | ilvl {result['ilvl']}",f"{result['count']} combinações mínimas encontradas; até 12 exibidas. Meta por mínimo de um afixo, sem soma de rolls.", 'Somente afixos ordinários já elegíveis no pool inicial; ordem com peso positivo no modelo restrito. Não é chance, receita desde Normal/Magic, item PoB, preço, DPS ou prova de disponibilidade.']
    for i,d in enumerate(result['designs'],1):
        lines.append(f"\n{i}. Ordem teórica: {' → '.join(d['order'])}")
        for a in d['affixes']:lines.append(f"  {a['side']} | {a['id']} | ilvl >= {a['level']} | "+', '.join(f"{s['id']} {s['min']}–{s['max']}" for s in a['stats']))
    lines.append('Use as mesmas metas no Planejar craft, com estados iniciais reais e preços confirmados. Não cole os IDs projetados como afixos já existentes.')
    return '\n'.join(lines)
