"""Declared upgrade scenarios; no inferred stats, engine claims, or live prices."""
import copy, json, time
from decimal import Decimal
import build_requirements as req
import build_variants as bv
import intelligence as bi
import build_mix_cost as cost
from builder_utilities import integer
from craft_target import parse_goals
from craft_sequence import money
from market_history import freshness


def brief(audit):
    lines=['Metas finais mínimas conhecidas (não são rolls nem IDs de crafting):']
    for k,d in audit['dimensions'].items():
        if d['gap']:
            lines.append(f"{k}: déficit de pelo menos {d['gap']} | mínimo final conhecido {d['target']}"+(' | requisitos incompletos' if d['unknown'] else ''))
    if len(lines)==1:lines.append('Nenhum déficit conhecido; valores desconhecidos não comprovam viabilidade.')
    lines.append('Atributos: compare alternativas ou revise o stat global no catálogo. Nível: adie equipamento/gema ou use alternativa. Reservas: reveja capacidade e custos finais dos grupos. Não some déficits repetidos do mesmo atributo.')
    return '\n'.join(lines)


def goals(raw,doc,game,league,mapping,confirmed=False):
    """Only a confirmed, additive one-to-one replacement scenario. Map explicit
    catalog stat IDs and current total contribution from the slot being replaced."""
    if confirmed is not True:raise ValueError('Confirme contribuição atual do slot e relação global aditiva 1:1; sem escalas ou bônus condicionais.')
    audit=req.audit(raw,doc,game,league,True)
    if not isinstance(mapping,dict) or not mapping or not set(mapping)<=set(('Str','Dex','Int')):raise ValueError('Mapeie apenas Str, Dex e Int com déficit conhecido')
    out=[]
    for key,row in mapping.items():
        d=audit['dimensions'][key]
        if not d['gap'] or d['unknown']:raise ValueError('Déficit desconhecido/incompleto: '+key)
        if not isinstance(row,dict) or set(row)!={'stat_id','old_contribution'}:raise ValueError('Informe stat_id e contribuição global atual do slot')
        old=integer(row['old_contribution']);final=doc['attributes'][key]
        if final is None or old>final:raise ValueError('Contribuição atual incompatível')
        stat=row['stat_id']
        if not isinstance(stat,str) or not stat or any(c in stat for c in ';\n\r'):raise ValueError('Stat ID inválido')
        out.append((stat,old+d['gap']))
    return parse_goals(out)


