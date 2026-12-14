"""Fresh, coherent currency estimates from local synchronized history."""
import math,time
from market_history import freshness,scope,convert_snapshot
import lootcraft as lc


def currency(rows,game,league,name,now=None,source=None):
    scope(game,league);name=lc.short(name);now=time.time() if now is None else now
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():raise ValueError('Mercado não disponível no SSF')
    matches=[]
    for r in rows:
        if (r.get('game'),r.get('league'),r.get('category'))!=(game,league,'Currency'):continue
        if str(r.get('name','')).casefold()!=name.casefold() or source is not None and r.get('source')!=source:continue
        p,t=r.get('price'),r.get('stamp');u=r.get('unit')
        if type(p) not in (int,float) or not math.isfinite(p) or p<=0 or type(t) not in (int,float) or not freshness(game,t,now) or not u or not r.get('source') or not r.get('ident'):continue
        matches.append(r)
    if len(matches)!=1:raise ValueError('Cotação recente ausente ou ambígua: '+name)
    return matches[0]


def from_history(db,game,league,name,source=None,now=None):
    r=currency(db.exact(game,league,name),game,league,name,now,source)
    return dict(r,fetched=r['stamp'],received=time.strftime('%d/%m %H:%M',time.localtime(r['stamp'])),state='histórico recente; estimativa')


def basket(db,game,league,quantities,source=None,now=None):
    if not quantities or len(quantities)>100:raise ValueError('Informe 1 a 100 currencies')
    now=time.time() if now is None else now
    rows=[];total=0;signature=None
    for name,amount in quantities.items():
        q=from_history(db,game,league,name,source,now);amount=lc.number(amount)
        sig=tuple(q[k] for k in ('game','league','ident','source','unit','stamp'))
        if signature is None:signature=sig
        if sig!=signature:raise ValueError('Cotações de coletas/fontes/unidades distintas; sincronize')
        v=amount*q['price'];total+=v;rows.append((name,amount,q['price'],v))
    if not math.isfinite(total):raise ValueError('Total fora do intervalo')
    return dict(total=total,rows=rows,unit=signature[4],source=signature[3],stamp=signature[5])


def configured_source(app):
    from market_history import source_id
    opts=app.db.get('datahub',{});backend=opts.get('backend','') if isinstance(opts,dict) else ''
    return source_id(backend) if backend else None


def material_basket(db,game,league,quantities,source=None,now=None):
    """Cost estimate across supported exchange categories, not an atomic market snapshot.
    Each category must come from one collection, all prices same source/reference unit.
    Cross-category acquisition skew limited to five minutes.
    """
    import economy
    scope(game,league);now=time.time() if now is None else now
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():raise ValueError('Mercado não disponível no SSF')
    if not quantities or len(quantities)>100:raise ValueError('Informe 1 a 100 materiais')
    signature=None;stamps={};rows=[];total=0;seen=set()
    for (category,name),amount in quantities.items():
        if category not in economy.CATEGORIES[game]:raise ValueError('Categoria de exchange não suportada: '+str(category))
        name=lc.short(name);key=(category,name.casefold())
        if key in seen:raise ValueError('Material repetido')
        seen.add(key);amount=lc.number(amount)
        # Reuse currency validation without modifying the database or mixing categories.
        candidates=[dict(r,category='Currency') for r in db.exact(game,league,name) if r['category']==category]
        q=currency(candidates,game,league,name,now,source)
        sig=tuple(q[k] for k in ('game','league','ident','source','unit'))
        if signature is None:signature=sig
        if sig!=signature:raise ValueError('Fontes, ligas ou unidades distintas; sincronize')
        stamp=q['stamp']
        if category in stamps and stamps[category]!=stamp:raise ValueError('Coletas distintas na mesma categoria; sincronize')
        stamps[category]=stamp
        v=amount*q['price'];total+=v;rows.append((category,name,amount,q['price'],v))
    oldest=min(stamps.values());latest=max(stamps.values())
    if latest-oldest>300:raise ValueError('Coletas de categorias separadas por mais de 5 minutos; sincronize')
    if not math.isfinite(total):raise ValueError('Total fora do intervalo')
    return dict(total=total,rows=rows,unit=signature[4],source=signature[3],oldest=oldest,latest=latest,categories=stamps)
