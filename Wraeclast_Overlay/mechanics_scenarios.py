"""Observed options with shared exclusivity groups, no inferred game rules."""
from decimal import Decimal
import lootcraft as lc

def plan(rows,points,money):
    if not isinstance(rows,list) or not 1<=len(rows)<=16:raise ValueError('1 a 16 opções')
    dec=lambda x:Decimal(str(lc.number(x)))
    pcap,mcap=dec(points),dec(money);data=[];ids=set()
    for r in rows:
        name=lc.short(r['name']);group=r.get('group','')
        if not isinstance(group,str) or len(group)>100 or name.casefold() in ids:raise ValueError('Nome/grupo inválido ou duplicado')
        ids.add(name.casefold());p,m,v=map(dec,(r['points'],r['fee'],r['value']));data.append((name,group.strip().casefold(),p,m,v-m))
    best=(Decimal(0),Decimal(0),Decimal(0));chosen=()
    def walk(i,p,m,n,g,sel):
        nonlocal best,chosen
        score=(n,-m,-p)
        if score>best:best=score;chosen=sel
        if i==len(data):return
        name,group,dp,dm,dn=data[i];walk(i+1,p,m,n,g,sel)
        if dn>0 and p+dp<=pcap and m+dm<=mcap and (not group or group not in g):walk(i+1,p+dp,m+dm,n+dn,g|{group} if group else g,sel+(name,))
    walk(0,Decimal(0),Decimal(0),Decimal(0),set(),())
    return {'selected':list(chosen),'net':float(best[0]),'points':float(-best[2]),'fee':float(-best[1])}
