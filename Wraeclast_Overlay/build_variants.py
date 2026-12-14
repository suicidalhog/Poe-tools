"""Experimental PoB set recombination. No invented gem IDs, stats or eligibility."""
import itertools,json,hashlib,math,re,zipfile,zlib,xml.etree.ElementTree as ET
import intelligence as bi
from engine import pob_xml,pob_load,active_set,MAX_XML
import build_roulette as br

MAX_VARIANTS=12
MAX_BYTES=12*1024*1024
DIMENSIONS=(('Items','ItemSet','activeItemSet'),('Skills','SkillSet','activeSkillSet'))

def _root(raw):
    root=ET.fromstring(pob_xml(raw))
    if root.tag!='PathOfBuilding' or root.find('Build') is None:raise ValueError('PoB inválido')
    return root

def _sets(root,dim):
    parent=root.find(dim[0]);chosen=active_set(parent,dim[1],dim[2])
    if chosen is None:raise ValueError('Conjunto ativo ausente ou ambíguo: '+dim[0])
    sets=parent.findall(dim[1]);ids=[s.get('id') for s in sets]
    if not sets:return [{'id':None,'title':'Conjunto direto (fixo)','active':True}]
    if len(sets)>40 or any(not i or len(i)>80 for i in ids) or len(ids)!=len(set(ids)):raise ValueError('IDs de conjuntos inválidos ou excessivos')
    return [{'id':s.get('id'),'title':(s.get('title') or 'Conjunto '+s.get('id'))[:100],'active':s is chosen} for s in sets]

def _trees(root,patch):
    parent=root.find('Tree');specs=parent.findall('Spec') if parent is not None else []
    if not 1<=len(specs)<=40:raise ValueError('Árvores ausentes ou excessivas')
    active=parent.get('activeSpec')
    pos=1 if active is None and len(specs)==1 else int(active) if active and re.fullmatch(r'[1-9][0-9]{0,3}',active) else 0
    if not 1<=pos<=len(specs):raise ValueError('Árvore ativa ambígua')
    original=specs[pos-1];out=[]
    for i,s in enumerate(specs,1):
        # activeSpec is a position. Do not reinterpret a conflicting legacy ID.
        matches=[x for x in specs if x.get('id')==str(i)]
        if matches and (len(matches)!=1 or matches[0] is not s):continue
        if s.get('treeVersion')!=patch:continue
        # Do not switch to another class/ascendancy, even if Build metadata is unchanged.
        if any(s.get(k)!=original.get(k) for k in ('classId','ascendClassId','secondaryAscendClassId','className','ascendClassName')):continue
        out.append({'id':str(i),'title':(s.get('title') or 'Árvore '+str(i))[:100],'active':i==pos})
    if not any(x['active'] for x in out):raise ValueError('Árvore ativa não confirmada')
    return out


def inspect(raw):
    root=_root(raw);s=bi.snapshot(raw)
    if not s['patch'] or not s['config'] or s['class'] in ('','?'):raise ValueError('PoB deve ter classe, patch da árvore e Config identificáveis')
    return {'hash':s['hash'],'patch':s['patch'],'items':_sets(root,DIMENSIONS[0]),'skills':_sets(root,DIMENSIONS[1]),'trees':_trees(root,s['patch'])}

def _strip(root):
    b=root.find('Build')
    for child in list(b):
        if child.tag in ('PlayerStat','MinionStat'):b.remove(child)
    return root

def fingerprint(raw):
    """Strict fingerprint except saved metric elements and XML indentation."""
    root=_strip(_root(raw))
    for e in root.iter():
        if e.text is not None and not e.text.strip():e.text=None
        if e.tail is not None and not e.tail.strip():e.tail=None
    return hashlib.sha256(ET.canonicalize(ET.tostring(root,encoding='unicode')).encode()).hexdigest()

def _validate_selected(root):
    items=root.find('Items');chosen=active_set(items,'ItemSet','activeItemSet')
    ids=[i.get('id') for i in items.findall('Item')]
    if any(not x for x in ids) or len(ids)!=len(set(ids)):raise ValueError('IDs de equipamentos ausentes/duplicados')
    names=[s.get('name') for s in chosen.findall('Slot')]
    if any(not n for n in names) or len(names)!=len(set(names)):raise ValueError('Slots ausentes/duplicados')
    if any(s.get('itemId') not in (*ids,None,'','0') for s in chosen.findall('Slot')):raise ValueError('Slot aponta para item inexistente')
    skills=active_set(root.find('Skills'),'SkillSet','activeSkillSet')
    if not any(g.get('enabled','true')!='false' and (g.get('nameSpec') or g.get('skillId') or g.get('gemId')) for s in skills.findall('Skill') if s.get('enabled','true')!='false' for g in s.findall('Gem')):raise ValueError('Conjunto sem gemas ativas identificáveis')

