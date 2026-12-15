"""Declared amulet recipes and coherent local market estimates."""
import json
from pathlib import Path
from collections import Counter
import market_quotes as mq
from market_history import text, scope
import lootcraft as lc

CATEGORIES={'PoE 1':'Oil','PoE 2':'Delirium'}
LIMIT=512*1024

def read_catalog(path, game, patch, confirmed=False):
    if confirmed is not True:raise ValueError('Confirme a origem autorizada e o patch.')
    with Path(path).open('rb') as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('Catálogo excede 512 KiB.')
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('Chave JSON duplicada.')
            out[k]=v
        return out
    return validate(json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique),game,patch)

def validate(doc,game,patch):
    if game not in CATEGORIES or not isinstance(doc,dict) or type(doc.get('schema')) is not int or doc['schema']!=1:raise ValueError('Catálogo incompatível.')
    if doc.get('game')!=game or doc.get('patch')!=text(patch,100):raise ValueError('Jogo ou patch incompatível.')
    source=text(doc.get('source'),300);rows=doc.get('recipes')
    if not isinstance(rows,list) or not 1<=len(rows)<=2000:raise ValueError('Informe 1 a 2000 receitas.')
    names=set();combinations=set();result=[];spellings={}
    for r in rows:
        if not isinstance(r,dict):raise ValueError('Receita inválida.')
        name=text(r.get('notable'),160);ingredients=r.get('ingredients')
        if not isinstance(ingredients,list) or len(ingredients)!=3:raise ValueError('Receita de amuleto exige três ingredientes.')
        ingredients=tuple(text(x,160) for x in ingredients);keys=tuple(x.casefold() for x in ingredients)
        for k,v in zip(keys,ingredients):
            if spellings.setdefault(k,v)!=v:raise ValueError('Grafia de ingrediente inconsistente.')
        combination=tuple(sorted(keys)) if game=='PoE 1' else keys
        if name.casefold() in names or combination in combinations:raise ValueError('Notável ou combinação ambígua.')
        names.add(name.casefold());combinations.add(combination);result.append((name,ingredients))
    return dict(game=game,patch=patch,source=source,recipes=tuple(result))

def estimate(catalog,db,game,league,patch,notable,budget,source=None,now=None):
    scope(game,league)
    if (catalog['game'],catalog['patch'])!=(game,patch):raise ValueError('Catálogo de outro jogo ou patch.')
    selected=[r for r in catalog['recipes'] if r[0].casefold()==text(notable,160).casefold()]
    if len(selected)!=1:raise ValueError('Notável exato não encontrado.')
    name,ingredients=selected[0];counts=Counter(ingredients);budget=lc.number(budget)
    result=dict(notable=name,ingredients=ingredients,counts=dict(counts),source=catalog['source'],budget=budget,quote=None,within=None)
    try:q=mq.material_basket(db,game,league,{(CATEGORIES[game],n):v for n,v in counts.items()},source,now)
    except ValueError as e:result['reason']=str(e);return result
    result.update(quote=q,within=q['total']<=budget,reason='')
    return result

def report(r):
    lines=[r['notable'],'Ordem declarada: '+' → '.join(r['ingredients']),'Origem declarada: '+r['source'],
           'Materiais: '+', '.join(f'{n} × {q}' for n,q in r['counts'].items())]
    q=r['quote']
    if q is None:lines.append('Preço desconhecido: '+r['reason'])
    else:
        lines.extend(f'{name}: {amount:g} × {price:g} = {total:g} {q["unit"]}' for _,name,amount,price,total in q['rows'])
        lines.append(f'Total estimado: {q["total"]:g} {q["unit"]}; orçamento: {r["budget"]:g} {q["unit"]}; '+('dentro' if r['within'] else 'fora'))
    lines.append('Receita declarada de amuleto, não certificada pelo jogo. Confira efeito e restrições no cliente. Sem compra automática.')
    return '\n'.join(lines)
