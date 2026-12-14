"""Normalize authorized RePoE PoE1 gems.json to a compact requirements catalog.
Only explicit requirements; no derived formulas, names, or inferred zeroes.
"""
import argparse, hashlib, json, re, copy
from pathlib import Path
import build_variants as bv
import build_requirements as rq
from engine import active_set
from tree_source import canonical, read
from builder_utilities import integer

SOURCE='RePoE PoE1 gems.json'
LIMIT=2*1024*1024
MAX_RECORDS=5000
MAX_LEVELS=20000
HEX=re.compile(r'[0-9a-f]{64}\Z')
PATCH=re.compile(r'[0-9]+_[0-9]+(?:_[0-9]+)?\Z')
LEVEL=re.compile(r'[1-9][0-9]{0,2}\Z')


def ident(s):
    return isinstance(s,str) and 0<len(s)<=240 and all(32<=ord(c)<127 for c in s)


def _requirements(static,level):
    # Documented recursive merge of scalar fields; reject conflicts rather than
    # guessing which source wins. Absent fields remain unknown.
    def scalar(a,b):
        if a is not None and b is not None and a!=b:raise ValueError('Valores estático e por nível conflitantes')
        v=b if b is not None else a
        return None if v is None else integer(v,100000)
    def stats(d):
        s=d.get('stat_requirements',{})
        if not isinstance(s,dict) or set(s)-{'str','dex','int'}:raise ValueError('Formato de atributos não reconhecido')
        return s
    a,b=stats(static),stats(level)
    return {'Level':scalar(static.get('required_level'),level.get('required_level')),**{k.title():scalar(a.get(k),b.get(k)) for k in ('str','dex','int')}}


