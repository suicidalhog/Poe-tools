"""Versioned, explicit requirement rows and CLI field imports. No inferred game rules."""
import copy, hashlib, re, time, xml.etree.ElementTree as ET
import build_requirements as rq
import build_variants as bv
import intelligence as bi
from engine import active_set
from builder_utilities import integer

# Only remove level from the exact gem identity, retaining quality, variant, IDs,
# flags and other fields. Require explicit gemId and level; never match by name.
def gem_keys(raw):
    root=bv._root(raw);bv.inspect(raw);bv._validate_selected(root)
    skills=active_set(root.find('Skills'),'SkillSet','activeSkillSet');out={}
    for i,g in enumerate(skills.findall('Skill'),1):
        if g.get('enabled','true')=='false':continue
        for j,node in enumerate(g.findall('Gem'),1):
            if node.get('enabled','true')=='false':continue
            level=node.get('level','');ident=node.get('gemId','')
            if not ident or not re.fullmatch(r'[1-9][0-9]{0,2}',level):continue
            n=copy.deepcopy(node);n.tail=None;del n.attrib['level']
            key='gemfamily:'+hashlib.sha256(ET.canonicalize(ET.tostring(n,encoding='unicode')).encode()).hexdigest()
            out[f'gem:{i}:{j}']=(key,level)
    return out


def catalog_draft(raw,game):
    rows,_=rq.components(raw);gems={}
    for slot,(key,level) in gem_keys(raw).items():
        gems.setdefault(key,{'label':rows[slot]['label'],'levels':{}})['levels'][level]=dict.fromkeys(rq.ATTR)
    return {'schema_version':2,'game':game,'patch':bv.inspect(raw)['patch'],'source':'PREENCHER FONTE E VERSÃO','gem_levels':gems}


