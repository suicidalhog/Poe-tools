"""Manual, cancellable sequence planner; no game interaction or HTTP."""
from demand_poll import DemandPoll
import queue
import threading
import tkinter as tk
from tkinter import ttk
from craft_sequence import solve, money
from craft_profit import evaluate, ranking, format_profit
from time import monotonic
import craft_intelligence as ci
from market_history import freshness


def report(plan, unit, targets, game, source_note):
    lines=[f'{game} • Modelo condicional de adição ponderada (Exalted Orb comum).',
           'Alvos: '+', '.join(targets),
           'Objetivo: '+('todos os IDs' if plan.mode=='all' else 'qualquer ID'),
           f'Chance acumulada: {float(plan.probability):.4%}',
           f'Chance de não atingir objetivo: {float(1-plan.probability):.4%}',
           f'Máximo de ações permitido: {plan.max_actions}',
           f'Ações médias até parar: {float(plan.expected_actions):.4f}',
           f'Gasto incremental médio: {float(plan.expected_spend):.6g} {unit}',
           f'Gasto incremental máximo: {float(plan.maximum_spend):.6g} {unit}',
           f'Orçamento informado: {float(plan.budget):.6g} {unit}',
           'Distribuição por número de ações realmente feitas:']
    for i,(a,b) in enumerate(zip(plan.success,plan.failure)):
        if a or b:lines.append(f'  {i}: sucesso {float(a):.4%} | sem objetivo {float(b):.4%}')
    if plan.trade is not None:
        lines.extend([f'Compra equivalente informada: {float(plan.trade):.6g} {unit} ('+('dentro' if plan.trade<=plan.budget else 'fora')+' do orçamento).',
                      'O gasto médio inclui falhas e não é o custo de obter um item garantidamente. Não inclui valor da base, revenda ou perda de oportunidade.'])
    if plan.probability==1 and not plan.expected_actions: advice='Objetivo já satisfeito; nenhuma adição necessária.'
    elif not plan.probability: advice='STOP: objetivo não alcançável no horizonte/orçamento e modelo selecionados.'
    else: advice='Se aceitar o risco, aplique no máximo uma Exalted Orb comum manualmente, copie o novo estado e recalcule. Pare ao atingir o objetivo, bloqueio estrutural ou limite.'
    lines.extend(['',advice, f'Estados visitados: {plan.states}',source_note,
                  'Modelo restrito: Rare comum 3P/3S, sem efeitos especiais ou omens; IDs, tags e regras confirmados pelo usuário. Não considera valores numéricos dos rolls, resets, Greater/Perfect, remoções ou receita global ótima. Patch e distribuição real não verificados.'])
    return '\n'.join(lines)


