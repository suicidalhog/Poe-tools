"""Bounded in-memory reuse of confirmed offers, isolated by profile and scope.
No disk cache, background queries or implicit network access.
"""
from collections import OrderedDict
from copy import deepcopy
import time
import market_comparables as mc
from market_history import freshness

class Session:
    def __init__(self):self.rows=OrderedDict();self.imports=OrderedDict();self.revision=0
    def put(self,profile,game,league,raw,snapshot,now=None):
        now=time.time() if now is None else now
        if (snapshot['game'],snapshot['league'])!=(game,league) or not freshness(game,snapshot['observed_at'],now):raise ValueError('Coleta incompatível ou antiga')
        k=(profile,game,league,mc.fingerprint(raw));self.rows[k]=deepcopy(snapshot);self.rows.move_to_end(k)
        while len(self.rows)>8:self.rows.popitem(last=False)
        self.revision+=1
    def import_snapshot(self,profile,game,league,path,confirmed=False,now=None):
        if confirmed is not True:raise ValueError('Confirme origem autorizada e textos completos')
        now=time.time() if now is None else now
        # Validate before replacing any previously accepted snapshot.
        s=mc.load(path,game,league,now);k=(profile,game,league)
        old=self.imports.get(k)
        if old is not None and s['observed_at']<old['observed_at']:raise ValueError('Não substitua uma coleta por outra mais antiga')
        self.imports[k]=s;self.imports.move_to_end(k)
        while len(self.imports)>4:self.imports.popitem(last=False)
        self.revision+=1
        return deepcopy(s)
    def imported(self,profile,game,league,now=None):
        k=(profile,game,league);s=self.imports.get(k)
        if s is None:raise ValueError('Nenhuma coleta importada neste perfil')
        if not freshness(game,s['observed_at'],now):
            del self.imports[k];self.revision+=1;raise ValueError('Coleta importada expirada; importe outra')
        return deepcopy(s)
    def clear_import(self,profile,game,league):
        if self.imports.pop((profile,game,league),None) is not None:self.revision+=1
    def get(self,profile,game,league,raw,now=None):
        now=time.time() if now is None else now
        k=(profile,game,league,mc.fingerprint(raw));s=self.rows.get(k)
        if s is not None and not freshness(game,s['observed_at'],now):
            del self.rows[k];self.revision+=1;s=None
        try:imported=self.imported(profile,game,league,now)
        except ValueError:imported=None
        # Use one collection only. Latest wins; an explicit query wins a tie.
        if imported is not None and (s is None or imported['observed_at']>s['observed_at']):return imported
        if s is not None:return deepcopy(s)
        raise ValueError('Sem coleta recente neste perfil; importe JSON ou consulte o provedor local')

def session(app):
    if not hasattr(app,'offer_session'):app.offer_session=Session()
    return app.offer_session

def describe(app,raw):
    """Local lookup for explicit item analysis; never estimates a missing price."""
    game,league=app.qscope()
    try:
        snap=session(app).get(app.current,game,league,raw);x=mc.evaluate(snap,raw,True)
    except ValueError as exc:return 'Ofertas locais: '+str(exc)
    stamp=time.strftime('%d/%m %H:%M:%S %z',time.localtime(x['observed_at']))
    prefix=f"Anúncios exatos: {x['count']} | fonte declarada {x['source']} | {stamp}"
    if x['median'] is None:return prefix+' | amostra insuficiente (<5); preço desconhecido.'
    return prefix+f" | mediana {x['median']:g} {x['unit']} | faixa {x['minimum']:g}–{x['maximum']:g}. Não são vendas confirmadas."

def ready_price(snap,raw,unit,confirmed=False,material_quote=None,now=None):
    """Observed asking median for user-confirmed target, never a sale estimate."""
    now=time.time() if now is None else now
    x=mc.evaluate(snap,raw,confirmed,now)
    if x['median'] is None:raise ValueError('Compra pronta: amostra exata insuficiente (<5)')
    if x['unit']!=unit:raise ValueError('Compra pronta em moeda diferente; sem conversão implícita')
    if material_quote is not None:
        if material_quote['unit']!=unit or not freshness(x['game'],material_quote['oldest'],now) or not freshness(x['game'],material_quote['latest'],now):raise ValueError('Cotações de materiais incompatíveis ou expiradas')
        if max(x['observed_at'],material_quote['latest'])-min(x['observed_at'],material_quote['oldest'])>300:raise ValueError('Compra pronta e materiais separados por mais de 5 minutos')
    return x
