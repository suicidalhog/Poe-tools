"""Native roulette: choose actual local PoB snapshots, or unvalidated inspiration."""
import json, random
import intelligence as bi
from engine import pob_load, MAX_XML
from lootcraft import number

# Playful ideas, not current meta claims, league starters or validated builds.
IDEAS={
 'PoE 1': [('Marauder','Juggernaut','Melee / Slam'),('Duelist','Slayer','Cyclone'),('Ranger','Deadeye','Bow / projectiles'),('Witch','Necromancer','Minions'),('Shadow','Saboteur','Traps / mines'),('Templar','Hierophant','Totems'),('Scion','Ascendant','Hybrid spell')],
 'PoE 2': [('Warrior','Titan','Melee / Slam'),('Ranger','Deadeye','Bow / projectiles'),('Witch','Infernalist','Minions'),('Sorceress','Stormweaver','Elemental spells'),('Mercenary','Gemling Legionnaire','Grenades'),('Monk','Invoker','Elemental melee')]}

def candidates(profiles, game, league, clazz='', asc='', patch='', budget='', excluded=()):
    if game not in IDEAS or not league.strip(): raise ValueError('Selecione jogo e liga')
    if len(profiles)>500: raise ValueError('Limite de 500 perfis por análise')
    cap=number(budget) if str(budget).strip() else None
    rows=[]; seen=set(excluded)
    for key,p in sorted(profiles.items()):
        try:
            g,l,name=json.loads(key)
            if (g,l)!=(game,league):continue
            raw=p['raw_pob']; s=bi.snapshot(raw)
            if s['hash'] in seen or s['class'] in ('','?'):continue
            if clazz.strip() and s['class'].casefold()!=clazz.strip().casefold():continue
            if asc.strip() and s['asc'].casefold()!=asc.strip().casefold():continue
            if patch.strip() and s['patch']!=patch.strip():continue
            cost=p.get('planner_cost');value=None
            if isinstance(cost,dict) and cost.get('hash')==s['hash'] and cost.get('unit')=='Divine':
                try:value=number(cost['value'],0.000001)
                except (ValueError,KeyError):pass
            rows.append(dict(kind='snapshot',id=s['hash'],key=key,name=name,clazz=s['class'],asc=s['asc'],patch=s['patch'],cost=value,stats=s['stats']))
        except Exception:
            # Invalid imported snapshots are not candidates.
            continue
    # conflicting duplicate price estimates cannot qualify for a budget filter
    groups={}
    for r in rows:groups.setdefault(r['id'],[]).append(r)
    result=[]
    for copies in groups.values():
        r=copies[0].copy(); values={x['cost'] for x in copies if x['cost'] is not None}
        r['cost']=next(iter(values)) if len(values)==1 else None
        if cap is not None and (r['cost'] is None or r['cost']>cap):continue
        result.append(r)
    return result

def ideas(game,clazz='',asc='',excluded=()):
    return [dict(kind='idea',id=f'{game}:{c}:{a}:{s}',name=f'{a} — {s}',clazz=c,asc=a) for c,a,s in IDEAS[game] if (not clazz.strip() or c.casefold()==clazz.strip().casefold()) and (not asc.strip() or a.casefold()==asc.strip().casefold()) and f'{game}:{c}:{a}:{s}' not in excluded]

def draw(rows,rng=None):
    if not rows:raise ValueError('Nenhuma opção. Remova filtros, importe PoB ou escolha Ideias.')
    return (rng or random.SystemRandom()).choice(rows)

def prepare_profile(profiles, scope, selected, raw=None):
    game,league,_=json.loads(scope)
    if game not in IDEAS:raise ValueError('Jogo inválido')
    if selected['kind']=='snapshot':
        key=selected['key'];g,l,_=json.loads(key)
        if (g,l)!=(game,league):raise ValueError('Build de outra liga ou jogo')
        raw=profiles[key]['raw_pob']; snap=bi.snapshot(raw)
        if snap['hash']!=selected['id']:raise ValueError('Build alterada; gire novamente')
    elif selected['kind']=='idea':
        if not raw:raise ValueError('Importe o PoB da ideia antes de ativar')
        snap=bi.snapshot(raw)
        if (snap['class'].casefold(),snap['asc'].casefold())!=(selected['clazz'].casefold(),selected['asc'].casefold()):raise ValueError('Classe/ascendência do PoB não corresponde à ideia sorteada')
    else:raise ValueError('Tipo inválido')
    parsed=pob_load(raw)
    if snap['class'] in ('','?'):raise ValueError('Classe ausente no PoB')
    base=('Roleta - '+selected['name'])[:100];name=base;i=2
    while json.dumps([game,league,name],ensure_ascii=False) in profiles:
        name=f'{base} ({i})';i+=1
    key=json.dumps([game,league,name],ensure_ascii=False)
    p={'raw_pob':raw.strip(),'build':parsed,'roulette_origin':{'kind':selected['kind'],'name':selected['name'],'hash':snap['hash']}}
    if selected['kind']=='idea':p['roulette_origin']['idea_id']=selected['id']
    if selected['kind']=='snapshot':
        origin=profiles[selected['key']].get('experimental_origin')
        if isinstance(origin,dict) and origin.get('hash')==snap['hash'] and origin.get('status')=='EXPERIMENTAL_UNVALIDATED':p['experimental_origin']=origin.copy()
    # Local machine configuration is useful for the new character, but never copy gameplay state.
    for field in ('brain','logpath'):
        value=profiles.get(scope,{}).get(field) or (profiles.get(selected.get('key'),{}).get(field) if selected['kind']=='snapshot' else None)
        if isinstance(value,str) and value.strip():p[field]=value
    if selected['kind']=='snapshot' and selected.get('cost') is not None:
        current=next((r for r in candidates(profiles,game,league) if r['id']==snap['hash']),None)
        if current is None or current['cost']!=selected['cost']:
            raise ValueError('Custo da build mudou; gire novamente')
        p['planner_cost']={'hash':snap['hash'],'unit':'Divine','value':number(selected['cost'],0.000001)}
    return key,p


