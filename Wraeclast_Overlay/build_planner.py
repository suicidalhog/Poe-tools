"""Offline candidate selection and imported-stage audit; never calculates PoB metrics."""
import json, random
import intelligence as bi
import lootcraft as lc
import progress as pg
import progression_plan as pp


def cost_record(raw, value):
    return {'hash':bi.snapshot(raw)['hash'], 'value':lc.number(value, 0.000001), 'unit':'Divine'}


def shortlist(profiles, game, league, patch, budget, min_dps=0, min_ehp=0, clazz='', asc=''):
    if game not in ('PoE 1','PoE 2') or not isinstance(league,str) or not league.strip():raise ValueError('Escopo inválido')
    patch=lc.short(patch,80); budget=lc.number(budget); dps=lc.number(min_dps);ehp=lc.number(min_ehp)
    if len(profiles)>500:raise ValueError('Limite de 500 perfis por análise')
    rows=[];excluded=[]
    for key,p in profiles.items():
        try:g,l,name=json.loads(key)
        except (ValueError,TypeError):continue
        if (g,l)!=(game,league):continue
        if not isinstance(name,str):continue
        try:
            s=bi.snapshot(p['raw_pob']);cost=p.get('planner_cost')
            if s['patch']!=patch:raise ValueError('patch da árvore diferente ou desconhecido')
            if not s['class'] or s['class']=='?' or not s['asc'] or s['asc']=='?':raise ValueError('classe/ascendência desconhecida')
            if clazz and s['class'].casefold()!=clazz.strip().casefold():raise ValueError('classe diferente')
            if asc and s['asc'].casefold()!=asc.strip().casefold():raise ValueError('ascendência diferente')
            if not isinstance(cost,dict) or cost.get('hash')!=s['hash'] or cost.get('unit')!='Divine':raise ValueError('custo manual não vinculado a esta versão da build')
            c=lc.number(cost.get('value'),0.000001)
            if not s['config']:raise ValueError('configuração PoB não registrada')
            a=lc.number(s['stats'].get('FullDPS'),0.000001,1e18);b=lc.number(s['stats'].get('TotalEHP'),0.000001,1e18)
            if a<dps or b<ehp:raise ValueError('abaixo das metas')
            rows.append(dict(profile=key,name=name,hash=s['hash'],clazz=s['class'],asc=s['asc'],patch=s['patch'],config=s['config'],dps=a,ehp=b,cost=c,level=s['level']))
        except Exception as e:
            excluded.append((name,str(e) if isinstance(e,ValueError) else 'snapshot ou perfil inválido'))
    # A repeated export must not get additional chances or hide inconsistent costs.
    by_hash={}
    for r in rows:by_hash.setdefault(r['hash'],[]).append(r)
    unique=[]
    for copies in by_hash.values():
        if len({r['cost'] for r in copies})!=1:
            excluded.extend((r['name'],'cópias idênticas com custos divergentes') for r in copies);continue
        if copies[0]['cost']>budget:
            excluded.extend((r['name'],'acima do orçamento') for r in copies);continue
        copies.sort(key=lambda r:(r['name'].casefold(),r['profile']));unique.append(copies[0]);excluded.extend((r['name'],'cópia do mesmo snapshot') for r in copies[1:])
    return {'rows':sorted(unique,key=lambda r:(r['name'].casefold(),r['profile'])),'excluded':excluded}


def frontier(rows, confirmed=False):
    if not confirmed:raise ValueError('Confirme que as configurações, cenário e custos foram revisados para comparação')
    def dominates(a,b):
        return a['cost']<=b['cost'] and a['dps']>=b['dps'] and a['ehp']>=b['ehp'] and (a['cost']<b['cost'] or a['dps']>b['dps'] or a['ehp']>b['ehp'])
    return [a for a in rows if not any(dominates(b,a) for b in rows)]


def draw(rows,rng=None):
    if not rows:raise ValueError('Nenhuma build elegível')
    return (rng or random.SystemRandom()).choice(rows)


def audit(raw,catalog=None,chunk=10,catalog_patch=None):
    """Checks explicit stage levels; catalog optional, no inference of skill-point budgets."""
    stages=pg.stages(raw)
    if len(stages)>100:raise ValueError('Limite de 100 estágios')
    if type(chunk) is not int or not 1<=chunk<=30:raise ValueError('Informe 1 a 30 nós por bloco')
    known=[(i,s) for i,s in enumerate(stages) if s['level'] is not None]
    unknown=[s['title'] for s in stages if s['level'] is None]
    counts={}
    for _,s in known:counts[s['level']]=counts.get(s['level'],0)+1
    transitions=[]
    for (i,a),(j,b) in zip(known,known[1:]):
        before,after=set(a['nodes']),set(b['nodes'])
        r=dict(start=a['title'],end=b['title'],add=len(after-before),remove=len(before-after),blocks=[])
        if counts[a['level']]>1 or counts[b['level']]>1:r['status']='níveis duplicados; ordem ambígua'
        elif not a['version'] or a['version']!=b['version']:r['status']='versões de árvore distintas ou desconhecidas'
        elif not before or not after:r['status']='alocações ausentes'
        elif before-after:r['status']='remoções presentes; requer revisão manual'
        elif catalog is None:r['status']='somente diferença de IDs; sem catálogo confirmado'
        elif catalog_patch!=a['version']:r['status']='patch do catálogo não confirmado para esta transição'
        else:
            try:
                x=pp.plan(raw,i,j,catalog,chunk);r['blocks']=x['blocks'];r['status']='ordem topológica, não validada no jogo'
            except ValueError as e:r['status']='revisão manual: '+str(e)
        transitions.append(r)
    return {'stages':len(stages),'unknown':unknown,'transitions':transitions}
