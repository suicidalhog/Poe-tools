"""Build snapshots and upgrade ranking. No game interaction or synthetic DPS."""
import math, hashlib, re, json, datetime, xml.etree.ElementTree as ET
from engine import pob_xml
METRICS={'Str':'Strength','Dex':'Dexterity','Int':'Intelligence','FullDPS':'Full DPS','TotalEHP':'EHP','Life':'Vida','EnergyShield':'Energy Shield','Mana':'Mana','Spirit':'Spirit','FireResist':'Res. fogo','ColdResist':'Res. gelo','LightningResist':'Res. raio','ChaosResist':'Res. caos','PhysicalMaximumHitTaken':'Max hit físico','FireMaximumHitTaken':'Max hit fogo','ColdMaximumHitTaken':'Max hit gelo','LightningMaximumHitTaken':'Max hit raio','ChaosMaximumHitTaken':'Max hit caos','CombinedDPS':'Combined DPS'}

def number(value):
    n=float(str(value).replace(',','.'))
    if not math.isfinite(n): raise ValueError('Valor não finito')
    return n

def snapshot(raw):
    xml=pob_xml(raw); root=ET.fromstring(xml)
    if root.tag!='PathOfBuilding': raise ValueError('XML PoB inválido')
    b=root.find('Build')
    if b is None: raise ValueError('XML sem seção Build')
    stats={}; conflicts=set()
    for e in b.findall('PlayerStat'):
        key=e.get('stat')
        if key not in METRICS: continue
        try: v=number(e.get('value'))
        except (TypeError,ValueError): continue
        if key in stats and stats[key]!=v: conflicts.add(key)
        stats[key]=v
    for key in conflicts: stats.pop(key,None)
    config=root.find('Config')
    signature=hashlib.sha256(ET.tostring(config) if config is not None else b'').hexdigest() if config is not None else None
    trees=root.find('Tree'); active=trees.get('activeSpec') if trees is not None else None
    specs=root.findall('./Tree/Spec');chosen=None
    # PoB TreeTab saves the 1-based position, not an ItemSet-style id.
    # Refuse malformed positions and conflicting explicit IDs in legacy exports.
    if active is None and len(specs)==1:chosen=specs[0]
    elif active is not None and re.fullmatch(r'[1-9][0-9]{0,3}',active):
        n=int(active)
        if n<=len(specs):
            matches=[s for s in specs if s.get('id')==active]
            if not matches or len(matches)==1 and matches[0] is specs[n-1]:chosen=specs[n-1]
    patch=chosen.get('treeVersion','') if chosen is not None else ''
    return {'hash':hashlib.sha256(xml.encode()).hexdigest(),'class':b.get('className','?'),'asc':b.get('ascendClassName','?'),'level':b.get('level','?'),'patch':patch,'config':signature,'stats':stats}

def deltas(a,b):
    return {k:(a['stats'][k],b['stats'][k],b['stats'][k]-a['stats'][k],(b['stats'][k]/a['stats'][k]-1)*100 if a['stats'][k]>0 else None) for k in METRICS if k in a['stats'] and k in b['stats']}

def compare_warnings(a,b):
    warnings=[]
    for k in ('class','asc','level','patch','config'):
        if not a.get(k) or not b.get(k) or a[k]=='?' or b[k]=='?': warnings.append(k+' não confirmado')
        elif a[k]!=b[k]: warnings.append(k+' diferente')
    return warnings

def candidate(raw,base,label,cost,confirmed):
    cost=number(cost)
    if cost<=0: raise ValueError('Preço precisa ser maior que zero')
    label=label.strip()[:120]
    if not label: raise ValueError('Informe um nome para o upgrade')
    snap=snapshot(raw)
    if any(w.endswith('diferente') for w in compare_warnings(base,snap)): raise ValueError('Configuração ou personagem divergente')
    if snap['hash']==base['hash']: raise ValueError('O arquivo é idêntico à referência')
    return {'name':label,'cost':cost,'baseline':base['hash'],'snapshot':snap,'confirmed':bool(confirmed),'date':datetime.datetime.now().isoformat(timespec='seconds')}

def rank(base,entries,budget,objective):
    budget=number(budget)
    if budget<0 or objective not in ('DPS','EHP','Balanceado'): raise ValueError('Filtro inválido')
    rows=[]
    for e in entries:
        if e['baseline']!=base['hash'] or e['cost']>budget or not e['confirmed']: continue
        d=deltas(base,e['snapshot']); dp=d.get('FullDPS',(0,0,0,None))[3]; hp=d.get('TotalEHP',(0,0,0,None))[3]
        # For balanced both metrics are required. Never treat unknown as zero.
        score=dp if objective=='DPS' else hp if objective=='EHP' else (dp+hp)/2 if dp is not None and hp is not None else None
        if score is None or not math.isfinite(score) or score<=0: continue
        rows.append((score/e['cost'],e,dp,hp))
    return sorted(rows,key=lambda x:x[0],reverse=True)

def cli_commands(game,action,path,key,slot='',itemfile=None):
    if game=='PoE 1':
        if action=='status': return [['--offline','status','--json']]
        commands={'stats':['summary'],'audit':['audit'],'eval':['item','try','--slot',slot,'--file',str(itemfile)],'supports':['rank-gems','--add-link','--top','15'],'weights':['weights'],'nodes':['tree','rank-wheels'],'gaps':['diagnose','--section','gaps'],'regex':['map-regex']}
        if action not in commands: raise ValueError('Ação indisponível no motor PoE 1')
        return [['--offline','load','@'+str(path),'--target',key,'--json'],['--offline',*commands[action],'--target',key,'--json']]
    if game!='PoE 2': raise ValueError('Jogo inválido')
    if action=='status': return [['--help']]
    commands={'stats':['stats'],'audit':['audit'],'eval':['eval-item','--equip-slot',slot,'--item-text',itemfile.read_text(encoding='utf-8') if action=='eval' and itemfile else ''],'supports':['supports'],'weights':['weights','--equip-slot',slot],'nodes':['nodes','--top','10'],'gaps':['fix-gaps'],'spirit':['spirit'],'runes':['runes'],'ablate':['ablate','--top','10']}
    if action not in commands: raise ValueError('Ação indisponível no motor PoE 2')
    return [['pob','load',str(path),'--slot',key,'--json'],['pob',*commands[action],'--slot',key,'--json']]

def farm_summary(entries):
    minutes=sum(e['minutes'] for e in entries); revenue=sum(e['loot'] for e in entries); cost=sum(e['cost'] for e in entries); profit=revenue-cost
    return minutes,revenue,cost,profit,profit*60/minutes if minutes else None

def farm_entry(name,minutes,loot,cost):
    m,l,c=map(number,(minutes,loot,cost))
    if m<=0 or min(l,c)<0 or not name.strip(): raise ValueError('Informe atividade, minutos > 0 e valores não negativos')
    return {'name':name.strip()[:120],'minutes':m,'loot':l,'cost':c,'date':datetime.datetime.now().isoformat(timespec='seconds')}
