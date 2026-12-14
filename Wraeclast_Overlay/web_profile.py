"""Explicit portable, read-only build summary for Web Lab; no profile, tokens or raw XML."""
import json,math
from pathlib import Path
import intelligence as bi
import leveling_loadout as ll
from engine import item_label

MAX_BYTES=128*1024

def summary(raw,game,league,level):
    if game not in ('PoE 1','PoE 2') or not isinstance(league,str) or not 1<=len(league)<=100:raise ValueError('Escopo inválido')
    x=ll.loadout(raw,level);s=bi.snapshot(raw)
    def gear(value):return None if value is None else [{'slot':k[:120],'label':item_label(v)[:200]} for k,v in list(value.items())[:40]]
    def gems(value):return None if value is None else [v[:500] for v in value[:40]]
    stats={k:v for k,v in s['stats'].items() if k in ('FullDPS','TotalEHP','Life','EnergyShield') and math.isfinite(v) and 0<=v<=1e15}
    return {'schema_version':1,'kind':'wraeclast_build_summary','game':game,'league':league,'class':s['class'][:100],'asc':s['asc'][:100],'patch':s['patch'][:100],'level':level,'saved_stats':stats,'gear':gear(x['gear']),'next_gear':gear(x['next_gear']),'gems':gems(x['gems']),'next_gems':gems(x['next_gems']),'gear_note':x['gear_note'],'gem_note':x['gem_note'],'next_gear_title':(x['next_gear_title'] or '')[:100],'next_gem_title':(x['next_gem_title'] or '')[:100]}

def export(path,doc):
    data=json.dumps(doc,ensure_ascii=False,allow_nan=False,indent=2).encode('utf-8')
    if len(data)>MAX_BYTES:raise ValueError('Resumo excessivo')
    with Path(path).open('xb') as f:f.write(data)
