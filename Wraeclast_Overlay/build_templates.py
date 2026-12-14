"""Explicit named recipes over a single PoB; no fabricated components or metrics."""
import build_mix as bm
import build_variants as bv


def draft(raw,game,league):
    if game not in ('PoE 1','PoE 2') or not isinstance(league,str) or not league.strip():raise ValueError('Escopo inválido')
    info,opts=bm._discover(raw)
    first=next(iter(opts),None)
    tree=next((r['id'] for r in info['trees'] if not r['active']),None) if first is None else None
    return {'schema_version':1,'game':game,'league':league,'source_fingerprint':bv.fingerprint(raw),'patch':info['patch'],'recipes':[{'name':'Variante 1 — revisar','options':[first] if first else [],'tree':tree}]}


def generate(raw,doc,game,league,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme os templates e revise cada candidato no motor real.')
    info,opts=bm._discover(raw)
    if not isinstance(doc,dict) or set(doc)!={'schema_version','game','league','source_fingerprint','patch','recipes'} or type(doc['schema_version']) is not int or doc['schema_version']!=1:raise ValueError('Formato de template inválido')
    if (doc['game'],doc['league'],doc['source_fingerprint'],doc['patch'])!=(game,league,bv.fingerprint(raw),info['patch']):raise ValueError('Template de outro escopo, patch ou estrutura PoB; gere um novo rascunho.')
    if not isinstance(doc['recipes'],list) or not 1<=len(doc['recipes'])<bv.MAX_VARIANTS:raise ValueError('Informe 1 a 11 receitas explícitas')
    choices=[(None,[],None)];names=set();seen=set();trees={r['id'] for r in info['trees']};active=next(r['id'] for r in info['trees'] if r['active'])
    for r in doc['recipes']:
        if not isinstance(r,dict) or set(r)!={'name','options','tree'}:raise ValueError('Receita inválida')
        name=r['name'];ids=r['options'];tree=r['tree']
        if not isinstance(name,str) or not name.strip() or len(name)>100 or '\n' in name or name.strip().casefold() in names:raise ValueError('Nome de receita inválido ou repetido')
        names.add(name.strip().casefold())
        if not isinstance(ids,list) or len(ids)>bm.MAX_OPTIONS or any(not isinstance(i,str) or i not in opts for i in ids) or len(set(ids))!=len(ids):raise ValueError('Opções desconhecidas ou repetidas')
        if tree is not None and (not isinstance(tree,str) or tree not in trees):raise ValueError('Árvore incompatível')
        edits=[opts[i] for i in ids]
        if len({o['key'] for o in edits})!=len(edits):raise ValueError('Alternativas do mesmo componente são mutuamente exclusivas')
        key=(tuple(sorted(ids)),tree or active)
        if key in seen or (not ids and key[1]==active):raise ValueError('Receita repetida ou igual à referência')
        seen.add(key);choices.append((name.strip(),edits,tree))
    rows=bm._assemble(raw,info,choices)
    if len(rows)!=len(choices):raise ValueError('Receitas geraram estruturas duplicadas')
    for row in rows[1:]:row['template_name']=row['name'].removeprefix('Experimental: ')
    return rows
