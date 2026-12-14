"""Scope-bound checklist of declared final requirements and resources.
Never infers character attributes, equipment eligibility or final reservations.
"""
import time,re,copy,hashlib,xml.etree.ElementTree as ET
import build_variants as bv
from engine import active_set,item_label
from builder_utilities import integer

ATTR=('Level','Str','Dex','Int')
RES={'PoE 1':('Mana','Life'),'PoE 2':('Mana','Life','Spirit')}


def _num(v):return None if v is None else integer(v)


def _hint(raw):
    # Only recognize an explicit English Requirements block. Values are hints,
    # never prefilled as verified inputs. Unknown lines invalidate the hint.
    lines=raw.splitlines();starts=[i for i,s in enumerate(lines) if s.strip()=='Requirements:']
    if len(starts)!=1:return None
    result={}
    for s in lines[starts[0]+1:]:
        if s.strip()=='--------':break
        m=re.fullmatch(r'(Level|Str|Dex|Int): ([0-9]{1,6})',s.strip())
        if not m or m[1] in result:return None
        result[m[1]]=int(m[2])
    return result or None


def components(raw):
    root=bv._root(raw);bv.inspect(raw);bv._validate_selected(root)
    ip=root.find('Items');items={i.get('id'):i.text or '' for i in ip.findall('Item')};selected=active_set(ip,'ItemSet','activeItemSet');sp=active_set(root.find('Skills'),'SkillSet','activeSkillSet')
    rows={};groups={}
    for slot in selected.findall('Slot'):
        if slot.get('itemId') in items:
            text=items[slot.get('itemId')];rows['item:'+slot.get('name')]={'label':item_label(text)[:120],'hint':_hint(text),'identity':'item:'+hashlib.sha256(text.encode()).hexdigest()}
    for i,group in enumerate(sp.findall('Skill'),1):
        if group.get('enabled','true')=='false':continue
        names=[]
        for j,g in enumerate(group.findall('Gem'),1):
            if g.get('enabled','true')=='false':continue
            label=g.get('nameSpec') or g.get('skillId') or g.get('gemId') or 'Gema não identificada';names.append(label[:60]);node=copy.deepcopy(g);node.tail=None;rows[f'gem:{i}:{j}']={'label':label[:120],'hint':None,'identity':'gem:'+hashlib.sha256(ET.canonicalize(ET.tostring(node,encoding='unicode')).encode()).hexdigest()}
        if names:groups[str(i)]=' + '.join(names)[:120]
    if len(rows)>160 or len(groups)>40:raise ValueError('Checklist excede 160 componentes ou 40 grupos')
    return rows,groups


def draft(raw,game,league):
    if game not in RES or not isinstance(league,str) or not league.strip():raise ValueError('Escopo inválido')
    rows,groups=components(raw)
    return {'schema_version':1,'game':game,'league':league,'fingerprint':bv.fingerprint(raw),'attributes':dict.fromkeys(ATTR),'requirements':{k:dict.fromkeys(ATTR) for k in rows},'resources':{r:{'capacity':None,'minimum_free':None,'groups':dict.fromkeys(groups)} for r in RES[game]}}


