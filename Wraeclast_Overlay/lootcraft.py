"""Offline decision helpers. No game inputs, no private APIs, no inferred mod tiers."""
import math, re, statistics, datetime
from engine import item_stats, trade_url

STATS=('Vida','Mana','Res. fogo','Res. gelo','Res. raio','Res. caos','Movimento','Vel. ataque','Vel. conjuração','Força','Destreza','Inteligência','Vida (%)','Mana (%)','armour','evasion rating','energy shield')
RARITIES={'normal':'Normal','magic':'Magic','rare':'Rare','unique':'Unique','normal':'Normal','mágico':'Magic','mágica':'Magic','raro':'Rare','rara':'Rare','único':'Unique','única':'Unique'}

def number(x, minimum=0, maximum=1e12):
    if isinstance(x,bool):raise ValueError('Número inválido')
    try: n=float(str(x).strip().replace(',','.'))
    except (ValueError,TypeError):raise ValueError('Informe um número válido') from None
    if not math.isfinite(n) or not minimum<=n<=maximum:raise ValueError(f'Valor fora do intervalo {minimum:g}–{maximum:g}')
    return n

def short(x,limit=200):
    if not isinstance(x,str) or not x.strip() or len(x.strip())>limit or '\n' in x or '\r' in x:raise ValueError('Texto vazio, muito longo ou multiline inválido')
    return x.strip()

def item(raw):
    if not isinstance(raw,str) or len(raw)>30000:raise ValueError('Item muito grande')
    lines=[s.strip() for s in raw.splitlines() if s.strip()]
    idx=next((i for i,s in enumerate(lines) if re.match(r'^(rarity|raridade):',s,re.I)),None)
    if idx is None:raise ValueError('Cole um item completo copiado do jogo (Rarity/Raridade).')
    rarity=RARITIES.get(lines[idx].split(':',1)[1].strip().casefold())
    if not rarity:raise ValueError('Raridade não suportada; avalie manualmente.')
    names=[]
    for s in lines[idx+1:]:
        if s.startswith('--------') or ':' in s:break
        names.append(s)
        if len(names)==2:break
    if not names:raise ValueError('Nome/base ausente')
    ilvl=next((int(m.group(1)) for s in lines if (m:=re.fullmatch(r'(?:Item Level|Nível do Item):\s*(\d+)',s,re.I))),None)
    flags=[s for s in lines if s.casefold() in ('corrupted','corrompido','corrompida','mirrored','espelhado','espelhada','unidentified','não identificado','não identificada','fractured item','synthesised item','synthesized item')]
    special=any(re.search(r'\b(fractured|synthesised|synthesized|influenced|implicit|enchant|rune|desecrated)\b',s,re.I) for s in lines)
    # The v0.4 parser only recognizes a subset of English stat lines; no inference of missing values.
    stats=item_stats(raw)
    return {'name':names[0], 'base':names[-1], 'rarity':rarity,'ilvl':ilvl,'flags':flags,'special':special,'stats':stats}

def targets(text):
    result={}
    for line in text.splitlines():
        if not line.strip():continue
        key,sep,val=line.partition('=');key=key.strip()
        if not sep or key not in STATS or key in result:raise ValueError('Use um atributo suportado por linha, sem repetição: Vida=70')
        result[key]=number(val,0.001)
    return result

def inspect(raw, rules, min_ilvl=0, current=''):
    it=item(raw); min_ilvl=number(min_ilvl,0,100)
    if any(k not in STATS for k in rules):raise ValueError('Atributo não suportado')
    hits=[]; missed=[]; unknown=[]
    for k,v in rules.items():
        v=number(v,0.001)
        if k not in it['stats']:unknown.append(k)
        elif it['stats'][k]>=v:hits.append(k)
        else:missed.append(k)
    base_ok=not min_ilvl or (it['ilvl'] is not None and it['ilvl']>=min_ilvl)
    if it['flags'] or it['special'] or it['rarity']=='Unique':decision='REVISAR / PROTEGER — item especial, único ou estado restritivo'
    elif rules and len(hits)==len(rules) and base_ok:decision='CANDIDATO A USAR OU VENDER — atende aos alvos literais'
    elif base_ok and min_ilvl and it['rarity'] in ('Normal','Magic','Rare'):decision='CANDIDATO A CRAFT — confirme base, afixos livres e mercado'
    else:decision='REVISAR MANUALMENTE — não descartar automaticamente'
    delta={}
    if current.strip():
        old=item(current)['stats'];delta={k:it['stats'][k]-old[k] for k in it['stats'].keys() & old.keys() if k in STATS}
    return it,decision,hits,missed,unknown,delta

