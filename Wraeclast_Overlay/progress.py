"""Conservative offline progression and map assessment."""
import re, unicodedata, collections, math
from engine import pob_xml
import xml.etree.ElementTree as ET

def fold(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))

def stages(raw):
    root=ET.fromstring(pob_xml(raw));out=[]
    if root.tag!='PathOfBuilding':raise ValueError('Não é PoB')
    from leveling_loadout import explicit_level
    for s in root.findall('./Tree/Spec'):
        title=s.get('title','Sem título');level=explicit_level(title)
        nodes=[n.strip() for n in s.get('nodes','').split(',') if n.strip().isdigit()]
        out.append({'title':title,'level':level,'version':s.get('treeVersion',''),'nodes':list(dict.fromkeys(nodes)),'url':s.findtext('URL','')})
    return sorted(out,key=lambda x:x['level'] if x['level'] is not None else 999)

def stage_report(raw,level):
    if not 1<=level<=100:raise ValueError('Nível de 1 a 100')
    specs=stages(raw);lines=['Árvores EXATAS do PoB; nível somente quando explícito no título.','Nenhuma árvore é gerada ou interpolada automaticamente.','']
    known=[s for s in specs if s['level'] is not None]
    before=[s for s in known if s['level']<=level];after=[s for s in known if s['level']>level]
    for candidates,selected,label in [(before,before[-1] if before else None,'Estágio de referência'),(after,after[0] if after else None,'Próximo estágio')]:
        if selected is not None:
            same=[x for x in candidates if x['level']==selected['level']]
            lines.append(label+': '+(selected['title'] if len(same)==1 else 'ambíguo — escolha manualmente no PoB'))
    if not known:lines.append('Não há níveis explícitos nos títulos. Confira os conjuntos no PoB.')
    for s in specs:
        lines.append(f"{s['title']} | nível {s['level'] or '?'} | versão {s['version'] or '?'} | {len(s['nodes'])} IDs")
        if s['url']:lines.append(s['url'])
        lines.append('IDs: '+', '.join(s['nodes']))
    from leveling_loadout import report
    lines+=['',report(raw,level)]
    return '\n'.join(lines)

def log_events(text,char):
    area=None;level=None
    for line in text.splitlines():
        m=re.search(r'(?:You have entered|Voce entrou em|Você entrou em)\s+(.+?)\.?\s*$',line,re.I)
        if m:area=m[1].strip()
        m=re.search(r'\b'+re.escape(char)+r' \([^\r\n)]*\) (?:is now level|agora esta no nivel|agora está no nível)\s+(\d{1,3})\b',line,re.I) if char else None
        if m and 1<=int(m[1])<=100:level=int(m[1])
    return area,level

class LogTail:
    def __init__(self):self.path=None;self.pos=0;self.partial=b''
    def read(self,path,char):
        path=str(path)
        with open(path,'rb') as f:
            f.seek(0,2);size=f.tell()
            if path!=self.path or size<self.pos:self.path=path;self.pos=size;self.partial=b'';return None,None
            if size-self.pos>262144:self.pos=size;self.partial=b'';return None,None
            f.seek(self.pos);raw=f.read(262144);self.pos=f.tell()
        buf=self.partial+raw;parts=buf.split(b'\n');self.partial=parts.pop()[-16384:]
        return log_events(b'\n'.join(parts).decode('utf-8',errors='replace'),char)

def atlas_rank(entries):
    groups=collections.defaultdict(list)
    for e in entries:groups[e['name']].append(e)
    out=[]
    for name,arr in groups.items():
        m=sum(e['minutes'] for e in arr);p=sum(e['loot']-e['cost'] for e in arr)
        if m>0:out.append((name,len(arr),m,p,60*p/m))
    return sorted(out,key=lambda x:x[-1],reverse=True)

# Text heuristics, NOT a complete patch-specific modifier database.
RULES=[('reflect elemental','Reflexão elemental',r'reflect\w*.*elemental damage|elemental damage.*reflect|reflet\w*.*dano elemental|dano elemental.*reflet','elemental'),('reflect physical','Reflexão física',r'reflect\w*.*physical damage|physical damage.*reflect|reflet\w*.*dano fisico|dano fisico.*reflet','physical'),('no regen','Sem regeneração',r'cannot regenerate|no regeneration|nao podem regenerar|nao pode regenerar|sem regeneracao','regen'),('no leech','Sem leech',r'cannot leech|nao podem drenar|nao pode drenar','leech'),('max res','Redução de resistência máxima',r'(?:-|reduced|lower|menos).*maximum resist|(?:-|reduz|menos).*resistencias? maximas?','always'),('recovery','Recuperação reduzida',r'(?:less|reduced).*recovery rate|(?:menos|reduz).*taxa de recuperacao','always'),('extra damage','Dano adicional',r'extra.*(?:damage|dano)|(?:damage|dano).*extra|increased monster damage|dano aumentado dos monstros','always'),('crit','Críticos',r'monsters.*critical|critical.*monsters|monstros.*critic','always')]
def map_inspect(raw,flags,custom=''):
    if not raw.strip():raise ValueError('Cole um mapa ou waystone')
    if len(raw)>100000:raise ValueError('Texto excessivo')
    hits=[]
    for line in raw.splitlines():
        text=fold(line)
        for _,label,pattern,dep in RULES:
            if re.search(pattern,text):hits.append(('RISCO' if dep=='always' or flags.get(dep) else 'REVISAR',label,line.strip()))
        for term in custom.splitlines():
            if term.strip() and fold(term.strip()) in text:hits.append(('RISCO','Regra personalizada',line.strip()));break
    return list(dict.fromkeys(hits))

def account_report(ch):
    """Summarize actual server snapshot; no inference or writeback to build."""
    lines=['SNAPSHOT GGG (não é PoB recalculado)',f"{ch.get('name','?')} | {ch.get('class','?')} | nível {ch.get('level','?')} | {ch.get('league','?')}"]
    meta=ch.get('metadata');lines.append('Versão: '+str(meta.get('version','?') if isinstance(meta,dict) else '?'))
    for key,title in [('equipment','Equipamentos'),('skills','Gemas/habilidades'),('inventory','Inventário')]:
        arr=ch.get(key)
        if not isinstance(arr,list):lines.append(title+': indisponível');continue
        lines.append(title+': '+str(len(arr)))
        for item in arr[:100]:
            if isinstance(item,dict):lines.append('  '+str(item.get('inventoryId',''))+' | '+str(item.get('name',''))+' '+str(item.get('typeLine',''))+' | ilvl '+str(item.get('ilvl','?')))
    ps=ch.get('passives')
    if isinstance(ps,dict):
        hashes=ps.get('hashes');quests=ps.get('quest_stats');lines.append('Passivas retornadas: '+str(len(hashes)) if isinstance(hashes,list) else 'Passivas indisponíveis')
        if isinstance(quests,list):lines+=['Recompensas de quests retornadas (IDs; não são checklist completo)']+[str(x) for x in quests[:200]]
    return '\n'.join(lines)
