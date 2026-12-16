"""Independent, bounded ordinary-affix pool model, not a full crafting engine."""
from dataclasses import dataclass
from fractions import Fraction

@dataclass(frozen=True)
class Affix:
    id: str
    name: str
    side: str
    level: int
    groups: tuple
    weight: Fraction
    stats: tuple


def _strings(value, field):
    if not isinstance(value, list) or any(not isinstance(x,str) or not x for x in value):
        raise ValueError('Campo de catálogo inválido: '+field)
    return value


def _weight(rows,tags,default):
    if not isinstance(rows,list): raise ValueError('Pesos ausentes ou inválidos')
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('tag'),str) or type(row.get('weight')) is not int or row['weight']<0:
            raise ValueError('Peso de geração inválido')
        if row['tag'] in tags: return row['weight']
    return default


def _level(m):
    level=m.get('required_level')
    if type(level) is not int or not 0<=level<=100: raise ValueError('Nível de afixo inválido')
    return level


def _groups(m):
    g=_strings(m.get('groups'),'groups')
    if not g: raise ValueError('Afixo sem grupo; modelo não validado')
    return g


# Narrow scope: ordinary equipment with three prefix and three suffix slots.
CLASSES={'Amulet','Amulets','Ring','Rings','Belt','Belts','Boots','Gloves','Helmet','Helmets','Body Armour','Body Armours','Shield','Shields','Bow','Bows','Wand','Wands','Staff','Staves','Sceptre','Sceptres','Claw','Claws','Dagger','Daggers','One Hand Sword','One Hand Swords','Two Hand Sword','Two Hand Swords','One Hand Axe','One Hand Axes','Two Hand Axe','Two Hand Axes','One Hand Mace','One Hand Maces','Two Hand Mace','Two Hand Maces','Crossbow','Crossbows','Quarterstaff','Quarterstaves','Spear','Spears','Flail','Flails','Focus','Foci','Quiver','Quivers'}


def resolve_base(bases, name):
    if not isinstance(bases,dict) or not bases: raise ValueError('Catálogo de bases ausente')
    if name in bases and isinstance(bases[name],dict): return name,bases[name]
    matches=[(k,v) for k,v in bases.items() if isinstance(v,dict) and str(v.get('name','')).casefold()==name.strip().casefold() and v.get('release_state','released')=='released']
    if len(matches)!=1: raise ValueError('Base não encontrada ou ambígua; use o ID exato do catálogo (em inglês).')
    return matches[0]


class NoEligibleAffixes(ValueError):
    """Valid state, but no ordinary outcome in the selected side."""


def validate_state(bases,mods,base_name,ilvl,existing):
    """Validate ordinary state independently of free slots."""
    if type(ilvl) is not int or not 1<=ilvl<=100: raise ValueError('Item level inválido')
    if not isinstance(mods,dict) or not mods: raise ValueError('Catálogo de afixos ausente')
    _,base=resolve_base(bases,base_name)
    if base.get('item_class') not in CLASSES or base.get('domain')!='item' or base.get('release_state','released')!='released':
        raise ValueError('Base fora do escopo: apenas equipamento Rare comum, 3P/3S.')
    tags=set(_strings(base.get('tags'),'tags'))|{'default'}
    blocked=set(); counts={'prefix':0,'suffix':0}
    if len(existing)!=len(set(existing)) or len(existing)>6: raise ValueError('IDs existentes duplicados ou excessivos')
    for k in _strings(base.get('implicits'),'implicits'):
        m=mods.get(k)
        if not isinstance(m,dict): raise ValueError('Implicit da base ausente no catálogo: '+k)
        tags.update(_strings(m.get('adds_tags'),'adds_tags'))
    for k in existing:
        m=mods.get(k)
        if not isinstance(m,dict) or m.get('domain')!='item' or m.get('generation_type') not in counts or m.get('is_essence_only') is not False:
            raise ValueError('Afixo existente desconhecido ou especial: '+k)
        g=set(_groups(m))
        if g&blocked: raise ValueError('Grupos conflitantes no estado informado')
        blocked.update(g);counts[m['generation_type']]+=1
        if _level(m)>ilvl: raise ValueError('Afixo existente acima do item level')
        tags.update(_strings(m.get('adds_tags'),'adds_tags'))
    if max(counts.values())>3: raise ValueError('Slots incompatíveis com 3P/3S')
    return tags,blocked,counts


def _context(bases,mods,base_name,ilvl,existing,side,min_level):
    if type(min_level) is not int or type(ilvl) is not int or not 0<=min_level<=ilvl: raise ValueError('Piso de nível inválido')
    if side not in ('both','prefix','suffix'): raise ValueError('Lado inválido')
    tags,blocked,counts=validate_state(bases,mods,base_name,ilvl,existing)
    allowed={x for x,n in counts.items() if n<3 and side in ('both',x)}
    if not allowed: raise NoEligibleAffixes('Nenhum slot livre no lado escolhido')
    return tags,blocked,allowed