def normalize(data,patch,revision,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme origem autorizada e correspondência da revisão com o patch PoB')
    if not isinstance(patch,str) or not PATCH.fullmatch(patch) or not ident(revision) or len(revision)>80:raise ValueError('Patch ou revisão declarada inválida')
    if not isinstance(data,dict) or not data or len(data)>MAX_RECORDS:raise ValueError('gems.json inválido ou excessivo')
    rows={};ambiguous=set();skipped=0;count=0
    # Exclude ambiguous item IDs even if only one of the records is usable.
    seen=set()
    for effect,row in data.items():
        if not isinstance(row,dict) or not ident(effect):raise ValueError('Registro de efeito inválido')
        base=row.get('base_item')
        if not isinstance(base,dict) or not ident(base.get('id')):skipped+=1;continue
        gem=base['id']
        if gem in seen:ambiguous.add(gem)
        seen.add(gem)
        if base.get('release_state')!='released' or row.get('secondary_granted_effect') or type(row.get('is_support')) is not bool:skipped+=1;continue
        static=row.get('static');levels=row.get('per_level')
        if not isinstance(static,dict) or not isinstance(levels,dict) or not levels:skipped+=1;continue
        parsed={}
        for lev,values in levels.items():
            count+=1
            if count>MAX_LEVELS:raise ValueError('Limite de níveis excedido')
            if not isinstance(lev,str) or not LEVEL.fullmatch(lev) or not isinstance(values,dict):raise ValueError('Registro de nível inválido')
            req=_requirements(static,values)
            if any(v is not None for v in req.values()):parsed[lev]=req
        if parsed:rows[gem]={'effect':effect,'levels':parsed}
        else:skipped+=1
    for gem in ambiguous:rows.pop(gem,None)
    if not rows:raise ValueError('Nenhuma gema simples reconhecida; schema não suportado')
    doc={'schema_version':3,'game':'PoE 1','patch':patch,'source':SOURCE+' '+revision,'input_sha256':hashlib.sha256(canonical(data)).hexdigest(),'records':rows}
    doc['records_sha256']=hashlib.sha256(canonical(rows,LIMIT)).hexdigest()
    validate(doc,patch)
    canonical(doc,LIMIT)
    return doc,{'gems':len(rows),'ambiguous':len(ambiguous),'skipped_records':skipped}


def validate(doc,patch):
    if not isinstance(doc,dict) or set(doc)!={'schema_version','game','patch','source','input_sha256','records','records_sha256'} or type(doc['schema_version']) is not int or doc['schema_version']!=3 or doc['game']!='PoE 1' or doc['patch']!=patch:raise ValueError('Catálogo RePoE incompatível com jogo/patch/schema')
    if not isinstance(patch,str) or not PATCH.fullmatch(patch) or not ident(doc['source']) or not doc['source'].startswith(SOURCE+' '):raise ValueError('Origem inválida')
    for k in ('input_sha256','records_sha256'):
        if not isinstance(doc[k],str) or not HEX.fullmatch(doc[k]):raise ValueError('Hash inválido')
    rows=doc['records']
    if not isinstance(rows,dict) or not 1<=len(rows)<=MAX_RECORDS or hashlib.sha256(canonical(rows,LIMIT)).hexdigest()!=doc['records_sha256']:raise ValueError('Catálogo divergente ou excessivo')
    count=0
    for gem,row in rows.items():
        if not ident(gem) or not isinstance(row,dict) or set(row)!={'effect','levels'} or not ident(row['effect']) or not isinstance(row['levels'],dict) or not row['levels']:raise ValueError('Gema inválida')
        for lev,req in row['levels'].items():
            count+=1
            if count>MAX_LEVELS or not isinstance(lev,str) or not LEVEL.fullmatch(lev) or not isinstance(req,dict) or set(req)!=set(rq.ATTR):raise ValueError('Nível inválido')
            for v in req.values():
                if v is not None:integer(v,100000)
    return rows


def merge(raw,doc,catalog,game,league,confirmed=False):
    if confirmed is not True or game!='PoE 1':raise ValueError('Confirme origem, patch e IDs; adaptador apenas PoE 1')
    rq.audit(raw,doc,game,league,True)
    rows=validate(catalog,bv.inspect(raw)['patch']);root=bv._root(raw);skills=active_set(root.find('Skills'),'SkillSet','activeSkillSet');out=copy.deepcopy(doc);filled=matched=0
    for i,group in enumerate(skills.findall('Skill'),1):
        if group.get('enabled','true')=='false':continue
        for j,g in enumerate(group.findall('Gem'),1):
            if g.get('enabled','true')=='false':continue
            # No name fallback or implicit variant selection. Only exact item and
            # effect IDs, and ordinary quality (zero); unknown stays unknown.
            row=rows.get(g.get('gemId'))
            if not row or g.get('skillId')!=row['effect'] or g.get('quality')!='0' or g.get('qualityId','Default')!='Default' or list(g):continue
            vals=row['levels'].get(g.get('level'))
            if vals is None:continue
            matched+=1;slot=f'gem:{i}:{j}'
            for a,v in vals.items():
                if v is None:continue
                old=out['requirements'][slot][a]
                if old is not None and old!=v:raise ValueError(f'Conflito: {slot} / {a}')
                if old is None:out['requirements'][slot][a]=v;filled+=1
    rq.audit(raw,out,game,league,True)
    return out,dict(matched=matched,filled=filled,source=catalog['source']+' '+catalog['records_sha256'][:12],patch=catalog['patch'])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--local',type=Path,required=True);p.add_argument('--patch',required=True);p.add_argument('--revision',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--confirm',action='store_true');a=p.parse_args()
    try:
        doc,meta=normalize(read(a.local,24*1024*1024),a.patch,a.revision,a.confirm)
        with a.out.open('xb') as f:f.write(canonical(doc,LIMIT))
        print(json.dumps(meta));return 0
    except Exception as exc:p.exit(1,'Falha: '+type(exc).__name__+'; '+str(exc)+'\n')

if __name__=='__main__':raise SystemExit(main())
