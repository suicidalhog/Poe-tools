"""Session-scoped CLI metric adapter. Never mix saved and calculated data."""
import math,time
import intelligence as bi

ALIASES={'strength':'Str','dexterity':'Dex','intelligence':'Int','full_dps':'FullDPS','total_ehp':'TotalEHP','life':'Life','energy_shield':'EnergyShield','ES':'EnergyShield','mana':'Mana','spirit':'Spirit','fire_resist':'FireResist','cold_resist':'ColdResist','lightning_resist':'LightningResist','chaos_resist':'ChaosResist'}

def metrics(obj):
    # Explicit supported shapes only. Do not recursively pick metrics from unrelated scenarios.
    if not isinstance(obj,dict):return {}
    sources=[obj]+[obj[k] for k in ('stats','metrics') if isinstance(obj.get(k),dict)]
    out={}; conflicts=set()
    for source in sources:
        for k,v in source.items():
            key=ALIASES.get(k,k)
            if key not in bi.METRICS or isinstance(v,bool) or not isinstance(v,(float,int)):continue
            if not math.isfinite(v) or (v<0 and not key.endswith('Resist')):continue
            if key in out and out[key]!=v:conflicts.add(key)
            out[key]=v
    for key in conflicts:out.pop(key,None)
    # A complete DPS/EHP pair is needed; an unknown schema remains raw output only.
    return out if {'FullDPS','TotalEHP'}<=out.keys() else {}

def record(profile,raw,obj,now=None):
    values=metrics(obj)
    if not values:return None
    return {'profile':profile,'hash':bi.snapshot(raw)['hash'],'stats':values,'at':time.time() if now is None else now}

def current(value,profile,raw,now=None):
    if not value or not raw or value.get('profile')!=profile:return None
    try:
        age=(time.time() if now is None else now)-value['at']
        if not 0<=age<=3600 or bi.snapshot(raw)['hash']!=value['hash']:return None
        return value['stats']
    except (ValueError,TypeError,KeyError):return None