def _cohort(raw,rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=bv.MAX_VARIANTS:raise ValueError('Gere lote de 1 a 12 candidatos')
    info=bv.inspect(raw);seen=set();base=bi.snapshot(raw);ref=bv.fingerprint(raw)
    for r in rows:
        text=r['raw_pob'];h=bv.fingerprint(text);snap=bi.snapshot(text)
        if h in seen or r['fingerprint']!=h or r['base_hash']!=base['hash'] or r['hash']!=snap['hash'] or r['patch']!=info['patch'] or any(snap[k]!=base[k] for k in ('class','asc','patch','config','level')):raise ValueError('Lote incompatível ou alterado')
        seen.add(h)
    return ref


def draft(raw,rows,game,league,baseline=None):
    ref=_cohort(raw,rows)
    original=req.draft(raw,game,league) if baseline is None else copy.deepcopy(baseline)
    req.audit(raw,original,game,league,True)
    known={}
    for key,entry in req.components(raw)[0].items():
        vals=known.setdefault(entry['identity'],{})
        for a,n in original['requirements'][key].items():
            if n is None:continue
            if a in vals and vals[a]!=n:raise ValueError('Requisitos conflitantes para mesma identidade')
            vals[a]=n
    docs={}
    for r in rows:
        h=r['fingerprint'];text=r['raw_pob']
        if h==ref:continue
        d=req.draft(text,game,league)
        d['attributes']['Level']=original['attributes']['Level']
        for k,v in d['resources'].items():v['minimum_free']=original['resources'][k]['minimum_free']
        for key,entry in req.components(text)[0].items():d['requirements'][key].update(known.get(entry['identity'],{}))
        req.audit(text,d,game,league,True);docs[h]=d
    if not docs:raise ValueError('Nenhuma variante distinta da referência')
    return dict(schema_version=1,baseline=original,candidates=docs)


def compare(raw,rows,doc,game,league,budget,unit,confirmed=False,snapshot=None,now=None):
    if confirmed is not True:raise ValueError('Confirme os cenários finais individuais, mesmo nível e reserva livre mínima.')
    ref=_cohort(raw,rows);budget=money(budget)
    if not isinstance(unit,str) or not unit.strip() or len(unit)>40:raise ValueError('Moeda inválida')
    if not isinstance(doc,dict) or set(doc)!={'schema_version','baseline','candidates'} or type(doc['schema_version']) is not int or doc['schema_version']!=1 or not isinstance(doc['candidates'],dict) or set(doc['candidates'])!={r['fingerprint'] for r in rows if r['fingerprint']!=ref}:raise ValueError('Checklist do lote incompatível')
    b=doc['baseline'];ba=req.audit(raw,b,game,league,True);quotes={};source=None
    if snapshot is not None:
        if snapshot['unit']!=unit:raise ValueError('Moeda da coleta diferente do orçamento')
        x=cost.estimate(raw,rows,snapshot,game,league,True,now);quotes={r['fingerprint']:r for r in x['rows']};source=x['source']
    result=[]
    base_dimensions=ba['dimensions'];level=b['attributes']['Level'];free={k:v['minimum_free'] for k,v in b['resources'].items()}
    base_complete=level is not None and not ba['unknown'] and not any(v['unknown'] for v in base_dimensions.values())
    for row in rows:
        h=row['fingerprint']
        if h==ref:continue
        d=doc['candidates'][h];a=req.audit(row['raw_pob'],d,game,league,True)
        if d['attributes']['Level']!=level or {k:v['minimum_free'] for k,v in d['resources'].items()}!=free:raise ValueError('Compare no mesmo nível e com os mesmos mínimos livres')
        dims=a['dimensions'];changes={k:(v['gap'],dims[k]['gap']) for k,v in base_dimensions.items() if not v['unknown'] and not dims[k]['unknown']}
        q=quotes.get(h);known=Decimal(q['subtotal']) if q else None;complete=q is not None and q['complete'];within=None if known is None else False if known>Decimal(budget.numerator)/Decimal(budget.denominator) else True if complete else None
        fully=base_complete and not a['unknown'] and not any(v['unknown'] for v in dims.values())
        result.append(dict(name=row['name'],fingerprint=h,dimensions=dims,changes=changes,unknown=len(a['unknown']),complete=fully,subtotal=str(known) if known is not None else None,price_complete=complete,within=within,improves=any(y<x for x,y in changes.values()),worsens=any(y>x for x,y in changes.values()),pareto=None))
    eligible=[r for r in result if r['complete'] and r['within'] is True and r['improves'] and not r['worsens']]
    for r in eligible:
        point=lambda x:tuple(v['gap'] for v in x['dimensions'].values())+(Decimal(x['subtotal']),)
        p=point(r);r['pareto']=not any(all(x<=y for x,y in zip(point(o),p)) and point(o)!=p for o in eligible)
    return dict(rows=result,baseline=ba,unit=unit,budget=format(Decimal(budget.numerator)/Decimal(budget.denominator),'f'),source=source)


def report(x):
    lines=['UPGRADES POR DÉFICITS — cenários declarados, NÃO ranking de DPS/EHP',brief(x['baseline']),f"Teto de aquisição de equipamentos: {x['budget']} {x['unit']} | fonte: {x['source'] or 'sem coleta'}"]
    for r in x['rows']:
        lines.append('\n'+r['name'])
        lines.append('  '+ ' | '.join(f"{k}: {v['gap']}"+(' (parcial/desconhecido)' if v['unknown'] else '') for k,v in r['dimensions'].items()))
        lines.append('  Mudanças conhecidas: '+(', '.join(f'{k} {a}→{b}' for k,(a,b) in r['changes'].items() if a!=b) or 'nenhuma comprovada'))
        lines.append('  Preço incremental de equipamentos: '+(r['subtotal']+' '+x['unit']+(' (completo)' if r['price_complete'] else ' (subtotal incompleto)') if r['subtotal'] is not None else 'desconhecido'))
        lines.append('  '+('Fronteira Pareto entre cenários completos elegíveis' if r['pareto'] is True else 'Dominado entre cenários completos elegíveis' if r['pareto'] is False else 'Sem ranking: dados incompletos, sem melhora comprovada, piora ou orçamento incompatível'))
    lines.append('Somente comparação dos componentes declarados. Custos de gemas, árvore, taxas e revenda não incluídos. Não comprova equipabilidade, bônus circulares ou desempenho; valide no motor real.')
    return '\n'.join(lines)


def record(profile,raw,result,snapshot=None,revision=None,now=None):
    return dict(profile=profile,fingerprint=bv.fingerprint(raw),at=time.time() if now is None else now,text=report(result),observed_at=snapshot['observed_at'] if snapshot else None,revision=revision if snapshot else None)


def current(value,profile,raw,revision,now=None):
    now=time.time() if now is None else now
    try:
        if not value or value['profile']!=profile or value['fingerprint']!=bv.fingerprint(raw) or not 0<=now-value['at']<=3600:return None
        if value['observed_at'] is not None and (revision!=value['revision'] or not freshness(json.loads(profile)[0],value['observed_at'],now)):return None
        return value['text']
    except (ValueError,KeyError,TypeError):return None
