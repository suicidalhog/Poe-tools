"""Bounded read-only economy sync via an explicitly configured backend.
No catalogue or clipboard access. Cache TTLs remain authoritative.
"""
import time
import datahub as dh
import economy
from market_history import source_id, scope


def interval(game, minutes=None):
    scope(game,'trade')
    minimum=60 if game=='PoE 2' else 15
    if minutes is None:return minimum*60
    if type(minutes) is not int or not 15<=minutes<=1440:raise ValueError('Intervalo entre 15 e 1440 minutos')
    return max(minimum,minutes)*60


def collect(cache,history,backend,game,league,selected,marketcat,stop=None):
    scope(game,league)
    result=dict(summary=[],leagues={},quotes=[],market=None)
    log=result['summary']
    cancelled=lambda:stop is not None and stop.is_set()
    if cancelled():return result
    if not backend:log.append('Economia automática não configurada. Use backend próprio ou importação manual.');return result
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():log.append('Economia indisponível no SSF.');return result
    try:
        headers=dh.backend_headers()
        v,s=cache.get(dh.backend_url(backend,dh.market_path(game)),'leagues',3600,headers);log.append('Ligas: '+s)
        if not v or 'HTTP 429' in s or 'pausa após falha' in s:return result
        leagues=economy.leagues(v['data']);result['leagues']=leagues
        ident=leagues.get(league,league if league in leagues.values() else None)
        if not ident:log.append('Economia indisponível: liga sem correspondência.');return result
    except Exception as e:log.append('Ligas: '+type(e).__name__);return result
    for cat in dict.fromkeys(['Currency',marketcat,selected]):
        if cancelled():break
        try:
            kind='unique' if cat in dh.UNIQUE[game] else 'exchange'
            route=dh.market_path(game,ident,cat,kind)
            v,s=cache.get(dh.backend_url(backend,route),'unique' if kind=='unique' else 'prices',interval(game),headers)
            stamp=time.strftime('%d/%m %H:%M',time.localtime(v['fetched'])) if v else '—'
            log.append(f'{cat}: {s} • recebido {stamp}')
            if v:
                if kind=='unique':rows=dh.unique_rows(v['data'])
                else:
                    unit,rr=economy.prices(v['data']);rows=[dict(name=n,price=p,unit=unit,volume=vol) for n,p,vol in rr]
                    if cat==marketcat:result['market']=(unit,rr,stamp,s,marketcat)
                for row in rows:row.update(category=cat,received=stamp,state=s,fetched=v['fetched'])
                result['quotes'].extend(rows)
            if 'HTTP 429' in s or 'pausa após falha' in s:
                log.append('Coleta interrompida para respeitar a pausa da fonte.');break
        except Exception as e:log.append(f'{cat}: {type(e).__name__}')
    if result['quotes'] and not cancelled():
        try:
            n,skipped=history.record(game,league,ident,source_id(backend),result['quotes']);log.append(f'Histórico: {n} novos registros; {skipped} inválidos/ambíguos.')
        except Exception as e:log.append('Histórico indisponível: '+type(e).__name__)
    return result