def generate(raw,item_ids,skill_ids,confirmed=False,*,tree_ids=None):
    if confirmed is not True:raise ValueError('Confirme que os conjuntos são candidatos do mesmo personagem/patch; revise requisitos no PoB')
    info=inspect(raw);selected=[]
    if tree_ids is None:tree_ids=[v['id'] for v in info['trees'] if v['active']]
    for ids,k in ((item_ids,'items'),(skill_ids,'skills'),(tree_ids,'trees')):
        if not isinstance(ids,(list,tuple)) or not ids or len(ids)>40 or any(i is not None and not isinstance(i,str) for i in ids):raise ValueError('Seleção inválida')
        lookup={x['id']:x for x in info[k]}
        if len(ids)!=len(set(ids)) or any(i not in lookup for i in ids):raise ValueError('Conjunto desconhecido ou duplicado')
        selected.append([lookup[i] for i in ids])
    if math.prod(map(len,selected))>MAX_VARIANTS:raise ValueError('Selecione até 12 combinações; reduza os conjuntos')
    rows=[];total=0;original=fingerprint(raw)
    for a,b,c in itertools.product(*selected):
        if a['active'] and b['active'] and c['active']:continue
        root=_root(raw)
        for dim,value in zip(DIMENSIONS,(a,b)):
            if value['id'] is not None:root.find(dim[0]).set(dim[2],value['id'])
        if not c['active']:root.find('Tree').set('activeSpec',c['id'])
        _validate_selected(root)
        text=ET.tostring(_strip(root),encoding='unicode');total+=len(text.encode())
        if total>MAX_BYTES or len(text)>MAX_XML:raise ValueError('Lote XML excessivo')
        h=fingerprint(text)
        if h==original or any(r['fingerprint']==h for r in rows):continue
        snap=bi.snapshot(text)
        rows.append({'name':('Experimental: '+a['title'][:35]+' / '+b['title'][:35]+' / '+c['title'][:30])[:120],'raw_pob':text,'hash':snap['hash'],'fingerprint':h,'base_hash':info['hash'],'patch':info['patch'],'item_set':a['id'],'skill_set':b['id'],'tree_spec':c['id'],'status':'EXPERIMENTAL_UNVALIDATED'})
    if not rows:raise ValueError('Nenhuma variante diferente da build ativa')
    return rows

def library(profiles,game,league,rows):
    rows=[r for r in rows if not r.get('is_baseline')]
    additions,errors=br.import_library(profiles,game,league,[(r['name'],r['raw_pob']) for r in rows])
    if errors:raise ValueError('Não foi possível preparar a biblioteca: '+errors[0][1])
    lookup={r['hash']:r for r in rows}
    for p in additions.values():
        r=lookup[bi.snapshot(p['raw_pob'])['hash']]
        p['experimental_origin']={k:r[k] for k in ('hash','base_hash','fingerprint','patch','item_set','skill_set','tree_spec','status')}
        if 'mix_edits' in r:p['experimental_origin']['mix_edits']=r['mix_edits']
        if 'template_name' in r:p['experimental_origin']['template_name']=r['template_name']
        if 'composition_components' in r:p['experimental_origin']['composition_components']=r['composition_components']
    return additions

def export_batch(path,game,league,rows):
    if not rows or len(rows)>MAX_VARIANTS:raise ValueError('Lote inválido')
    manifest={'schema_version':1,'game':game,'league':league,'status':'EXPERIMENTAL_UNVALIDATED','candidates':[]}
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for i,r in enumerate(rows,1):
            name=f'candidate_{i:02d}.xml';z.writestr(name,r['raw_pob']);manifest['candidates'].append(dict({k:v for k,v in r.items() if k!='raw_pob'},file=name))
        z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))

def compare_returned(rows,raws,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme recálculo no mesmo motor/cenário; o arquivo não prova a execução')
    if len(raws)>MAX_VARIANTS:raise ValueError('Máximo de 12 resultados')
    lookup={r['fingerprint']:r for r in rows};found={};rejected=[];conflicts=set()
    for i,raw in enumerate(raws,1):
        try:
            h=fingerprint(raw);r=lookup.get(h)
            if not r:raise ValueError('Estrutura diferente do candidato; não compare automaticamente')
            s=bi.snapshot(raw)['stats'];d=s.get('FullDPS');e=s.get('TotalEHP')
            if d is None or e is None or not all(math.isfinite(x) and x>0 for x in (d,e)):raise ValueError('DPS/EHP positivo não identificado')
            if h in found and (found[h]['dps'],found[h]['ehp'])!=(d,e):conflicts.add(h)
            found[h]={'name':r['name'],'dps':d,'ehp':e,'fingerprint':h}
        except (ValueError,ET.ParseError,TypeError,OverflowError,zlib.error) as exc:rejected.append(f'{i}: {exc}')
    for h in conflicts:found.pop(h,None);rejected.append('Métricas divergentes para '+h[:12])
    result=list(found.values())
    for a in result:a['pareto']=not any(b['dps']>=a['dps'] and b['ehp']>=a['ehp'] and (b['dps']>a['dps'] or b['ehp']>a['ehp']) for b in result)
    return {'results':result,'rejected':rejected,'pending':len(rows)-len(result),'status':'USER_CONFIRMED_SAVED_METRICS_NOT_ENGINE_VERIFIED'}
