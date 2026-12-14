"""Pure local helpers. No interaction with game process."""
import base64, zlib, re, math, xml.etree.ElementTree as ET
from urllib.parse import quote

MAX_XML=16_000_000

def pob_xml(raw):
    raw=raw.strip()
    if not raw.startswith('<'):
        if len(raw)>8_000_000: raise ValueError('Código muito grande')
        packed=base64.urlsafe_b64decode(raw+'='*(-len(raw)%4))
        d=zlib.decompressobj(); data=d.decompress(packed,MAX_XML+1)
        if len(data)>MAX_XML or not d.eof: raise ValueError('Código incompleto ou excessivo')
        raw=data.decode('utf-8-sig')
    if len(raw)>MAX_XML or re.search(r'<!DOCTYPE|<!ENTITY',raw,re.I): raise ValueError('XML não permitido')
    return raw

def active_set(parent, tag, attr):
    """Resolve explicit set id. Never silently select a different set."""
    if parent is None:return None
    sets=parent.findall(tag)
    if not sets:return parent
    active=parent.get(attr)
    if active is None:return sets[0] if len(sets)==1 else None
    matches=[s for s in sets if s.get('id')==active]
    return matches[0] if len(matches)==1 else None

def pob_load(raw):
    root=ET.fromstring(pob_xml(raw))
    if root.tag!='PathOfBuilding': raise ValueError('Não é um arquivo Path of Building')
    b=root.find('Build'); a=b.attrib if b is not None else {}
    items={i.get('id'): (i.text or '').strip() for i in root.findall('./Items/Item')}
    chosen=active_set(root.find('Items'),'ItemSet','activeItemSet')
    slots={s.get('name','?'):items[s.get('itemId')] for s in (chosen.findall('Slot') if chosen is not None else []) if s.get('itemId') in items}
    groups=[]
    skills=active_set(root.find('Skills'),'SkillSet','activeSkillSet')
    for skill in (skills.findall('Skill') if skills is not None else []):
        if skill.get('enabled','true')=='false':continue
        gems=[g.get('nameSpec') or g.get('skillId') or g.get('gemId') or '?' for g in skill.findall('Gem') if g.get('enabled','true')!='false']
        if gems: groups.append(' + '.join(gems))
    trees=[]
    for s in root.findall('./Tree/Spec'):
        nodes=s.get('nodes',''); url=s.findtext('URL',''); trees.append({'title':s.get('title') or 'Árvore sem título','nodes':nodes,'url':url,'version':s.get('treeVersion','')})
    warnings=[]
    if root.find('Items') is not None and chosen is None:warnings.append('Conjunto de equipamentos ativo não identificado; slots omitidos.')
    if root.find('Skills') is not None and skills is None:warnings.append('Conjunto de gemas ativo não identificado; grupos omitidos.')
    return {'class':a.get('className','?'),'asc':a.get('ascendClassName','?'),'level':a.get('level','?'),'slots':slots,'groups':groups,'trees':trees,'warnings':warnings}

def item_stats(raw):
    stats={}; names={'maximum life':'Vida','maximum mana':'Mana','fire resistance':'Res. fogo','cold resistance':'Res. gelo','lightning resistance':'Res. raio','chaos resistance':'Res. caos','all elemental resistances':'Res. elementais','movement speed':'Movimento','attack speed':'Vel. ataque','cast speed':'Vel. conjuração','strength':'Força','dexterity':'Destreza','intelligence':'Inteligência'}
    for line in raw.splitlines():
        l=line.strip().lower()
        if any(x in l for x in ('(enchant)','(implicit)','(rune)','(crafted)')): l=re.sub(r'\s*\([^)]*\)\s*$','',l)
        m=re.match(r'^([+-]?\d+(?:\.\d+)?)(%?) (increased |reduced |to )?(.+)$',l)
        if m:
            val=float(m[1]); val=-abs(val) if ' reduced ' in ' '+l+' ' else val
            key=names.get(m[4]);
            if key and m[2] and key not in ('Res. elementais','Res. fogo','Res. gelo','Res. raio','Res. caos','Movimento','Vel. ataque','Vel. conjuração'): key+=' (%)'
            if key and m[3] in ('increased ','reduced ') and key.startswith('Res.'): key+=' (aumento relativo)'
            if key=='Res. elementais':
                for k in ('Res. fogo','Res. gelo','Res. raio'): stats[k]=stats.get(k,0)+val
            elif key: stats[key]=stats.get(key,0)+val
        m=re.match(r'^(armour|evasion rating|energy shield|armadura|evasão|escudo de energia):\s*(\d+)',l)
        if m: stats[m[1]]=float(m[2])
    return stats

def item_label(raw):
    lines=[s.strip() for s in raw.splitlines() if s.strip()]; idx=next((i for i,l in enumerate(lines) if l.lower().startswith(('rarity:','raridade:'))),-1)
    return ' / '.join(s for s in lines[idx+1:idx+3] if s!='--------') if idx>=0 else (lines[0] if lines else 'Sem item')

def compare(old,new):
    a,b=item_stats(old),item_stats(new)
    return [(k,a.get(k,0),b.get(k,0),b.get(k,0)-a.get(k,0)) for k in sorted(a.keys()|b.keys())]

def craft(base,cost,p,market=0):
    if not all(math.isfinite(x) for x in (base,cost,p,market)) or min(base,cost,market)<0 or not 0<p<=1: raise ValueError('Valores inválidos; probabilidade > 0 e <= 100%')
    n=1 if p==1 else math.ceil(math.log(.05)/math.log1p(-p))
    return base+cost/p,n,base+n*cost

def regex_build(words):
    # literal alternatives, not arbitrary game syntax
    vals=[s.strip() for s in words.splitlines() if s.strip()]
    if not vals: raise ValueError('Insira pelo menos uma expressão')
    return '"'+ '|'.join(re.escape(s).replace(r'\ ',' ') for s in vals)+'"'

def trade_url(game,league):
    return 'https://www.pathofexile.com/trade'+('/search/'+quote(league,safe='') if game=='PoE 1' else '2/search/poe2/'+quote(league,safe=''))