def open_sequence(parent, cache, game, base, ilvl, existing, targets, meta, valid, quote=None):
    win=tk.Toplevel(parent);win.title('Craft Solver • sequência condicional');win.geometry('810x680')
    frame=ttk.Frame(win,padding=10);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Planejador Exalted Orb comum — até 3 adições (modelo ponderado)',wraplength=690).pack(anchor='w')
    ttk.Label(frame,text=f'{game} | {base} | ilvl {ilvl} | Alvos: '+', '.join(targets),wraplength=690).pack(anchor='w')
    fields=ttk.Frame(frame);fields.pack(fill='x',pady=5)
    vals={k:tk.StringVar(value=v) for k,v in [('steps','2'),('mode','all'),('cost',str(quote['price']) if quote else ''),('unit',quote['unit'] if quote else 'Exalted Orb'),('budget',''),('trade',''),('base_value',''),('hit_value',''),('miss_value','')]}
    for i,(key,label,width) in enumerate([('steps','Adições',5),('mode','Objetivo (all/any)',9),('cost','Custo por ação',12),('unit','Unidade',12),('budget','Orçamento',12),('trade','Compra (opcional)',12)]):
        ttk.Label(fields,text=label).grid(row=0,column=i,sticky='w')
        if key in ('steps','mode'):
            w=ttk.Combobox(fields,textvariable=vals[key],values=('1','2','3') if key=='steps' else ('all','any'),state='readonly',width=width)
        else:w=ttk.Entry(fields,textvariable=vals[key],width=width)
        w.grid(row=1,column=i,sticky='w')
    quote_note=f'Cotação Exalted Orb: {quote.get("received","?")} | {quote.get("state","?")}. Revise unidade e preço.' if quote else 'Informe custo, orçamento e compra na mesma unidade; custo = 1 se usar Exalted Orb como unidade.'
    ttk.Label(frame,text=quote_note,wraplength=690).pack(anchor='w')
    valuation=ttk.LabelFrame(frame,text='Craft Profit Scanner (opcional; valores líquidos manuais)',padding=4);valuation.pack(fill='x',pady=4)
    for i,(key,label) in enumerate([('base_value','Valor atual da base'),('hit_value','Revenda com alvo'),('miss_value','Revenda sem alvo')]):
        ttk.Label(valuation,text=label).grid(row=0,column=i,sticky='w',padx=3)
        ttk.Entry(valuation,textvariable=vals[key],width=18).grid(row=1,column=i,sticky='w',padx=3)
    compare=tk.BooleanVar(value=False)
    ttk.Checkbutton(valuation,text='Comparar horizontes de 1 a N adições',variable=compare).grid(row=1,column=3,sticky='w')
    ttk.Label(valuation,text='Mesma moeda/quantidade (1 item). Zero explícito é permitido; vazio = desconhecido. Revenda não é preço de compra.',wraplength=760).grid(row=2,column=0,columnspan=4,sticky='w')
    verified=tk.BooleanVar();ttk.Checkbutton(frame,text='Confirmei que é uma Exalted Orb comum, sem efeitos especiais; preços na mesma unidade.',variable=verified).pack(anchor='w')
    msg=tk.StringVar(value='Selecione o objetivo e confirme o orçamento.');ttk.Label(frame,textvariable=msg,wraplength=690).pack(anchor='w')
    area=ttk.Frame(frame);area.pack(fill='both',expand=True)
    out=tk.Text(area,wrap='word',height=12,state='disabled');sy=ttk.Scrollbar(area,command=out.yview);out.configure(yscrollcommand=sy.set);sy.pack(side='right',fill='y');out.pack(fill='both',expand=True)
    pending=queue.Queue();stop=threading.Event();working=False
    def write(text):out.configure(state='normal');out.delete('1.0','end');out.insert('1.0',text);out.configure(state='disabled')
    def signature():return tuple(v.get() for v in vals.values()),verified.get(),compare.get()
    job=None
    def invalidate(*_):
        if job is not None and job!=signature():
            write('');msg.set('Parâmetros alterados; recalcule.')
    for v in (*vals.values(),verified,compare):v.trace_add('write',invalidate)
    def start():
        nonlocal working,job
        if working:return
        if not valid():msg.set('Item, alvos ou perfil mudaram. Reabra o solver.');return
        if not verified.get():msg.set('Confirme as regras e unidades antes de calcular.');return
        if quote and 'stamp' in quote and vals['cost'].get()==str(quote['price']) and vals['unit'].get()==quote['unit'] and not freshness(game,quote['stamp']):msg.set('Cotação automática expirou; feche, sincronize e reabra.');return
        cfg={k:v.get().strip() for k,v in vals.items()}
        if not cfg['unit'] or len(cfg['unit'])>50:msg.set('Informe uma unidade válida.');return
        price_keys=('base_value','hit_value','miss_value'); prices=tuple(cfg[k] for k in price_keys); comparing=compare.get()
        has_prices=all(prices)
        if (any(prices) or comparing) and not has_prices:msg.set('Para lucro, informe os três valores, inclusive zero explícito quando aplicável.');return
        if has_prices:
            try:tuple(map(money,prices))
            except ValueError as exc:msg.set(str(exc));return
        gate=getattr(cache,"worker_gate",None)
        if gate is not None:
            try:gate.require()
            except ValueError as exc:msg.set(str(exc));return
        job=signature();stop.clear();working=True;run.configure(state='disabled');write('');msg.set('Calculando em segundo plano (limite de estados/tempo).')
        def worker():
            try:
                data,new=ci.catalogs(cache,game)
                if any(meta[k]['sha256']!=new[k]['sha256'] or meta[k].get('pair_sha256')!=new[k].get('pair_sha256') for k in ('bases','mods')):raise ValueError('Catálogo mudou desde o cálculo do pool. Recalcule e reabra.')
                p=solve(data['bases'],data['mods'],base,ilvl,existing,targets,game=game,mode=cfg['mode'],steps=int(cfg['steps']),action_cost=cfg['cost'],budget=cfg['budget'],trade=cfg['trade'],cancel=stop)
                note='Catálogos: '+ ' | '.join(f'{k}: {new[k]["count"]} registros; SHA-256 {new[k]["sha256"][:12]}…; '+('antigo' if new[k]['stale'] else 'recente') for k in ('bases','mods'))+' | '+ci.catalog_label(new)
                result=report(p,cfg['unit'],targets,game,note)
                if has_prices:
                    result+='\n\n'+format_profit(evaluate(p,*prices),cfg['unit'])
                    if comparing:
                        # Shared time allowance for extra horizons. Do not rank partial results.
                        end=monotonic()+8; candidates=[(int(cfg['steps']),evaluate(p,*prices))]; unavailable=[]
                        for steps in range(1,int(cfg['steps'])):
                            if stop.is_set():raise ValueError('Cancelado')
                            left=end-monotonic()
                            if left<=0:unavailable.append(f'{steps}: limite de tempo');continue
                            try:
                                other=solve(data['bases'],data['mods'],base,ilvl,existing,targets,game=game,mode=cfg['mode'],steps=steps,action_cost=cfg['cost'],budget=cfg['budget'],cancel=stop,timeout=left)
                                candidates.append((steps,evaluate(other,*prices)))
                            except ValueError as exc:unavailable.append(f'{steps}: {exc}')
                        result+='\n\nComparação de horizontes (mesmos valores de revenda; limites de orçamento podem igualar horizontes):'
                        for n,r in ranking(candidates):
                            result+=f'\n  {n} adição(ões): lucro médio {float(r.expected_profit):.6g} {cfg["unit"]} | risco {float(r.loss_probability):.2%} | alvo {float(r.probability):.2%}'
                        result+='\n  Não craftar / vender agora: lucro incremental 0; sem risco de craft.'
                        if unavailable:result+='\nHorizontes não avaliados; ranking incompleto: '+ '; '.join(unavailable)
                pending.put((True,result))
            except Exception as exc:pending.put((False,str(exc)))
        try:
            if gate is not None:gate.start('Craft: sequência',worker)
            else:threading.Thread(target=worker,daemon=True).start()
            polling.start()
        except Exception as exc:working=False;run.configure(state='normal');msg.set(str(exc))
    def poll():
        nonlocal working
        try:
            ok,value=pending.get_nowait();working=False;run.configure(state='normal')
            if stop.is_set():msg.set('Cancelado.');write('')
            elif not valid() or job!=signature():msg.set('Entrada mudou; resultado descartado.');write('')
            elif ok:msg.set('Resultado condicional calculado.');write(value)
            else:msg.set(value);write('')
        except queue.Empty:pass
    def copy():
        if working or job!=signature() or not valid():msg.set('Recalcule antes de copiar.');return
        text=out.get('1.0','end').strip()
        if text:win.clipboard_clear();win.clipboard_append(text);msg.set('Relatório copiado.')
    bar=ttk.Frame(frame);bar.pack(fill='x')
    run=ttk.Button(bar,text='Calcular sequência',command=start);run.pack(side='left')
    ttk.Button(bar,text='Cancelar',command=stop.set).pack(side='left')
    ttk.Button(bar,text='Copiar relatório',command=copy).pack(side='left')
    win.bind('<Destroy>',lambda e:stop.set() if e.widget==win else None,add='+');polling=DemandPoll(win,poll,lambda:working,100)
    return win
