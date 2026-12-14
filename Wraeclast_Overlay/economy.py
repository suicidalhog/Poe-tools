"""Read public economy exports, no background network requests."""
import math
from urllib.parse import urlencode
BASE='https://poe.ninja/'
# Public exchange categories documented at https://poe.ninja/docs/api (2026-12-09).
CATEGORIES={'PoE 1':['Currency','Fragment','Runegraft','AllflameEmber','Tattoo','Omen','DjinnCoin','Ducat','EnshroudingCrystal','DivinationCard','Artifact','Oil','DeliriumOrb','Scarab','Astrolabe','Thread','Fossil','Resonator','Essence'],
            'PoE 2':['Currency','Fragments','Abyss','UncutGems','LineageSupportGems','Essences','SoulCores','Idols','Runes','Ritual','Expedition','Delirium','Breach','Verisium']}
def url(game,league=None,category='Currency'):
    prefix={'PoE 1':'poe1','PoE 2':'poe2'}[game]
    base=BASE+prefix+'/api/economy/'
    if league is None:return base+'leagues'
    if category not in CATEGORIES[game]:raise ValueError('Categoria inválida')
    return base+'exchange/current/overview?'+urlencode({'league':league,'type':category})
def leagues(obj):
    if not isinstance(obj,list):raise ValueError('JSON de ligas deve ser uma lista')
    result={}
    for x in obj:
        if not isinstance(x,dict) or not isinstance(x.get('id'),str) or not isinstance(x.get('name'),str):raise ValueError('Formato de ligas não reconhecido')
        result[x['name']]=x['id']
    if not result:raise ValueError('Lista vazia')
    return result
def prices(obj):
    if not isinstance(obj,dict) or not isinstance(obj.get('lines'),list) or not isinstance(obj.get('core'),dict):raise ValueError('Formato de exchange não reconhecido')
    unit=obj['core'].get('primary')
    if not isinstance(unit,str) or not unit:raise ValueError('Moeda de referência ausente')
    items=obj.get('items',obj['core'].get('items',[]))
    if isinstance(items,dict): names={k:(v.get('name') if isinstance(v,dict) else v) for k,v in items.items()}
    elif isinstance(items,list): names={x.get('id'):x.get('name') for x in items if isinstance(x,dict) and isinstance(x.get('id'),str)}
    else: names={}
    rows=[]
    for x in obj['lines']:
        if not isinstance(x,dict):continue
        rate=x.get('primaryValue'); ident=x.get('id')
        if isinstance(ident,str) and isinstance(rate,(int,float)) and not isinstance(rate,bool) and math.isfinite(rate) and rate>=0:
            rows.append((names.get(ident) or ident,rate,x.get('volumePrimaryValue')))
    if not rows:raise ValueError('Nenhum preço válido')
    return unit,rows
