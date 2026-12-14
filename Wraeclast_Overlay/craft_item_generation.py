"""Experimental minimum-roll PoB item text from a bounded ordinary-affix blueprint.
No copied engine code. No implicit, socket, quality or special-state synthesis.
Only a conservative subset of English stat translations, confirmed by the user.
"""
import re
from time import monotonic
from collections import defaultdict
from craft_goal_import import compile_rule, explicit_lines
from craft_pool import resolve_base
from craft_sequence import SearchLimit
import craft_blueprints as cb
import build_variants as bv
import build_mix as bm
from engine import active_set

SLOT_SET=bm.SLOTS-frozenset(s for s in bm.SLOTS if s.startswith(('Flask','Charm')))


def generate(raw,slot,bases,mods,base,ilvl,goals,rules,digest,confirmed=False,*,cancel=None,timeout=15):
    if confirmed is not True:raise ValueError('Confirme origem autorizada, jogo, patch e revisão manual das traduções.')
    if not 0<timeout<=30 or not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):raise ValueError('Limites ou hash das traduções inválidos')
    start=monotonic();work=0
    def check():
        nonlocal work
        work+=1
        if work>2000000 or monotonic()-start>=timeout or (cancel is not None and cancel.is_set()):raise SearchLimit('Geração de itens cancelada ou limite excedido; sem lote parcial.')
    check();info=bv.inspect(raw);root=bv._root(raw);bv._validate_selected(root)
    items=root.find('Items');active=active_set(items,'ItemSet','activeItemSet');s=next((x for x in active.findall('Slot') if x.get('name')==slot),None)
    if slot not in SLOT_SET or s is None or list(s) or set(s.attrib)!={'name','itemId'}:raise ValueError('Slot ordinário sem metadados adicionais necessário.')
    old=next((x for x in items.findall('Item') if x.get('id')==s.get('itemId')),None)
    if old is None or list(old) or set(old.attrib)!={'id'}:raise ValueError('Item de referência simples necessário.')
    name,_=explicit_lines(old.text or '')
    key,record=resolve_base(bases,base.strip());oldkey,_=resolve_base(bases,name)
    label=record.get('name')
    if oldkey!=key or not isinstance(label,str) or label!=name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 '\-]{0,99}",label):raise ValueError('Use a mesma base inglesa inequívoca do slot ativo.')
    if sum(isinstance(v,dict) and str(v.get('name','')).casefold()==label.casefold() for v in bases.values())!=1:raise ValueError('Nome de base ambíguo')
    if record.get('implicits')!=[] or not re.search(r'^Implicits: 0\s*$',old.text or '',re.M):raise ValueError('Geração limitada a bases sem implícitos.')
    blueprint=cb.design(bases,mods,key,ilvl,goals,True,cancel=cancel,timeout=min(8,max(.001,timeout-(monotonic()-start))))
    # Compile simple translations once. Do not assume all PoB rules are supported.
    if not isinstance(rules,list) or len(rules)>100000:raise ValueError('Schema RePoE inválido')
    compiled=[];byid=defaultdict(list);skipped=0
    for entry in rules:
        check()
        if not isinstance(entry,dict):raise ValueError('Entrada de tradução inválida')
        ids=entry.get('ids');rr=entry.get('English',[])
        if not isinstance(ids,list) or not 1<=len(ids)<=16 or any(not isinstance(x,str) or not x or len(x)>200 for x in ids) or len(set(ids))!=len(ids) or not isinstance(rr,list):raise ValueError('IDs ou traduções inválidos')
        for row in rr:
            check();c=compile_rule(ids,row)
            if c is None:skipped+=1;continue
            entry=(tuple(ids),row,c);compiled.append(entry)
            for k in ids:byid[k].append(entry)
    def translate(stats):
        # Each affix must have one unambiguous partition into translation groups.
        # Duplicated IDs across affixes are rejected before calling this function.
        values={x['id']:x['min'] for x in stats}
        if not values or len(values)!=len(stats) or any(type(v) is not int or not 1<=v<=9999999 for v in values.values()):raise ValueError('Stat ausente, repetido ou mínimo não positivo no subconjunto suportado')
        solutions=set()
        def walk(left,lines):
            check()
            if len(solutions)>1:return
            if not left:solutions.add(tuple(sorted(lines)));return
            for ids,row,(pat,conds) in byid.get(min(left),()):
                check()
                if not set(ids)<=left:continue
                vv=[values[k] for k in ids]
                if any(v<c.get('min',v) or v>c.get('max',v) for v,c in zip(vv,conds)):continue
                line=row['string'].format(*[('+' if fmt=='+#' else '')+str(v) for fmt,v in zip(row['format'],vv)])
                if not pat.fullmatch(line) or not line.strip() or line!=line.strip() or any(ord(c)<32 for c in line) or ':' in line or re.search(r'\b(corrupted|mirrored|fractured|synthesised|veiled|influence)\b',line,re.I):continue
                walk(left-set(ids),(*lines,line))
        walk(set(values),())
        if len(solutions)!=1:raise ValueError('Sem partição de tradução simples única para o afixo')
        lines=next(iter(solutions))
        reverse={}
        for line in lines:
            matches=set()
            for ids,row,(pat,conds) in compiled:
                check();m=pat.fullmatch(line)
                if not m:continue
                vv=[int(m.group(f'v{i}')) for i in range(len(ids))]
                if any(v<=0 or v<c.get('min',v) or v>c.get('max',v) for v,c in zip(vv,conds)):continue
                matches.add(tuple(sorted(zip(ids,vv))))
            if len(matches)!=1:raise ValueError('Linha gerada ambígua na tradução inversa')
            for k,v in next(iter(matches)):
                if k in reverse:raise ValueError('Stat repetido na tradução inversa')
                reverse[k]=v
        if reverse!=values:raise ValueError('Tradução inversa não reproduz os mínimos')
        return lines
    choices=[(None,[],None)];accepted=[];rejected=[];seen=set()
    for i,d in enumerate(blueprint['designs'][:11],1):
        check()
        try:
            stats=[v['id'] for a in d['affixes'] for v in a['stats']]
            if len(set(stats))!=len(stats):raise ValueError('Stats repetidos entre afixos; soma não suportada')
            lines=tuple(line for a in d['affixes'] for line in translate(a['stats']))
            if len(lines)>40 or len(set(lines))!=len(lines):raise ValueError('Linhas repetidas ou excessivas')
            text='\n'.join(('Rarity: Rare','Wraeclast Experimental',label,f'Item Level: {ilvl}','Implicits: 0',*lines))
            explicit_lines(text)
            if text in seen:raise ValueError('Texto duplicado de outro projeto (tiers não distinguíveis)')
            seen.add(text);source='Blueprint mínimo '+digest[:16]+' | '+','.join(d['order'])
            choices.append((f'Projeto craft {i}: {label}',[dict(kind='external_item',target=slot,payload=text,source=source[:400],label=f'{slot}: {label} projeto {i}')],None));accepted.append(dict(index=i,order=d['order'],text=text))
        except ValueError as e:rejected.append((i,str(e)))
    check()
    rows=bm._assemble(raw,info,choices) if accepted else []
    return dict(rows=rows,accepted=accepted,rejected=rejected,digest=digest,skipped=skipped,count=blueprint['count'])


def report(r):
    return '\n'.join(['ITENS POB EXPERIMENTAIS — mínimos do catálogo',f"{len(r['accepted'])} itens distintos | {len(r['rejected'])} projetos recusados | {r['count']} projetos no modelo (até 11 avaliados)",f"Traduções SHA256: {r['digest']} | regras fora do subconjunto: {r['skipped']}",'Somente base igual à referência, sem implícitos. Não modela qualidade, sockets, runas, crafts especiais ou distribuição de rolls. Tradução inversa simples não prova interpretação pelo PoB. DPS/EHP e custo desconhecidos. Não é item adquirido nem receita. Confira no motor antes de comparar.',*[f"\nProjeto {a['index']} | IDs: {', '.join(a['order'])}\n{a['text']}" for a in r['accepted']],*[f"Recusado {i}: {why}" for i,why in r['rejected']]])