def merge(raw,doc,catalog,game,league,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme origem autorizada e requisitos exatos.')
    rq.audit(raw,doc,game,league,True)
    if not isinstance(catalog,dict) or set(catalog)!={'schema_version','game','patch','source','gem_levels'} or type(catalog['schema_version']) is not int or catalog['schema_version']!=2 or (catalog['game'],catalog['patch'])!=(game,bv.inspect(raw)['patch']):raise ValueError('Catálogo de níveis incompatível')
    source=catalog['source'];records=catalog['gem_levels']
    if not isinstance(source,str) or not source.strip() or len(source)>200 or source=='PREENCHER FONTE E VERSÃO' or not isinstance(records,dict) or len(records)>5000:raise ValueError('Fonte ou catálogo inválido')
    count=0
    for key,entry in records.items():
        if not isinstance(key,str) or not re.fullmatch(r'gemfamily:[0-9a-f]{64}',key) or not isinstance(entry,dict) or set(entry)!={'label','levels'} or not isinstance(entry['label'],str) or len(entry['label'])>120 or not isinstance(entry['levels'],dict):raise ValueError('Registro inválido')
        for lev,vals in entry['levels'].items():
            count+=1
            if count>20000 or not isinstance(lev,str) or not re.fullmatch(r'[1-9][0-9]{0,2}',lev) or not isinstance(vals,dict) or set(vals)!=set(rq.ATTR):raise ValueError('Nível ou requisitos inválidos')
            for v in vals.values():
                if v is not None:integer(v)
    out=copy.deepcopy(doc);matched=filled=0
    for slot,(key,lev) in gem_keys(raw).items():
        vals=records.get(key,{}).get('levels',{}).get(lev)
        if vals is None:continue
        matched+=1
        for a,v in vals.items():
            if v is None:continue
            old=out['requirements'][slot][a]
            if old is not None and old!=v:raise ValueError(f'Conflito: {slot} / {a}')
            if old is None:out['requirements'][slot][a]=v;filled+=1
    rq.audit(raw,out,game,league,True)
    return out,dict(matched=matched,filled=filled,source=source,patch=catalog['patch'])


def merge_any(raw,doc,catalog,game,league,confirmed=False):
    if isinstance(catalog,dict) and catalog.get('schema_version')==4:
        import poe2_gem_source
        return poe2_gem_source.merge(raw,doc,catalog,game,league,confirmed)
    if isinstance(catalog,dict) and catalog.get('schema_version')==3:
        import gem_source
        return gem_source.merge(raw,doc,catalog,game,league,confirmed)
    if isinstance(catalog,dict) and catalog.get('schema_version')==2:return merge(raw,doc,catalog,game,league,confirmed)
    return rq.merge_catalog(raw,doc,catalog,game,league,confirmed)


def merge_cli(raw,doc,game,league,stats,confirmed=False):
    # Capacity is NOT inferred from a general Mana/Life/Spirit metric. No
    # reservations inferred from totals; only explicit integer attributes.
    if confirmed is not True:raise ValueError('Confirme semântica dos atributos finais retornados pela CLI.')
    rq.audit(raw,doc,game,league,True)
    if not isinstance(stats,dict):raise ValueError('Resposta CLI inválida')
    out=copy.deepcopy(doc);filled=0
    for a in ('Str','Dex','Int'):
        if a not in stats:continue
        v=stats[a]
        if type(v) is float and v.is_integer():v=int(v)
        v=integer(v);old=out['attributes'][a]
        if old is not None and old!=v:raise ValueError('Conflito com atributo declarado: '+a)
        if old is None:out['attributes'][a]=v;filled+=1
    rq.audit(raw,out,game,league,True)
    return out,filled


def batch_rows(raw,rows,batch,game,now=None):
    import build_upgrade as bu
    ref=bu._cohort(raw,rows);now=time.time() if now is None else now
    if not isinstance(batch,dict) or batch.get('status')!='CLI_JSON_ONLY_NOT_SEMANTICALLY_VERIFIED' or batch.get('game')!=game or batch.get('complete') is not True or not 0<=now-batch.get('at',-1)<=3600:raise ValueError('Lote CLI incompleto, expirado ou incompatível')
    results=batch.get('results',[]);ids={r['fingerprint'] for r in rows}
    if len(results)!=len(ids) or {r['fingerprint'] for r in results}!=ids:raise ValueError('Resultados não correspondem ao lote')
    return ref,{r['fingerprint']:r for r in results}


def merge_batch(raw,rows,doc,batch,game,league,confirmed=False,now=None):
    import build_upgrade as bu
    if confirmed is not True:raise ValueError('Confirme semântica dos atributos CLI.')
    ref,results=batch_rows(raw,rows,batch,game,now)
    bu.compare(raw,rows,doc,game,league,0,'Scenario',True)
    out=copy.deepcopy(doc);filled=0
    for r in rows:
        h=r['fingerprint'];d=out['baseline'] if h==ref else out['candidates'][h]
        merged,n=merge_cli(r['raw_pob'],d,game,league,results[h].get('stats',{}),True);filled+=n
        if h==ref:out['baseline']=merged
        else:out['candidates'][h]=merged
    return out,filled


def rank(raw,rows,doc,batch,costs,game,league,unit,budget,confirmed=False,now=None):
    import build_upgrade as bu
    import lootcraft as lc
    if confirmed is not True:raise ValueError('Confirme requisitos, cenário CLI e custos totais comparáveis.')
    ref,results=batch_rows(raw,rows,batch,game,now)
    bu.compare(raw,rows,doc,game,league,budget,unit,True)
    if not isinstance(costs,dict) or set(costs)!=set(results):raise ValueError('Informe todos os custos totais; null = desconhecido')
    budget=lc.number(budget);out=[]
    for row in rows:
        h=row['fingerprint'];d=doc['baseline'] if h==ref else doc['candidates'][h];a=rq.audit(row['raw_pob'],d,game,league,True);r=results[h]
        merge_cli(row['raw_pob'],d,game,league,r.get('stats',{}),True)  # reject conflicting declared attributes
        c=None if costs[h] is None else lc.number(costs[h]);dps=lc.number(r['dps'],0.000001,1e18);ehp=lc.number(r['ehp'],0.000001,1e18)
        state='elegível' if a['status']=='DECLARED_CHECKS_PASS' and not any(v['unknown'] for v in a['dimensions'].values()) and c is not None and c<=budget else 'sem ranking: déficit, requisito desconhecido, preço ausente ou fora do teto'
        out.append(dict(name=row['name'],fingerprint=h,dps=dps,ehp=ehp,cost=c,state=state,pareto=None))
    eligible=[r for r in out if r['state']=='elegível']
    for r in eligible:r['pareto']=not any(o['cost']<=r['cost'] and o['dps']>=r['dps'] and o['ehp']>=r['ehp'] and (o['cost']<r['cost'] or o['dps']>r['dps'] or o['ehp']>r['ehp']) for o in eligible)
    return {'rows':out,'unit':unit,'budget':budget}


def report(result):
    return '\n'.join(['RANKING CONJUNTO — custos totais manuais, requisitos declarados e CLI não certificada',f"Teto {result['budget']:g} {result['unit']}",*[f"{r['name']} | DPS {r['dps']:g} | EHP {r['ehp']:g} | custo {r['cost'] if r['cost'] is not None else 'N/D'} | "+('Pareto' if r['pareto'] is True else 'Dominada' if r['pareto'] is False else r['state']) for r in result['rows']], 'Ranking somente entre candidatos com todos os limites declarados atendidos e custos conhecidos dentro do teto. Não prova equipabilidade, sinergia ou preço real.'])
