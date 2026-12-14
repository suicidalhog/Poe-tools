"""Opt-in narrow PoE2 side-control model. No real patch/catalog certification.
Each action consumes one ordinary orb and, if named, exactly one Omen.
No stacking, tiered currencies, essence, bench, or creation of fractures.
"""
from craft_recipe import ACTIONS
from craft_sequence import money

OMENS = {
    'add_prefix': ('add', 'prefix', 'Omen of Sinistral Exaltation'),
    'add_suffix': ('add', 'suffix', 'Omen of Dextral Exaltation'),
    'remove_prefix': ('remove', 'prefix', 'Omen of Sinistral Annulment'),
    'remove_suffix': ('remove', 'suffix', 'Omen of Dextral Annulment'),
}
LABELS = ACTIONS | {k: ACTIONS[a]+' + '+omen for k,(a,_,omen) in OMENS.items()} | {'bench':'Bancada: afixo final confirmado'}


def allowed(game, special=False):
    if game not in ('PoE 1','PoE 2'):
        raise ValueError('Jogo inválido')
    return tuple(k for k in LABELS if k!='bench' and (game=='PoE 2' or k in ('add','remove')) and (special or k not in OMENS))


def operation(key):
    return OMENS[key][:2] if key in OMENS else (key,'both')


def materials(key):
    if key=='bench':return ('Receita de bancada confirmada (custo informado)',)
    if key in OMENS:
        a,_,omen=OMENS[key]
        return (ACTIONS[a],omen)
    return (ACTIONS[key],)


def combined_costs(ordinary,omens):
    """All prices in one explicit unit. Missing base orb is an error."""
    result=dict(ordinary)
    for key,value in omens.items():
        if key not in OMENS:raise ValueError('Omen não suportado')
        orb=OMENS[key][0]
        if orb not in ordinary:raise ValueError('Informe preço da currency base para '+LABELS[key])
        from decimal import Decimal
        f=money(ordinary[orb])+money(value)
        result[key]=str(Decimal(f.numerator)/Decimal(f.denominator))
        money(result[key])
    return result


def shopping(plan):
    """Expected usage, not a worst-case list or executable recipe."""
    from collections import defaultdict
    from fractions import Fraction
    out=defaultdict(Fraction)
    for action,expected in plan.usage:
        for name in materials(action):out[name]+=expected
    return tuple(sorted(out.items()))


def prepare_magic(bases,mods,base,ilvl,existing,preparation):
    """Conditional single Essence upgrade using an explicitly confirmed mapping.
    Only natural, ordinary-pool target mods. No inference of essence mappings,
    no special crafted tags or exceptions to item level/slots. No second essence.
    """
    from craft_pool import validate_state, pool
    if not isinstance(preparation,dict) or set(preparation)!={'essence','mod','price'}:
        raise ValueError('Preparação Magic: informe nome, ID garantido e custo da Essence')
    name,key=preparation['essence'],preparation['mod']
    if not isinstance(name,str) or not name.startswith(('Essence of ','Lesser Essence of ','Greater Essence of ')) or len(name)>100 or not isinstance(key,str) or not key or key in existing:
        raise ValueError('Use apenas Lesser/Normal/Greater Essence com ID novo confirmado')
    _,_,counts=validate_state(bases,mods,base,ilvl,existing)
    if not 1<=len(existing)<=2 or max(counts.values())>1:
        raise ValueError('Magic comum requer 1–2 afixos, máximo 1P/1S')
    if key not in {a.id for a in pool(bases,mods,base,ilvl,existing)}:
        raise ValueError('ID garantido não pertence ao pool ordinário compatível; método não modelado')
    state=tuple(sorted((*existing,key)))
    validate_state(bases,mods,base,ilvl,state)
    return state,(name,key,money(preparation['price']))


def bench_mod(bases,mods,base,ilvl,descriptor):
    """Single terminal bench mod, explicitly unlocked and compatible by declaration.
    Excludes existing crafted modifiers (ordinary state validation), metamods, rerolls,
    replacement and all post-bench transitions. No roll probabilities inferred.
    """
    from craft_pool import resolve_base, _groups, _level
    if not isinstance(descriptor,dict) or set(descriptor)!={'mod','price','confirmed'} or descriptor['confirmed'] is not True:raise ValueError('Confirme receita de bancada desbloqueada, compatível e ordinária')
    key=descriptor['mod']
    if not isinstance(key,str) or not key:raise ValueError('ID de bancada inválido')
    m=mods.get(key)
    if not isinstance(m,dict) or m.get('domain')!='crafted' or m.get('generation_type') not in ('prefix','suffix'):raise ValueError('ID não é afixo de bancada modelado')
    # Reject tag-changing and recognized meta-mods; only direct numeric stats.
    if m.get('adds_tags')!=[] or _level(m)>ilvl:raise ValueError('Bancada fora do subconjunto ordinário conservador')
    groups=_groups(m);stats=m.get('stats')
    if not isinstance(stats,list) or not stats or any(not isinstance(s,dict) or not isinstance(s.get('id'),str) or type(s.get('min')) is not int or type(s.get('max')) is not int or not 0<s['min']<=s['max'] or any(x in s['id'].casefold() for x in ('cannot_roll','cannot_change','can_have_multiple','crafted_modifiers','multimod','can_have_up_to')) for s in stats):raise ValueError('Stats de bancada fora do subconjunto numérico')
    resolve_base(bases,base)
    return key,m['generation_type'],tuple(groups),tuple((s['id'],s['min'],s['max']) for s in stats),money(descriptor['price'])


def bench_available(bases,mods,base,ilvl,state,prepared):
    from craft_pool import validate_state
    key,side,groups,_,_=prepared
    _,blocked,counts=validate_state(bases,mods,base,ilvl,state)
    return key not in state and counts[side]<3 and not blocked.intersection(groups)
