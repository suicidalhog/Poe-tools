"""Conservative reverse translation of explicit PoB text using imported RePoE rules.
Only literal positive integer translations without handlers; suggestions require review.
No network, no guessing stat IDs, no inference of actual rolls or special operations.
"""
import re,json
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
from time import monotonic
from craft_pool import resolve_base,pool
from craft_sequence import SearchLimit

@dataclass(frozen=True)
class Proposal:
    base:str
    item_class:str
    goals:tuple
    accepted:tuple
    unresolved:tuple
    skipped:int
    digest:str


def read_rules(path):
    with Path(path).open('rb') as f: raw=f.read(32*1024*1024+1)
    if len(raw)>32*1024*1024:raise ValueError('Arquivo de traduções excede 32 MiB.')
    return json.loads(raw),sha256(raw).hexdigest()


def explicit_lines(raw):
    if not isinstance(raw,str) or not 0<len(raw)<=30000:raise ValueError('Texto PoB ausente ou excessivo.')
    lines=[s.strip() for s in raw.splitlines() if s.strip()]
    if len(lines)<4 or lines[0].casefold()!='rarity: rare':raise ValueError('Apenas texto PoB Rare em inglês.')
    if any(re.search(r'\b(corrupted|mirrored|fractured|synthesised|veiled|influence)\b',s,re.I) for s in lines):raise ValueError('Estado especial não suportado; revise manualmente.')
    marks=[i for i,s in enumerate(lines) if re.fullmatch(r'Implicits: [0-9]+',s)]
    if len(marks)!=1 or marks[0]<3:raise ValueError('Contagem explícita Implicits do PoB necessária; sem inferência por separadores.')
    i=marks[0];n=int(lines[i].split(':')[1]);start=i+1+n
    if n>20 or start>=len(lines):raise ValueError('Contagem de implícitos inválida ou sem afixos explícitos.')
    if len(lines[start:])>40:raise ValueError('Mais de 40 linhas explícitas; revisão manual.')
    return lines[2],tuple(lines[start:])


def compile_rule(ids,row):
    n=len(ids)
    if not isinstance(row,dict) or row.get('is_markup') or row.get('reminder_text'):return None
    fmt=row.get('format');conds=row.get('condition');handlers=row.get('index_handlers');s=row.get('string')
    if not all(isinstance(x,list) and len(x)==n for x in (fmt,conds,handlers)) or any(x not in ('#','+#') for x in fmt) or any(x!=[] for x in handlers):return None
    if not isinstance(s,str) or not 1<=len(s)<=300 or '\n' in s:return None
    if any(not isinstance(c,dict) or set(c)-{'min','max'} or any(type(v) is not int for v in c.values()) for c in conds):return None
    parts=[];last=0;seen=set()
    for m in re.finditer(r'\{(\d+)\}',s):
        i=int(m.group(1));lit=s[last:m.start()]
        if i>=n or i in seen or '{' in lit or '}' in lit:return None
        seen.add(i);parts.append(re.escape(lit));parts.append(('\\+' if fmt[i]=='+#' else '')+fr'(?P<v{i}>[0-9]{{1,7}})');last=m.end()
    tail=s[last:]
    if seen!=set(range(n)) or '{' in tail or '}' in tail:return None
    parts.append(re.escape(tail))
    return re.compile(''.join(parts),re.I),conds


def propose(raw,bases,mods,rules,digest,*,locale='English',ilvl=100,cancel=None,timeout=10):
    if not 0<timeout<=30:raise ValueError('Limite de tempo inválido.')
    if locale not in ('English','Portuguese') or not isinstance(rules,list) or len(rules)>100000:raise ValueError('Schema RePoE ou idioma inválido.')
    if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):raise ValueError('Hash de traduções inválido.')
    name,lines=explicit_lines(raw);key,base=resolve_base(bases,name)
    available={s for a in pool(bases,mods,key,ilvl,()) for s,_,_ in a.stats}
    start=monotonic();matches=[set() for _ in lines];skipped=0
    def check():
        if (cancel is not None and cancel.is_set()) or monotonic()-start>timeout:raise SearchLimit('Tradução cancelada ou tempo excedido; sem proposta parcial.')
    for entry in rules:
        check()
        if not isinstance(entry,dict):raise ValueError('Entrada de tradução inválida.')
        ids=entry.get('ids');rows=entry.get(locale,[])
        if not isinstance(ids,list) or not 1<=len(ids)<=16 or any(not isinstance(x,str) or not x or len(x)>200 for x in ids) or len(set(ids))!=len(ids) or not isinstance(rows,list):raise ValueError('IDs ou traduções inválidos.')
        for row in rows:
            check();compiled=compile_rule(ids,row)
            if compiled is None:skipped+=1;continue
            pat,conds=compiled
            for j,line in enumerate(lines):
                # PoB annotations, roll ranges, alternate variants and special modifiers require manual review.
                if '{' in line or '}' in line:continue
                m=pat.fullmatch(line)
                if not m:continue
                values=[int(m.group(f'v{i}')) for i in range(len(ids))]
                if any(v<=0 or v<c.get('min',v) or v>c.get('max',v) for v,c in zip(values,conds)):continue
                matches[j].add(tuple(sorted(zip(ids,values))))
    accepted=[];unresolved=[]
    for line,found in zip(lines,matches):
        if len(found)!=1:unresolved.append((line,'Ambíguo' if found else 'Sem tradução simples (ou anotação/range)'));continue
        pairs=next(iter(found))
        if any(k not in available for k,v in pairs):unresolved.append((line,'Stat fora do pool ordinário da base/ilvl'));continue
        accepted.append((line,pairs))
    counts={}
    for _,pairs in accepted:
        for k,v in pairs:counts[k]=counts.get(k,0)+1
    # Duplicate stat lines may represent sums or separate contributions; do not silently combine.
    clean=[]
    for line,pairs in accepted:
        if any(counts[k]>1 for k,v in pairs):unresolved.append((line,'Stat repetido; soma/roll exige revisão.'))
        else:clean.append((line,pairs))
    goals=tuple(sorted(pair for _,pairs in clean for pair in pairs))
    if len(goals)>8:raise ValueError('Mais de 8 metas propostas; selecione manualmente.')
    return Proposal(key,base['item_class'],goals,tuple(clean),tuple(unresolved),skipped,digest)


def report(p):
    return '\n'.join(['Proposta parcial de metas — confirme cada linha antes de usar.',f'Base: {p.base} | classe: {p.item_class} | traduções SHA256: {p.digest}', 'Não certifica patch, tiers, rolls, soma ou cobertura total. Linhas especiais/ranges ficam de fora.',*[f'{line} → '+', '.join(f'{k};{v}' for k,v in pairs) for line,pairs in p.accepted], 'Pendências:',*[f'{line} → {why}' for line,why in p.unresolved],f'Regras fora do subconjunto suportado: {p.skipped}'])
