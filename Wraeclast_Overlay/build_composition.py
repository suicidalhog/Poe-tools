"""Compose independently generated experimental components from one reference.
Bounded factorial design (reference, single edits, interactions), not a game optimizer.
"""
from copy import deepcopy
from itertools import combinations
import build_mix as bm
import build_variants as bv
from engine import active_set

KINDS={'item':'equipment','external_item':'equipment','gem':'support','tree_expansion':'tree'}


def ordinary_items(raw):
    _,opts=bm._discover(raw)
    return [deepcopy(o) for o in opts.values() if o['kind']=='item'][:11]


def collect(raw,rows):
    """Extract single edits only, replay and verify no collateral XML changes.
    Intended for in-process generator output, not authentication of arbitrary files.
    """
    info=bv.inspect(raw);ref=bv.fingerprint(raw);out={k:[] for k in KINDS.values()}
    if not isinstance(rows,list) or len(rows)>bv.MAX_VARIANTS:raise ValueError('Lote inválido')
    for r in rows:
        if r.get('is_baseline'):continue
        edits=r.get('mix_edits',[])
        if len(edits)!=1 or edits[0].get('kind') not in KINDS:continue
        if r.get('base_hash')!=info['hash'] or r.get('patch')!=info['patch'] or r.get('status')!='EXPERIMENTAL_UNVALIDATED' or r.get('fingerprint')!=bv.fingerprint(r['raw_pob']):raise ValueError('Componente de outra referência ou alterado')
        opt=dict(edits[0]);kind,target=opt['kind'],opt['target'];root=bv._root(r['raw_pob']);bv._validate_selected(root)
        if kind in ('item','external_item'):
            if target not in bm.SLOTS:raise ValueError('Slot não suportado')
            parent=root.find('Items');active=active_set(parent,'ItemSet','activeItemSet');slot=next((s for s in active.findall('Slot') if s.get('name')==target),None)
            if slot is None:raise ValueError('Slot ausente')
            iid=slot.get('itemId');item=next((i for i in parent.findall('Item') if i.get('id')==iid),None)
            if item is None or not (item.text or '').strip():raise ValueError('Item ausente')
            opt['payload']=iid if kind=='item' else item.text
        elif kind=='gem':
            groups=active_set(root.find('Skills'),'SkillSet','activeSkillSet').findall('Skill')
            if type(target) is not int or not 1<=target<=len(groups):raise ValueError('Grupo inválido')
            opt['payload']=tuple(deepcopy(g) for g in groups[target-1].findall('Gem'))
        else:
            specs=root.find('Tree').findall('Spec')
            if type(target) is not int or not 1<=target<=len(specs):raise ValueError('Spec inválida')
            opt['payload']=tuple(specs[target-1].get('nodes','').split(','))
        # Rebuild with the exact same reference to reject side effects and stale IDs.
        replay=bm._assemble(raw,info,[(None,[opt],None)])[0]
        if replay['fingerprint']!=r['fingerprint'] or replay['fingerprint']==ref:raise ValueError('Componente contém mudanças fora da dimensão declarada')
        opt['component_fingerprint']=r['fingerprint'];out[KINDS[kind]].append(opt)
    return out


def compose(raw,selected,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme as alternativas e revise a combinação no motor real')
    if not isinstance(selected,(tuple,list)) or not 2<=len(selected)<=3:raise ValueError('Selecione duas ou três dimensões')
    kinds=[KINDS.get(o.get('kind')) for o in selected]
    if None in kinds or len(set(kinds))!=len(kinds):raise ValueError('Escolha no máximo um componente por dimensão')
    info=bv.inspect(raw);ref=bv.fingerprint(raw)
    for opt in selected:
        if opt.get('component_fingerprint'):
            row=bm._assemble(raw,info,[(None,[opt],None)])[0]
            if row['fingerprint']!=opt['component_fingerprint']:raise ValueError('Componente alterado; gere novamente')
        elif opt['kind']=='item':
            if not any(opt==o for o in ordinary_items(raw)):raise ValueError('Opção de equipamento desconhecida')
        else:raise ValueError('Componente sem referência verificada')
    recipes=[(None,[],None)]
    for n in range(1,len(selected)+1):
        for edits in combinations(selected,n):
            label=' + '.join(KINDS[o['kind']] for o in edits)
            recipes.append((label,list(edits),None))
    rows=bm._assemble(raw,info,recipes)
    if len(rows)!=2**len(selected) or rows[0]['fingerprint']!=ref:raise ValueError('Composição contém variantes coincidentes')
    for row,(_,edits,_) in zip(rows,recipes):
        row['composition_components']=[{'dimension':KINDS[o['kind']],'target':o['target'],'source':o['source'],'label':o['label'],'fingerprint':o.get('component_fingerprint') or bm._assemble(raw,info,[(None,[o],None)])[0]['fingerprint']} for o in edits]
    return rows


def interaction_report(rows,batch):
    """Difference vs additive single-edit deltas, not proof of in-game synergy."""
    import math
    if batch.get('complete') is not True or batch.get('status')!='CLI_JSON_ONLY_NOT_SEMANTICALLY_VERIFIED':raise ValueError('Conclua o lote CLI comparável')
    if len(rows) not in (4,8) or any('composition_components' not in r for r in rows):raise ValueError('Gere uma composição primeiro')
    lookup={r['fingerprint']:r for r in batch['results']}
    if len(lookup)!=len(rows) or len(batch['results'])!=len(rows) or set(lookup)!={r['fingerprint'] for r in rows}:raise ValueError('Resultados não correspondem à composição')
    vals={}
    for row in rows:
        parts=row['composition_components'];key=frozenset(p['dimension'] for p in parts);r=lookup[row['fingerprint']]
        if len(key)!=len(parts) or key in vals or not all(isinstance(r.get(k),(int,float)) and not isinstance(r[k],bool) and math.isfinite(r[k]) and r[k]>0 for k in ('dps','ehp')):raise ValueError('Resultados inválidos')
        vals[key]=(r['dps'],r['ehp'])
    dims=set().union(*vals)
    expected={frozenset(c) for n in range(len(dims)+1) for c in combinations(sorted(dims),n)}
    if len(dims) not in (2,3) or set(vals)!=expected or not dims<=set(KINDS.values()):raise ValueError('Composição incompleta')
    base=vals[frozenset()];lines=['INTERAÇÕES — diferença observada em relação à soma dos ganhos isolados','Mesmo lote CLI, sem certificação semântica; não prova sinergia causal nem viabilidade. Valores relativos à referência.']
    for key in sorted(vals,key=lambda x:(len(x),sorted(x))):
        if len(key)<2:continue
        delta=[100*((vals[key][i]/base[i]-1)-sum(vals[frozenset([k])][i]/base[i]-1 for k in key)) for i in range(2)]
        if not all(math.isfinite(x) for x in delta):raise ValueError('Diferença numérica fora do limite')
        lines.append(f"{' + '.join(sorted(key))} | DPS {delta[0]:+.2f} p.p. | EHP {delta[1]:+.2f} p.p.")
    return '\n'.join(lines)
