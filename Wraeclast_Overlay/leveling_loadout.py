"""Read explicitly level-labelled PoB loadouts. No inferred gem/item requirements."""
import re
import xml.etree.ElementTree as ET
from engine import pob_xml, active_set, item_label


def explicit_level(title):
    matches=re.findall(r'\b(?:level|lvl|nível|nivel|lv)\s*[:.-]?\s*(\d{1,3})\b',title or '',re.I)
    # Do not interpret ranges or multiple labels as a precise milestone.
    if len(matches)!=1 or re.search(r'\d\s*(?:[-–—/]|\ba\b|\bto\b)\s*\d',title or '',re.I):return None
    n=int(matches[0]);return n if 1<=n<=100 else None


def _sets(parent,tag,attr,level):
    if parent is None:return None,None,'ausente'
    rows=parent.findall(tag)
    labelled=[(explicit_level(r.get('title')),r) for r in rows]
    labelled=[(n,r) for n,r in labelled if n is not None]
    if not labelled:
        active=active_set(parent,tag,attr)
        return active,None,'ativo sem nível explícito' if active is not None else 'conjunto ativo ambíguo ou ausente'
    levels=sorted({n for n,r in labelled})
    before=[n for n in levels if n<=level];after=[n for n in levels if n>level]
    def unique(n):
        matches=[r for k,r in labelled if k==n]
        return matches[0] if len(matches)==1 else None
    current=unique(before[-1]) if before else None
    upcoming=unique(after[0]) if after else None
    notes=[]
    if not before:notes.append('nenhum estágio até o nível atual')
    elif current is None:notes.append('estágio atual ambíguo')
    if after and upcoming is None:notes.append('próximo estágio ambíguo')
    return current,upcoming,'; '.join(notes) or 'níveis explícitos no título'


def _gear(row,items):
    if row is None:return None
    out={};seen=set()
    for s in row.findall('Slot'):
        name=s.get('name');key=s.get('itemId')
        if not name or name in seen:raise ValueError('Slot ausente ou duplicado no conjunto')
        seen.add(name)
        if key in (None,'0',''):continue
        if key not in items:raise ValueError('Item referenciado ausente: '+str(key))
        out[name]=items[key]
    return out


def _gems(row):
    if row is None:return None
    groups=[]
    for skill in row.findall('Skill'):
        if skill.get('enabled','true')=='false':continue
        gems=[]
        for gem in skill.findall('Gem'):
            if gem.get('enabled','true')=='false':continue
            name=gem.get('nameSpec') or gem.get('skillId') or gem.get('gemId') or '?'
            details=[f'{label} {gem.get(key)}' for key,label in [('level','gem lvl'),('quality','quality')] if gem.get(key)]
            gems.append(name+(' ('+', '.join(details)+')' if details else ''))
        if gems:groups.append(' + '.join(gems))
    return groups


def loadout(raw,level):
    if type(level) is not int or not 1<=level<=100:raise ValueError('Nível de 1 a 100')
    root=ET.fromstring(pob_xml(raw))
    if root.tag!='PathOfBuilding':raise ValueError('Não é PoB')
    items={}
    for item in root.findall('./Items/Item'):
        key=item.get('id')
        if not key or key in items:raise ValueError('ID de item ausente ou duplicado')
        items[key]=(item.text or '').strip()
    a,b,gn=_sets(root.find('Items'),'ItemSet','activeItemSet',level)
    c,d,sn=_sets(root.find('Skills'),'SkillSet','activeSkillSet',level)
    gear,upcoming=_gear(a,items),_gear(b,items)
    changes=[]
    if gear is not None and upcoming is not None:
        for slot in sorted(gear.keys()|upcoming.keys()):
            if gear.get(slot)!=upcoming.get(slot):changes.append((slot,gear.get(slot),upcoming.get(slot)))
    return dict(gear=gear,next_gear=upcoming,gems=_gems(c),next_gems=_gems(d),changes=changes,gear_note=gn,gem_note=sn,
                gear_title=a.get('title','Ativo') if a is not None else None,next_gear_title=b.get('title') if b is not None else None,
                gem_title=c.get('title','Ativo') if c is not None else None,next_gem_title=d.get('title') if d is not None else None)


def report(raw,level):
    x=loadout(raw,level);lines=['EQUIPAMENTOS E GEMAS DO POB — referência, não inventário real.',
        'Conjuntos associados apenas por nível explícito no título; níveis de gema não são requisitos do personagem.']
    for field,title,note in [('gear','Equipamentos','gear_note'),('gems','Gemas','gem_note')]:
        lines+=['',title+' • '+x[note]]
        for prefix in ('','next_'):
            key=prefix+field;name=x[prefix+('gear_title' if field=='gear' else 'gem_title')]
            data=x[key]
            if data is None:continue
            lines.append(('Próximo: ' if prefix else 'Referência: ')+(name or 'Sem título'))
            lines.extend([f'{slot}: {item_label(text)}' for slot,text in data.items()] if field=='gear' else data)
            if not data:lines.append('(conjunto vazio)')
    if x['changes']:
        lines+=['','Transições de equipamentos (texto completo comparado):']
        for slot,old,new in x['changes']:lines.append(f'{slot}: {item_label(old) if old else "vazio"} → {item_label(new) if new else "vazio"}')
    lines+=['','Confirme requisitos, disponibilidade, orçamento e desempenho no PoB. Não há recomendação automática de compra.']
    return '\n'.join(lines)
