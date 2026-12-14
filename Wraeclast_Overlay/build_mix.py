"""Experimental within-PoB component recombination. Never invent item/gem IDs.
Only existing ordinary slots and same-position gem groups in a compatible context.
"""
from copy import deepcopy
import itertools,math,xml.etree.ElementTree as ET
import build_variants as bv
import intelligence as bi
from engine import active_set,item_label,MAX_XML

SLOTS=frozenset(('Weapon 1','Weapon 2','Helmet','Body Armour','Gloves','Boots','Amulet','Ring 1','Ring 2','Ring 3','Belt','Flask 1','Flask 2','Flask 3','Flask 4','Flask 5','Charm 1','Charm 2','Charm 3'))
MAX_OPTIONS=160


def _signature(e):
    return ET.canonicalize(ET.tostring(e,encoding='unicode'),strip_text=False)


def _group_context(e):
    return (tuple(sorted(e.attrib.items())),tuple(_signature(c) for c in e if c.tag!='Gem'))


def _gems(e):
    return tuple(_signature(c) for c in e if c.tag=='Gem')


def _gem_label(e):
    return ' + '.join((g.get('nameSpec') or g.get('skillId') or g.get('gemId') or '?')[:60] for g in e.findall('Gem'))[:140]


def _discover(raw):
    info=bv.inspect(raw);root=bv._root(raw);bv._validate_selected(root)
    ip=root.find('Items');sp=root.find('Skills');items=active_set(ip,'ItemSet','activeItemSet');skills=active_set(sp,'SkillSet','activeSkillSet')
    texts={e.get('id'):(e.text or '') for e in ip.findall('Item')};options={};seen=set()
    def add(key,kind,target,source,label,payload,signature):
        token=(key,signature)
        if token in seen:return
        seen.add(token)
        if len(options)>=MAX_OPTIONS:raise ValueError('Mais de 160 opções; reduza conjuntos no PoB antes de combinar.')
        ident=f'{len(options)+1:03d}'
        options[ident]=dict(id=ident,key=key,kind=kind,target=target,source=source,label=label,payload=payload)
    active_slots={s.get('name'):s for s in items.findall('Slot')}
    for donor in ip.findall('ItemSet'):
        if donor is items:continue
        ds=donor.findall('Slot');names=[s.get('name') for s in ds]
        if len(names)!=len(set(names)):continue
        for s in ds:
            name=s.get('name');old=active_slots.get(name);iid=s.get('itemId')
            if name not in SLOTS or old is None or iid not in texts or iid==old.get('itemId'):continue
            if not texts[iid].strip() or list(s) or list(old):continue
            # Only itemId changes; no slot effect, weapon swap or other metadata migration.
            if {k:v for k,v in s.attrib.items() if k!='itemId'}!={k:v for k,v in old.attrib.items() if k!='itemId'}:continue
            if texts[iid]==texts.get(old.get('itemId')):continue
            add('item:'+name,'item',name,donor.get('id'),f'{name}: {item_label(texts[iid])[:110]} (set {donor.get("id")})',iid,iid)
    active_groups=skills.findall('Skill')
    for donor in sp.findall('SkillSet'):
        if donor is skills:continue
        ds=donor.findall('Skill')
        if len(ds)!=len(active_groups):continue
        for i,(old,new) in enumerate(zip(active_groups,ds),1):
            if old.get('enabled','true')=='false' or _group_context(old)!=_group_context(new):continue
            # Do not move the main group index or change non-gem context. Keep group
            # order and require the same number of gems to avoid index remapping.
            og=old.findall('Gem');ng=new.findall('Gem')
            if not og or len(og)!=len(ng) or _gems(old)==_gems(new):continue
            if not all(g.get('nameSpec') or g.get('skillId') or g.get('gemId') for g in ng):continue
            if not any(g.get('enabled','true')!='false' for g in ng):continue
            if any(list(g) for g in og+ng):continue
            add('gem:'+str(i),'gem',i,donor.get('id'),f'Grupo {i}: {_gem_label(new)} (set {donor.get("id")})',tuple(deepcopy(g) for g in ng),_gems(new))
    return info,options


def inspect(raw):
    _,opts=_discover(raw)
    return [{k:v for k,v in opt.items() if k!='payload'} for opt in opts.values()]


