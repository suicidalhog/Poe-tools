"""Observed acquisition references joined to structural goal feasibility.
Does not identify exact affix state or recommend purchases; prices are asking prices.
"""
from market_history import freshness
import lootcraft as lc


def search(snapshot,game,league,compatible,max_ilvl,unit,confirmed=False,now=None):
    if confirmed is not True:raise ValueError('Confirme origem autorizada e catálogos')
    if (snapshot['game'],snapshot['league'],snapshot['unit'])!=(game,league,unit) or not freshness(game,snapshot['observed_at'],now):raise ValueError('Coleta incompatível ou expirada')
    if type(max_ilvl) is not int or not 1<=max_ilvl<=100:raise ValueError('Ilvl inválido')
    names={};ambiguous=set()
    for key,name,level,ids in compatible:
        n=name.casefold()
        if n in names:ambiguous.add(n)
        names[n]=(key,level)
    rows={}
    for sig,name,level,price in snapshot.get('acquisitions',[]):
        n=name.casefold()
        if n not in names or n in ambiguous:continue
        key,minimum=names[n]
        if not minimum<=level<=max_ilvl:continue
        # Only cheapest observed listing per identical item text. Not a valuation.
        price=lc.number(price,0.000001);k=(key,level,sig)
        if k not in rows or rows[k]['price']>price:rows[k]={'base':key,'name':name,'ilvl':level,'price':price,'signature':sig}
    return {'rows':sorted(rows.values(),key=lambda r:(r['price'],r['base'],r['ilvl'],r['signature']))[:30],'count':len(rows),'unit':unit,'source':snapshot['source'],'observed_at':snapshot['observed_at'],'status':'ASKING_ONLY_AFFIX_STATE_UNVERIFIED'}
