"""On-demand local item check for the external overlay; no clipboard or network I/O.
A result is a snapshot, not a live quote, and is never persisted.
"""
from dataclasses import dataclass
import time
import lootcraft as lc
import market_comparables as mc
from market_history import freshness

@dataclass(frozen=True)
class Check:
    profile: str
    game: str
    league: str
    raw: str
    item: dict
    quote: dict | None
    issue: str | None
    revision: int
    similar: dict | None = None


def inspect(session,profile,game,league,raw,now=None):
    now=time.time() if now is None else now
    it=lc.item(raw)
    quote=None;issue=None;similar=None
    try:
        snap=session.get(profile,game,league,raw,now)
        quote=mc.evaluate(snap,raw,True,now)
        if quote['median'] is None:
            try:similar=mc.nearby(snap,raw,True,10,now)
            except ValueError:pass
    except ValueError as exc:issue=str(exc)
    return Check(profile,game,league,raw,it,quote,issue,session.revision,similar)


def price_valid(result,session,profile,game,league,now=None):
    return bool(result.quote is not None and (result.profile,result.game,result.league)==(profile,game,league) and result.revision==session.revision and freshness(game,result.quote['observed_at'],now))


def report(result,valid=False):
    it=result.item
    lines=['ÚLTIMO ITEM LIDO MANUALMENTE',f'{it["name"]} | {it["base"]}',f'{it["rarity"]} • ilvl {it["ilvl"] if it["ilvl"] is not None else "N/D"}',f'{result.game} / {result.league}']
    if it['flags']:lines.append('Estados: '+', '.join(it['flags']))
    if it['special']:lines.append('Modificadores especiais detectados; revisão manual.')
    lines+=['','Anúncios locais (não são vendas):']
    x=result.quote
    if x is None:lines.append('Preço desconhecido. '+(result.issue or 'Sem coleta.'))
    elif not valid:lines.append('Coleta alterada ou expirada. Preço ocultado; releia o item ou atualize a análise.')
    else:
        lines.append(f'{x["count"]} textos equivalentes | {x["source"]}')
        lines.append(time.strftime('%d/%m/%Y %H:%M:%S %z',time.localtime(x['observed_at'])))
        if x['median'] is None:lines.append('Preço desconhecido: menos de 5 anúncios equivalentes.')
        else:lines.extend([f'Mediana: {x["median"]:g} {x["unit"]}',f'Faixa: {x["minimum"]:g}–{x["maximum"]:g} {x["unit"]}'])
        if result.similar and result.similar['supported'] and result.similar['count']:
            near=result.similar
            lines.append(f"Referências textuais próximas (±{near['tolerance']}%, não equivalentes): {near['count']} anúncios")
            if near['median'] is not None:lines.append(f"Mediana apenas indicativa dos similares: {near['median']:g} {x['unit']} (não é avaliação do item)")
            else:lines.append('Amostra de similares insuficiente para mediana.')
    lines+=['','Atributos reconhecidos (parser parcial):']
    lines.extend(f'{k}: {v:g}' for k,v in it['stats'].items())
    if not it['stats']:lines.append('Nenhum atributo reconhecido.')
    lines.append('\nNão descartar por ausência de preço. Nenhuma avaliação real de DPS ou ação enviada ao jogo.')
    return '\n'.join(lines)