def audit(raw,doc,game,league,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme dados finais do cenário, incluindo grupos completos; zero é ausência confirmada, null é desconhecido.')
    expected=draft(raw,game,league);rows,groups=components(raw)
    if not isinstance(doc,dict) or set(doc)!=set(expected) or type(doc['schema_version']) is not int or any(doc[k]!=expected[k] for k in ('schema_version','game','league','fingerprint')):raise ValueError('Checklist de outro cenário, build ou formato')
    def exact(v,keys):
        if not isinstance(v,dict) or set(v)!=set(keys):raise ValueError('Campos ausentes ou extras; use o rascunho completo')
    exact(doc['attributes'],ATTR);values={k:_num(v) for k,v in doc['attributes'].items()};exact(doc['requirements'],rows);exact(doc['resources'],RES[game]);checks=[];dimensions={k:{'gap':0,'unknown':0,'target':None} for k in (*ATTR,*RES[game])}
    for key,entry in rows.items():
        req=doc['requirements'][key];exact(req,ATTR)
        for a in ATTR:
            n=_num(req[a]);v=values[a]
            # Explicit item text hints cannot be silently overridden to a smaller requirement.
            hint=(entry['hint'] or {}).get(a)
            if hint is not None and n is not None and n<hint:raise ValueError(f'{key}: {a} informado abaixo do requisito explícito do texto')
            gap=None if n is None or (v is None and n>0) else max(0,n-(v or 0))
            checks.append((key+' '+entry['label']+' / '+a,gap))
            d=dimensions[a]
            if n is not None:d['target']=max(d['target'] or 0,n)
            if gap is None:d['unknown']+=1
            else:d['gap']=max(d['gap'],gap)
    for resource,r in doc['resources'].items():
        exact(r,('capacity','minimum_free','groups'));exact(r['groups'],groups)
        cap=_num(r['capacity']);free=_num(r['minimum_free']);costs=[_num(v) for v in r['groups'].values()]
        # A known subtotal can already prove a deficit even with other groups unknown.
        known=sum(n for n in costs if n is not None)
        gap=None if cap is None or free is None else max(0,known+free-cap)
        if gap==0 and None in costs:gap=None
        checks.append((resource+' / reserva final declarada',gap))
        d=dimensions[resource];d['target']=known+free if free is not None else None;d['gap']=gap or 0;d['unknown']=int(gap is None or None in costs or cap is None or free is None)
    deficits=[(k,g) for k,g in checks if g is not None and g>0];unknown=[k for k,g in checks if g is None]
    return {'status':'DEFICITS' if deficits else 'UNKNOWN' if unknown else 'DECLARED_CHECKS_PASS','deficits':deficits,'unknown':unknown,'checked':len(checks),'dimensions':dimensions,'fingerprint':expected['fingerprint']}


def report(result):
    lines=['REQUISITOS E RECURSOS — cenário declarado, não validação do jogo',f"{result['checked']} verificações | {len(result['deficits'])} déficits | {len(result['unknown'])} desconhecidas"]
    lines.extend(f'{k}: falta {v}' for k,v in result['deficits'])
    lines.extend(k+': desconhecido' for k in result['unknown'])
    if result['status']=='DECLARED_CHECKS_PASS':lines.append('Todos os limites DECLARADOS atendidos; não comprova equipabilidade, sockets, sinergias, custo de uso ou DPS.')
    lines.append('Atributos finais informados podem incluir bônus do próprio item. Valide dependências circulares, passivas, armas, gemas, links e reservas efetivas no motor real.')
    return '\n'.join(lines)


def merge_item_hints(raw,doc,game,league,confirmed=False):
    """Fill only explicitly recognized item-text requirement fields, never zero-fill.
    Text can be incomplete or conditional; operator must confirm the scenario.
    """
    if confirmed is not True:raise ValueError('Confirme que os requisitos explícitos do texto valem para o cenário.')
    audit(raw,doc,game,league,True);rows,_=components(raw);out=copy.deepcopy(doc);filled=matched=0
    for slot,row in rows.items():
        hint=row['hint']
        if not slot.startswith('item:') or not hint:continue
        matched+=1
        for a,v in hint.items():
            v=integer(v);old=out['requirements'][slot][a]
            if old is not None and old!=v:raise ValueError(f'Conflito entre texto e cenário: {slot} / {a}')
            if old is None:out['requirements'][slot][a]=v;filled+=1
    audit(raw,out,game,league,True)
    return out,dict(matched=matched,filled=filled)


def catalog_draft(raw,game):
    if game not in RES:raise ValueError('Jogo inválido')
    rows,_=components(raw)
    return {'schema_version':1,'game':game,'patch':bv.inspect(raw)['patch'],'source':'PREENCHER FONTE E VERSÃO','records':{r['identity']:{'label':r['label'],'requirements':dict.fromkeys(ATTR)} for r in rows.values()}}


def merge_catalog(raw,doc,catalog,game,league,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme origem autorizada e requisitos do catálogo.')
    audit(raw,doc,game,league,True)
    if not isinstance(catalog,dict) or set(catalog)!={'schema_version','game','patch','source','records'} or type(catalog['schema_version']) is not int or catalog['schema_version']!=1 or (catalog['game'],catalog['patch'])!=(game,bv.inspect(raw)['patch']):raise ValueError('Catálogo incompatível com jogo, patch ou schema')
    source=catalog['source'];records=catalog['records']
    if not isinstance(source,str) or not source.strip() or len(source)>200 or source=='PREENCHER FONTE E VERSÃO' or not isinstance(records,dict) or len(records)>5000:raise ValueError('Fonte ou catálogo inválido')
    for key,entry in records.items():
        if not isinstance(key,str) or not re.fullmatch(r'(item|gem):[0-9a-f]{64}',key) or not isinstance(entry,dict) or set(entry)!={'label','requirements'} or not isinstance(entry['label'],str) or len(entry['label'])>120 or not isinstance(entry['requirements'],dict) or set(entry['requirements'])!=set(ATTR):raise ValueError('Registro de requisito inválido')
        for v in entry['requirements'].values():_num(v)
    merged=copy.deepcopy(doc);rows,_=components(raw);filled=0;matched=0
    for slot,entry in rows.items():
        found=records.get(entry['identity'])
        if found is None:continue
        matched+=1
        for a,n in found['requirements'].items():
            if n is None:continue
            old=merged['requirements'][slot][a]
            if old is not None and old!=n:raise ValueError(f'Conflito entre cenário e catálogo: {slot} / {a}; revise antes de importar')
            if old is None:merged['requirements'][slot][a]=n;filled+=1
    audit(raw,merged,game,league,True)
    return merged,{'matched':matched,'filled':filled,'source':source,'patch':catalog['patch']}


def record(profile,raw,doc,confirmed=False,now=None):
    import json
    game,league,_=json.loads(profile);result=audit(raw,doc,game,league,confirmed)
    return {'profile':profile,'fingerprint':result['fingerprint'],'at':time.time() if now is None else now,'document':copy.deepcopy(doc)}


def current(value,profile,raw,now=None):
    import json
    if not value or not raw or value.get('profile')!=profile:return None
    try:
        age=(time.time() if now is None else now)-value['at'];game,league,_=json.loads(profile)
        if not 0<=age<=3600 or bv.fingerprint(raw)!=value['fingerprint']:return None
        return audit(raw,value['document'],game,league,True)
    except (ValueError,TypeError,KeyError):return None
