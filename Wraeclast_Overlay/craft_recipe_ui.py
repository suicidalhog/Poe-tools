"""On-demand, offline recipe comparison. No inputs to the game."""
from demand_poll import DemandPoll
import tkinter as tk
from tkinter import ttk
import queue,threading,time
import craft_recipe as cr
import craft_adaptive as adaptive
import craft_intelligence as ci
import market_quotes as mq
from market_history import freshness


def open_recipes(parent,app,game,league,profile,base,ilvl,existing,targets,valid):
    win=tk.Toplevel(parent);win.title('Receitas condicionais • Craft Solver');win.geometry(f'850x{min(780,win.winfo_screenheight()-80)}')
    frame=ttk.Frame(win,padding=10);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=f'{game} / {league} | {base} | ilvl {ilvl} | atuais: '+ ';'.join(existing),wraplength=770).pack(anchor='w')
    ttk.Label(frame,text='Até três receitas (uma por linha); até quatro ações por receita. add = Exalted; remove = Annulment; replace = Chaos (somente PoE 2).',wraplength=770).pack(anchor='w')
    recipes=tk.Text(frame,height=3);recipes.pack(fill='x');recipes.insert('1.0','add\nremove, add'+('\nreplace' if game=='PoE 2' else ''))
    vals={k:tk.StringVar(value=v) for k,v in [('required',';'.join(targets)),('forbidden',''),('protected',''),('add',''),('remove',''),('replace',''),('unit',''),('budget',''),('base_value',''),('success_value',''),('failure_value',''),('loss_value','')]}
    fields=ttk.Frame(frame);fields.pack(fill='x',pady=4)
    for i,(k,label) in enumerate([('required','IDs exigidos (;)'),('forbidden','IDs proibidos (;)'),('protected','IDs a preservar (;)'),('add','Preço Exalted'),('remove','Preço Annulment'),('replace','Preço Chaos PoE 2'),('unit','Moeda comum'),('budget','Orçamento ações'),('base_value','Base (valor líquido)'),('success_value','Revenda sucesso'),('failure_value','Revenda falha'),('loss_value','Revenda perda protegido')]):
        row=(i//3)*2;col=i%3;ttk.Label(fields,text=label).grid(row=row,column=col,sticky='w');ttk.Entry(fields,textvariable=vals[k],width=25).grid(row=row+1,column=col,sticky='ew',padx=3)
    for i in range(3):fields.columnconfigure(i,weight=1)
    profit=tk.BooleanVar();ttk.Checkbutton(frame,text='Avaliar lucro com os quatro valores líquidos MANUAIS acima; não são preços de mercado.',variable=profit).pack(anchor='w')
    auto=tk.BooleanVar();objective=tk.StringVar(value='chance');horizon=tk.StringVar(value='3')
    controls=ttk.Frame(frame);controls.pack(fill='x')
    ttk.Checkbutton(controls,text='Busca adaptativa (ações das receitas acima)',variable=auto).pack(side='left')
    ttk.Label(controls,text='Horizonte').pack(side='left');ttk.Combobox(controls,textvariable=horizon,values=('1','2','3','4'),width=3,state='readonly').pack(side='left')
    ttk.Label(controls,text='Objetivo').pack(side='left');ttk.Combobox(controls,textvariable=objective,values=('chance','profit'),width=8,state='readonly').pack(side='left')
    confirmed=tk.BooleanVar();ttk.Checkbutton(frame,text='Confirmo remoção uniforme e adição ponderada; item Rare comum, IDs completos, sem efeitos especiais. Protegido = parar se perdido.',variable=confirmed).pack(anchor='w')
    status=tk.StringVar();ttk.Label(frame,textvariable=status,wraplength=770).pack(anchor='w')
    out=tk.Text(frame,wrap='word',height=16);out.pack(fill='both',expand=True)
    q=queue.Queue();cancel=threading.Event();state={'busy':False,'quote':None,'sig':None}
    def signature():return (recipes.get('1.0','end'),tuple(v.get() for v in vals.values()),confirmed.get(),profit.get(),auto.get(),objective.get(),horizon.get())
    def current():return app.current==profile and valid()
    def parse():
        rows=[tuple(a.strip().lower() for a in s.split(',')) for s in recipes.get('1.0','end').splitlines() if s.strip()]
        if not 1<=len(rows)<=3 or any(not 1<=len(r)<=4 or any(a not in cr.ACTIONS or game=='PoE 1' and a=='replace' for a in r) for r in rows):raise ValueError('Receitas inválidas')
        if len(set(rows))!=len(rows):raise ValueError('Receitas duplicadas')
        return rows
    def load_prices():
        try:
            if not current():raise ValueError('Perfil ou item alterado; reabra.')
            rows=parse();actions=set(a for r in rows for a in r)
            b=mq.material_basket(app.market_history,game,league,{('Currency',cr.ACTIONS[a]):1 for a in sorted(actions)},mq.configured_source(app))
            lookup={name:price for _,name,_,price,_ in b['rows']}
            for a in actions:vals[a].set(str(lookup[cr.ACTIONS[a]]))
            vals['unit'].set(b['unit']);state['quote']=(b,tuple((a,vals[a].get()) for a in sorted(actions)),vals['unit'].get());status.set('Cotações do histórico: '+b['source']+' | '+time.strftime('%d/%m %H:%M',time.localtime(b['oldest'])))
        except Exception as e:status.set(str(e))
    def start():
        if state['busy']:return
        out.delete('1.0','end')
        try:
            if not current():raise ValueError('Perfil ou item alterado; reabra.')
            if not confirmed.get():raise ValueError('Confirme o modelo.')
            rows=parse();actions=set(a for r in rows for a in r)
            ids=lambda k:tuple(x.strip() for x in vals[k].get().split(';') if x.strip())
            args={k:ids(k) for k in ('required','forbidden','protected')};costs={a:vals[a].get() for a in actions};unit=vals['unit'].get().strip();budget=vals['budget'].get()
            if not unit or len(unit)>40:raise ValueError('Informe a moeda comum.')
            quote=state['quote'];note='Custos manuais informados; não são cotações verificadas.'
            if quote and all(vals[a].get()==v for a,v in quote[1]) and vals['unit'].get()==quote[2]:
                if not freshness(game,quote[0]['oldest']):raise ValueError('Cotações expiradas; atualize.')
                if actions<=set(a for a,_ in quote[1]):note='Cotações do histórico: '+quote[0]['source']+' | '+time.strftime('%d/%m %H:%M',time.localtime(quote[0]['oldest']))
            # Validate monetary values before spawning work.
            for v in (*costs.values(),budget):cr.money(v)
            resale=tuple(vals[k].get() for k in ('base_value','success_value','failure_value','loss_value')) if profit.get() else None
            if resale is not None:
                for v in resale:cr.money(v)
            use_auto=auto.get();goal=objective.get();depth=int(horizon.get())
            if use_auto and goal=='profit' and resale is None:raise ValueError('Para maximizar lucro, habilite e preencha os valores líquidos manuais.')
            app.workers.require()
            state['sig']=signature();state['busy']=True;cancel.clear();status.set('Calculando receitas, sob demanda...')
            def worker():
                try:
                    data,meta=ci.catalogs(app.hcache,game);result=[]
                    if use_auto:
                        plan=adaptive.solve(data['bases'],data['mods'],base,ilvl,existing,**args,actions=actions,costs=costs,budget=budget,game=game,confirmed=True,cancel=cancel,horizon=depth,objective=goal,resale=resale)
                        text=adaptive.report(plan,unit,resale)
                        q.put((True,note+'\nCatálogos: '+ ' | '.join(k+' '+v['sha256'][:12] for k,v in meta.items())+' | '+ci.catalog_label(meta)+'.\n\n'+text));return
                    for row in rows:
                        p=cr.solve(data['bases'],data['mods'],base,ilvl,existing,**args,actions=row,costs=costs,budget=budget,game=game,confirmed=True,cancel=cancel)
                        result.append((row,p))
                    result.sort(key=lambda r:(-r[1].probability,r[1].protected_loss,r[1].expected_spend))
                    def render(r,p):
                        msg=', '.join(cr.ACTIONS[a] for a in r)+'\n'+cr.report(p,unit)
                        if resale is not None:
                            e=cr.economics(p,*resale);msg+=f'\nLucro incremental esperado (cenário manual): {float(e["profit"]):+.6g} {unit} | risco de prejuízo: {float(e["risk"]):.4%} | capital máximo: {float(e["capital"]):.6g} {unit}. Referência: venda imediata da base.'
                        return msg
                    text='\n\n'.join(render(r,p) for r,p in result)
                    q.put((True,note+'\nCatálogos: '+ ' | '.join(k+' '+v['sha256'][:12] for k,v in meta.items())+' | '+ci.catalog_label(meta)+'.\nRanking: chance, risco de perda, gasto médio (não lucro).\n\n'+text))
                except Exception as e:q.put((False,str(e)))
            try:app.workers.start('Craft: receitas',worker);polling.start()
            except Exception:state['busy']=False;raise
        except Exception as e:status.set(str(e))
    def poll():
        try:
            ok,value=q.get_nowait();state['busy']=False
            if current() and not cancel.is_set() and state['sig']==signature():
                if ok:out.delete('1.0','end');out.insert('1.0',value);status.set('Cálculo concluído; confira as hipóteses.')
                else:status.set(value)
            else:status.set('Resultado descartado: cancelamento ou entrada alterada.')
        except queue.Empty:pass
    def invalidate(*_):out.delete('1.0','end')
    for v in (*vals.values(),confirmed,profit,auto,objective,horizon):v.trace_add('write',invalidate)
    recipes.bind('<KeyRelease>',invalidate)
    buttons=ttk.Frame(frame);buttons.pack(fill='x')
    for name,fn in [('Preencher preços recentes',load_prices),('Comparar receitas',start),('Cancelar',cancel.set)]:ttk.Button(buttons,text=name,command=fn).pack(side='left',padx=4)
    win.bind('<Destroy>',lambda e:cancel.set() if e.widget==win else None,add='+');polling=DemandPoll(win,poll,lambda:state['busy'],100)
    return win