def craft_model(base,attempt,pct,budget,replace=False,trade=None):
    b=number(base); c=number(attempt); p=number(pct,0.000001,100)/100; limit=number(budget)
    fixed=0 if replace else b; cycle=c+b if replace else c
    if cycle<0.000001:raise ValueError('Custo por ciclo deve ser pelo menos 0,000001')
    n95=1 if p==1 else math.ceil(math.log(.05)/math.log1p(-p))
    n=max(0,int(math.floor((limit-fixed)/cycle+1e-10)))
    chance=(1. if n else 0.) if p==1 else -math.expm1(n*math.log1p(-p))
    avg=fixed+cycle/p
    return {'mean':avg,'n95':n95,'cost95':fixed+cycle*n95,'attempts':n,'chance':chance,'trade':None if trade in (None,'') else number(trade)}

def route(game,method):
    routes={
      'PoE 1':{
        'Bench (determinístico)':['Confira se a receita está desbloqueada e se a base aceita o mod.','Confirme prefixo/sufixo livre e ausência de mod conflitante.','Confira custo na bancada; aplique manualmente.','Pare ao atingir o alvo; não use o modelo aleatório se o craft é garantido.'],
        'Essence':['Escolha base e item level adequados; confirme a essência e o mod garantido.','Verifique se a essência pode ser aplicada à raridade atual.','Simule a chance dos mods adicionais no Craft of Exile.','Aplique manualmente, revisando os mods; rerolls podem destruir afixos anteriores.'],
        'Alteration':['Use base Magic compatível; confira item level e pool de mods.','Simule chance de atingir o alvo com Alteration.','Aplique manualmente até atingir o alvo ou limite.','Se quiser adicionar mods com Regal/Bench, trate como etapas separadas com custos próprios.']},
      'PoE 2':{
        'Essence':['Confirme tier, mod garantido, base e raridade exigida no tooltip atual.','Essências de tiers distintos podem adicionar ou substituir mods: confira antes de gastar.','Calcule custo incluindo nova base quando a tentativa não for reversível.','Aplique manualmente e reavalie os afixos antes de continuar.'],
        'Exalted Orb':['Confirme que o item Rare tem espaço para o mod e que não está bloqueado.','Verifique pool, item level e tooltip do tier de currency/Omen.','Simule ou informe a chance; não presuma que Exalted pode repetir infinitamente.','Aplique uma vez manualmente; revise o resultado e a possibilidade de continuar.']}}
    if game not in routes:raise ValueError('Jogo inválido')
    if method=='Personalizado':return ['Descreva alvo e base.','Confirme compatibilidade e risco em fonte do patch.','Informe custo e chance de um ciclo completo.','Execute manualmente; registre o resultado e respeite o orçamento.']
    try:return routes[game][method]
    except KeyError:raise ValueError('Método não disponível para este jogo') from None

def methods(game):return ['Personalizado','Bench (determinístico)','Essence','Alteration'] if game=='PoE 1' else ['Personalizado','Essence','Exalted Orb']

def method_craft_model(game, method, base, attempt, pct, budget, replace=False, trade=None):
    """Independent complete cycles only; the user supplies chance and reset costs."""
    if game not in ('PoE 1','PoE 2') or method not in methods(game):
        raise ValueError('Método incompatível com o jogo')
    if game=='PoE 2' and method=='Exalted Orb' and not replace:
        raise ValueError('Exalted altera o estado do item; use nova base por ciclo ou não aplique este modelo.')
    return craft_model(base,attempt,pct,budget,replace,trade)

def quote_summary(text):
    vals=[number(s,0.000001) for s in text.splitlines() if s.strip()]
    if not vals or len(vals)>200:raise ValueError('Informe de 1 a 200 preços comparáveis, um por linha')
    return len(vals),min(vals),statistics.median(vals),max(vals)

def trade_brief(game,league,base,mods,budget,unit):
    if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():raise ValueError('Perfil SSF: trade indisponível.')
    base=short(base); unit=short(unit,40); b=number(budget)
    if len(mods)>2000:raise ValueError('Alvos muito longos')
    return trade_url(game,league),f'{game} / {league}\nBase/nome: {base}\nModificadores alvo:\n{mods.strip() or "Conferir manualmente"}\nPreço máximo: {b:g} {unit}\nPesquisa manual: confira status online, requisitos e roll.'

def entry(name,kind,detail):
    if kind not in ('Loot','Craft','Trade'):raise ValueError('Tipo inválido')
    if not isinstance(detail,str) or not detail.strip() or len(detail)>30000:raise ValueError('Detalhe vazio ou muito longo')
    return {'name':short(name),'kind':kind,'detail':detail,'date':datetime.datetime.now().isoformat(timespec='seconds')}

def validate_qol(p):
    settings=p.get('qol_settings',{})
    if not isinstance(settings,dict) or any(not isinstance(v,str) or len(v)>3000 for v in settings.values()):raise ValueError('Configuração QoL inválida')
    rows=p.get('qol_queue',[])
    if not isinstance(rows,list) or len(rows)>200:raise ValueError('Fila QoL inválida')
    for r in rows:
        if not isinstance(r,dict) or not isinstance(r.get('date'),str):raise ValueError('Registro QoL inválido')
        entry(r.get('name'),r.get('kind'),r.get('detail'))