def import_library(profiles,game,league,entries):
    """Prepare validated additions atomically; do not alter the active profile."""
    if game not in IDEAS or not isinstance(league,str) or not league.strip():raise ValueError('Selecione jogo e liga')
    if len(entries)>50:raise ValueError('Máximo de 50 arquivos por importação')
    additions={};errors=[];existing=set();total=0
    for key,p in profiles.items():
        try:
            g,l,_=json.loads(key)
            if (g,l)==(game,league) and p.get('raw_pob'):existing.add(bi.snapshot(p['raw_pob'])['hash'])
        except Exception:continue
    for name,raw in entries:
        try:
            if not isinstance(raw,str) or len(raw)>MAX_XML:raise ValueError('PoB ausente ou excessivo')
            total+=len(raw.encode('utf-8'))
            if total>24*1024*1024:raise ValueError('Limite total de importação de 24 MiB')
            snap=bi.snapshot(raw);h=snap['hash']
            if snap['class'] in ('','?'):raise ValueError('Classe desconhecida')
            if h in existing:continue
            title='Biblioteca: '+str(name).strip()[:70]+' ['+h[:12]+']'
            key=json.dumps([game,league,title],ensure_ascii=False)
            if key in profiles or key in additions:raise ValueError('Nome em conflito')
            additions[key]={'raw_pob':raw.strip(),'build':pob_load(raw),'roulette_library':True};existing.add(h)
        except Exception as exc:errors.append((str(name)[:80],str(exc) if isinstance(exc,ValueError) else type(exc).__name__))
    if len(profiles)+len(additions)>500:raise ValueError('Limite de 500 perfis')
    return additions,errors


def played_ids(profiles,game,league):
    """Previously accepted snapshots, not proof of actual gameplay."""
    result=set()
    for key,p in profiles.items():
        try:
            g,l,_=json.loads(key);origin=p.get('roulette_origin',{})
            if (g,l)==(game,league) and isinstance(origin,dict):
                h=origin.get('hash')
                if isinstance(h,str) and len(h)==64:result.add(h)
                idea=origin.get('idea_id')
                if isinstance(idea,str) and idea.startswith(game+':'):result.add(idea)
        except (ValueError,TypeError,AttributeError):continue
    return result


def filter_choices(rows,*,excluded_classes=(),excluded_asc=(),min_dps='',min_ehp='',excluded_ids=()):
    """Strict filters: unknown saved stats do not satisfy a minimum."""
    def norm(values):
        return {v.strip().casefold() for v in values if isinstance(v,str) and v.strip()}
    classes=norm(excluded_classes);asc=norm(excluded_asc);ids=set(excluded_ids)
    minima={k:number(v) for k,v in (('FullDPS',min_dps),('TotalEHP',min_ehp)) if str(v).strip()}
    result=[]
    for r in rows:
        if r['id'] in ids or r['clazz'].casefold() in classes or r['asc'].casefold() in asc:continue
        stats=r.get('stats',{})
        if any(k not in stats or stats[k]<v for k,v in minima.items()):continue
        result.append(r)
    return result


def shortlist(rows,count=3,rng=None,avoid=()):
    """Uniform distinct choices; avoid recent draws if enough alternatives exist."""
    if type(count) is not int or not 1<=count<=3:raise ValueError('Escolha 1 a 3 resultados')
    unique={r['id']:r for r in rows};avoided=set(avoid);preferred=[r for k,r in unique.items() if k not in avoided]
    if not unique:raise ValueError('Nenhuma opção elegível; revise os filtros.')
    rng=rng or random.SystemRandom();n=min(count,len(unique));out=rng.sample(preferred,min(n,len(preferred)))
    if len(out)<n:
        selected={r['id'] for r in out};out.extend(rng.sample([r for k,r in unique.items() if k not in selected],n-len(out)))
    return out
