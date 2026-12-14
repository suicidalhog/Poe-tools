"""Explicit external PoB components; preserve recipient scenario and do not invent stats."""
from copy import deepcopy
import itertools,math,re
import build_mix as bm
import build_variants as bv
import intelligence as bi
from engine import active_set,item_label


def discover(raw,donor):
    info=bv.inspect(raw);di=bv.inspect(donor);a=bi.snapshot(raw);b=bi.snapshot(donor)
    if any(a[k] in ('','?',None) or a[k]!=b[k] for k in ('class','asc','patch')):raise ValueError('Doador deve ter classe, ascendência e versão da árvore idênticas e identificadas.')
    root=bv._root(raw);src=bv._root(donor);bv._validate_selected(root);bv._validate_selected(src)
    ai=root.find('Items');si=src.find('Items');dst=active_set(ai,'ItemSet','activeItemSet');ds=active_set(si,'ItemSet','activeItemSet')
    dest={s.get('name'):s for s in dst.findall('Slot')};texts={s.get('id'):s for s in si.findall('Item')};oldtexts={s.get('id'):s.text for s in ai.findall('Item')}
    opts={};source='PoB externo '+bv.fingerprint(donor)[:16]
    def add(kind,target,payload,label):
        ident=f'{len(opts)+1:03d}';opts[ident]=dict(id=ident,key=kind+':'+str(target),kind=kind,target=target,payload=payload,source=source,label=label)
    for slot in ds.findall('Slot'):
        name=slot.get('name');old=dest.get(name);item=texts.get(slot.get('itemId'))
        if name not in bm.SLOTS or old is None or item is None or list(old) or list(slot) or list(item) or set(item.attrib)!={'id'}:continue
        if {k:v for k,v in old.attrib.items() if k!='itemId'}!={k:v for k,v in slot.attrib.items() if k!='itemId'}:continue
        text=item.text or ''
        if not text.strip() or len(text)>64000 or text==oldtexts.get(old.get('itemId')):continue
        add('external_item',name,text,f'{name}: {item_label(text)[:100]}')
    ag=active_set(root.find('Skills'),'SkillSet','activeSkillSet').findall('Skill');dg=active_set(src.find('Skills'),'SkillSet','activeSkillSet').findall('Skill')
    if len(ag)==len(dg):
        for i,(old,new) in enumerate(zip(ag,dg),1):
            if old.get('enabled','true')=='false' or bm._group_context(old)!=bm._group_context(new):continue
            og=old.findall('Gem');ng=new.findall('Gem')
            if not og or len(og)!=len(ng) or bm._gems(old)==bm._gems(new) or any(list(g) for g in og+ng):continue
            # No importing unknown reference attributes from another document.
            allowed={'nameSpec','skillId','gemId','level','quality','qualityId','variantId','enabled','enableGlobal1','enableGlobal2','count'}
            if any(set(g.attrib)-allowed or not (g.get('gemId') or g.get('skillId')) or (g.text or '').strip() for g in ng):continue
            if not any(g.get('enabled','true')!='false' for g in ng):continue
            add('gem',i,tuple(deepcopy(g) for g in ng),f'Grupo {i}: {bm._gem_label(new)}')
    return info,opts


def inspect(raw,donor):return [{k:v for k,v in o.items() if k!='payload'} for o in discover(raw,donor)[1].values()]


def generate(raw,donor,ids,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme origem autorizada, mesmo jogo e revisão de compatibilidade.')
    info,opts=discover(raw,donor)
    if not isinstance(ids,(tuple,list)) or not ids or any(not isinstance(x,str) or x not in opts for x in ids) or len(set(ids))!=len(ids):raise ValueError('Seleção inválida')
    if 2**len(ids)>bv.MAX_VARIANTS:raise ValueError('Selecione até 3 componentes por lote (inclui referência)')
    choices=[(None,[opts[i] for i,on in zip(ids,flags) if on],None) for flags in itertools.product((False,True),repeat=len(ids))]
    return bm._assemble(raw,info,choices)
