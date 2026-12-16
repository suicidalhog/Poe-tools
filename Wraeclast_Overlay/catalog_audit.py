"""Read-only, bounded reports for ordinary equipment on the current catalog."""
from craft_pool import CLASSES, NoEligibleAffixes, audit_pool


def flag_profile(mods):
    counts={'true':0,'false':0,'missing':0,'not_boolean':0}
    for m in mods.values():
        if not isinstance(m,dict):
            counts['not_boolean']+=1
        elif 'is_essence_only' not in m:
            counts['missing']+=1
        elif m['is_essence_only'] is True:
            counts['true']+=1
        elif m['is_essence_only'] is False:
            counts['false']+=1
        else:
            counts['not_boolean']+=1
    return counts


def representatives(bases,limit=24):
    """One stable, released, implicit-free ordinary base per exact source class."""
    if type(limit) is not int or not 1<=limit<=50:raise ValueError('Limite de classes inválido')
    selected={}
    for key,b in bases.items():
        if not isinstance(b,dict):continue
        cls=b.get('item_class')
        if not isinstance(cls,str) or cls not in CLASSES or b.get('domain')!='item' or b.get('release_state','released')!='released' or b.get('implicits')!=[]:continue
        if cls not in selected or key<selected[cls]:selected[cls]=key
    classes=sorted(selected.items())
    return classes[:limit],len(classes)


def matrix(bases,mods,ilvl=80,limit=24,sample_limit=6):
    """Audit a deterministic sample of equipment classes without new HTTP or odds."""
    if type(ilvl) is not int or not 1<=ilvl<=100:raise ValueError('Item level inválido')
    if type(sample_limit) is not int or not 0<=sample_limit<=50:raise ValueError('Limite de amostra inválido')
    selected,total=representatives(bases,limit)
    scenarios=[]
    for cls,key in selected:
        row={'class':cls,'base_id':key,'ilvl':ilvl,'existing':[]}
        try:row.update(audit_pool(bases,mods,key,ilvl,[],sample_limit=sample_limit))
        except NoEligibleAffixes as e:row.update(status='empty',error=str(e))
        except (ValueError,TypeError,KeyError) as e:row.update(status='blocked_state',error=str(e))
        scenarios.append(row)
    counts={s:sum(r['status']==s for r in scenarios) for s in ('ordinary_pool_compatible','blocked','blocked_state','empty')}
    return {'class_candidates':total,'class_sampled':len(selected),'class_sample_truncated':len(selected)<total,
            'flag_profile_all_mods':flag_profile(mods),'scenario_counts':counts,'scenarios':scenarios,
            'note':'Amostra hipotética por classe, não cobertura integral. Sem chance, preços, certificação de patch ou gate.'}