def _candidate(k,m,context,ilvl,min_level):
    """Return a positive-weight candidate before the essence and stats checks."""
    tags,blocked,allowed=context
    if not isinstance(m,dict): raise ValueError('Entrada de afixo inválida')
    if m.get('domain')!='item' or m.get('generation_type') not in allowed: return None
    level=_level(m)
    if not min_level<=level<=ilvl or m.get('is_essence_only') is True: return None
    w=_weight(m.get('spawn_weights'),tags,0)
    if not w: return None
    g=_groups(m)
    if set(g)&blocked: return None
    factor=_weight(m.get('generation_weights'),tags,100)
    weight=Fraction(w*factor,100)
    if not weight: return None
    return level,g,weight


def _affix(k,m,candidate):
    level,g,weight=candidate
    if m.get('is_essence_only') is not False: raise ValueError('Flag essence ausente ou inválida em afixo elegível: '+k)
    stats=m.get('stats')
    if not isinstance(stats,list) or any(not isinstance(x,dict) or not isinstance(x.get('id'),str) or type(x.get('min')) is not int or type(x.get('max')) is not int or x['min']>x['max'] for x in stats):
        raise ValueError('Stats de afixo inválidos: '+k)
    return Affix(k,str(m.get('name','')),m['generation_type'],level,tuple(g),weight,tuple((x['id'],x['min'],x['max']) for x in stats))


def pool(bases,mods,base_name,ilvl,existing,side='both',min_level=0):
    context=_context(bases,mods,base_name,ilvl,existing,side,min_level)
    out=[]
    for k,m in mods.items():
        candidate=_candidate(k,m,context,ilvl,min_level)
        if candidate is not None:out.append(_affix(k,m,candidate))
    if not out: raise NoEligibleAffixes('Pool vazio ou catálogo incompatível; não há chance calculável')
    return sorted(out,key=lambda a:(a.side,a.name,a.level,a.id))


def audit_pool(bases,mods,base_name,ilvl,existing,side='both',sample_limit=12,cancel=None):
    """Diagnostic only: examine the full denominator, never return odds or repair inputs."""
    if type(sample_limit) is not int or not 0<=sample_limit<=50:raise ValueError('Limite de amostra inválido')
    context=_context(bases,mods,base_name,ilvl,existing,side,0)
    result={'known_eligible':0,'known_weight':Fraction(),'unknown_essence':0,'invalid_rows':0,
            'unknown_samples':[],'invalid_samples':[],'skipped':0}
    for k,m in mods.items():
        if cancel is not None and cancel.is_set():raise ValueError('Auditoria cancelada')
        try:
            candidate=_candidate(k,m,context,ilvl,0)
            if candidate is None:
                result['skipped']+=1
                continue
            if m.get('is_essence_only') is not False:
                result['unknown_essence']+=1
                if len(result['unknown_samples'])<sample_limit:
                    result['unknown_samples'].append({'id':k,'side':m['generation_type'],
                        'flag':'missing' if 'is_essence_only' not in m else 'not_boolean'})
                continue
            row=_affix(k,m,candidate)
        except (ValueError,TypeError,KeyError) as e:
            result['invalid_rows']+=1
            if len(result['invalid_samples'])<sample_limit:
                result['invalid_samples'].append({'id':k,'reason':str(e)})
            continue
        result['known_eligible']+=1
        result['known_weight']+=row.weight
    result['known_weight']=str(result['known_weight'])
    result['unknown_samples_truncated']=result['unknown_essence']>len(result['unknown_samples'])
    result['invalid_samples_truncated']=result['invalid_rows']>len(result['invalid_samples'])
    result['status']='blocked' if result['unknown_essence'] or result['invalid_rows'] else (
        'ordinary_pool_compatible' if result['known_eligible'] else 'empty')
    result['note']='Peso conhecido é parcial se bloqueado; nenhuma chance calculada. Não certifica o patch ou a mecânica.'
    return result


def odds(rows,targets):
    targets=set(targets)
    if not targets: raise ValueError('Selecione pelo menos um ID alvo')
    total=sum((x.weight for x in rows),Fraction())
    if total<=0: raise ValueError('Pool vazio')
    eligible={x.id for x in rows}
    if not targets<=eligible: raise ValueError('Alvo fora do pool: '+', '.join(sorted(targets-eligible)))
    hit=sum((x.weight for x in rows if x.id in targets),Fraction())
    return hit/total