def generate(raw,option_ids,confirmed=False,include_baseline=True):
    if confirmed is not True:raise ValueError('Confirme as alternativas; requisitos e skill principal exigem revisão no PoB.')
    if type(include_baseline) is not bool:raise ValueError('Opção de referência inválida')
    info,opts=_discover(raw)
    if not isinstance(option_ids,(tuple,list)) or not 1<=len(option_ids)<=MAX_OPTIONS or any(not isinstance(i,str) or i not in opts for i in option_ids) or len(set(option_ids))!=len(option_ids):raise ValueError('Opções desconhecidas ou duplicadas')
    dimensions={}
    for i in option_ids:dimensions.setdefault(opts[i]['key'],[None]).append(opts[i])
    count=math.prod(map(len,dimensions.values()))
    if count-(not include_baseline)>bv.MAX_VARIANTS:raise ValueError('Mais de 12 combinações incluindo a referência; reduza a seleção.')
    choices=[(None,[o for o in choice if o is not None],None) for choice in itertools.product(*dimensions.values()) if include_baseline or any(choice)]
    return _assemble(raw,info,choices)


def _assemble(raw,info,choices):
    """Apply explicit recipes without a Cartesian product. Callers validate selection."""
    rows=[];total=0;seen=set();active=lambda key:next(v['id'] for v in info[key] if v['active'])
    for name,edits,tree in choices:
        root=bv._root(raw);ip=active_set(root.find('Items'),'ItemSet','activeItemSet');sp=active_set(root.find('Skills'),'SkillSet','activeSkillSet')
        if tree is not None and tree!=active('trees'):root.find('Tree').set('activeSpec',tree)
        for opt in edits:
            if opt['kind']=='external_item':
                parent=root.find('Items');used={e.get('id') for e in parent.findall('Item')};i=1
                while str(i) in used:i+=1
                ET.SubElement(parent,'Item',id=str(i)).text=opt['payload']
                next(s for s in ip.findall('Slot') if s.get('name')==opt['target']).set('itemId',str(i))
            elif opt['kind']=='tree_expansion':
                root.find('Tree').findall('Spec')[opt['target']-1].set('nodes',','.join(opt['payload']))
            elif opt['kind']=='item':
                next(s for s in ip.findall('Slot') if s.get('name')==opt['target']).set('itemId',opt['payload'])
            else:
                group=sp.findall('Skill')[opt['target']-1];indices=[i for i,c in enumerate(group) if c.tag=='Gem']
                for i,g in zip(indices,opt['payload']):group.remove(group[i]);group.insert(i,deepcopy(g))
        bv._validate_selected(root);text=ET.tostring(bv._strip(root),encoding='unicode');size=len(text.encode());total+=size
        if size>MAX_XML or total>bv.MAX_BYTES:raise ValueError('Lote XML excessivo')
        h=bv.fingerprint(text)
        if h in seen:continue
        seen.add(h);snap=bi.snapshot(text);baseline=not edits and (tree is None or tree==active('trees'))
        label=name or (('; '.join(o['label'] for o in edits)) if edits else 'Referência original')
        rows.append(dict(name=(label if baseline else 'Experimental: '+label)[:120],raw_pob=text,hash=snap['hash'],fingerprint=h,base_hash=info['hash'],patch=info['patch'],item_set=active('items'),skill_set=active('skills'),tree_spec=tree or active('trees'),status='EXPERIMENTAL_UNVALIDATED',is_baseline=baseline,mix_edits=[{k:o[k] for k in ('kind','target','source','label')} for o in edits]))
    if not any(not r['is_baseline'] for r in rows):raise ValueError('Nenhuma variante diferente')
    return rows


def deltas(batch,rows):
    """Only within a complete, same-scenario CLI batch; no saved metric fallback."""
    if batch.get('complete') is not True or batch.get('status')!='CLI_JSON_ONLY_NOT_SEMANTICALLY_VERIFIED':return {}
    base=[r['fingerprint'] for r in rows if r.get('is_baseline') is True]
    if len(base)!=1:return {}
    results={r['fingerprint']:r for r in batch['results']}
    if len(results)!=len(rows) or set(results)!={r['fingerprint'] for r in rows}:return {}
    ref=results[base[0]]
    if not all(math.isfinite(r[k]) and r[k]>0 for r in results.values() for k in ('dps','ehp')):return {}
    return {h:((r['dps']/ref['dps']-1)*100,(r['ehp']/ref['ehp']-1)*100) for h,r in results.items() if h!=base[0]}
