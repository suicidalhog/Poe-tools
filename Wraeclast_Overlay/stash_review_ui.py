"""On-demand stash review; isolated from profiles and remote account access."""
import json, queue, threading, time, tkinter as tk
from tkinter import ttk,filedialog
import lootcraft as lc
import market_quotes as mq
import stash_review as sr
from offer_session import session


def open_stash(app):
    w=tk.Toplevel(app.r);w.title('Stash Analyzer — revisão offline');w.geometry('820x620');w.minsize(560,400)
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    profile=app.current;game,league=app.qscope();state={};results=queue.Queue()
    app.label(f,f'{game} / {league} | Inventário autorizado JSON v1. Sem login ou acesso direto ao stash. Ofertas importadas são opcionais. Subtotais somente por coleta compatível.')
    status=tk.StringVar(value='Importe um inventário (até 500 registros / 4 MiB).');ttk.Label(f,textvariable=status,wraplength=750).pack(anchor='w')
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmei autorização, categorias, variantes, quantidades e textos completos do arquivo',variable=confirmed).pack(anchor='w')
    def guard():
        if app.current!=profile:raise ValueError('Perfil mudou; reabra este painel.')
    def load():
        try:
            guard();path=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json')]);
            if not path:return
            doc=sr.read(path);origin,rows=sr.parse(doc,game,league);state.clear();state['doc']=doc;confirmed.set(False);clear();status.set(f'{len(rows)} registros importados | {origin}')
        except Exception as e:status.set(str(e))
    def clear():
        for item in tree.get_children():tree.delete(item)
        app.put(out,'')
    def show(report):
        clear();state['report']=report
        for i,r in enumerate(report['rows']):
            value=f"{r['value']:g} {r['unit']}" if r['value'] is not None else 'N/D'
            tree.insert('', 'end',iid=str(i),values=(r['tab'],r['name'],r['quantity'],value,r['status']))
        summary()
        status.set('Revisão concluída. Selecione um item para detalhes.')
    def summary():
        try:
            guard();report=state['report']
        except (ValueError,KeyError):return
        lines=[f"{report['priced']}/{report['records']} registros com referência; {report['unpriced']} sem preço.", 'Subtotais parciais por coleta; NÃO são patrimônio total nem vendas confirmadas.']
        for g in report['subtotals']:
            lines.append(f"{g['total']:g} {g['unit']} | {g['records']} registros | {time.strftime('%d/%m %H:%M',time.localtime(g['stamp']))} | fonte {g['source']} / {g['ident']}")
        a=report.get('asking_subtotal')
        if a:lines.append(f"Equipamentos: soma de medianas de anúncios {a['total']:g} {a['unit']} | {a['records']} registros | fonte {a['source']} | {time.strftime('%d/%m %H:%M',time.localtime(a['stamp']))}. Separada do exchange.")
        app.put(out,'\n'.join(lines))
    def poll():
        if not w.winfo_exists():return
        try:ok,value=results.get_nowait()
        except queue.Empty:w.after(50,poll);return
        state['busy']=False;run.configure(state='normal');load_button.configure(state='normal')
        try:
            guard()
            if not ok:raise ValueError(value)
            show(value)
        except Exception as e:status.set(str(e))
    def analyze():
        try:
            guard()
            if state.get('busy'):return
            if 'doc' not in state:raise ValueError('Importe o JSON primeiro.')
            if not confirmed.get():raise ValueError('Confirme a origem e quantidades.')
            rules=lc.targets(app.get(app.qtargets));ilvl=app.qval('ilvl');source=mq.configured_source(app);doc=state['doc'];db=app.market_history
            try:offers=session(app).imported(profile,game,league)
            except ValueError:offers=None
            app.workers.require()
            state.pop('report',None);clear();state['busy']=True;run.configure(state='disabled');load_button.configure(state='disabled');status.set('Analisando histórico local...')
            def worker():
                try:results.put((True,sr.analyze(db,doc,game,league,True,source,rules,ilvl,offer_snapshot=offers)))
                except Exception as e:results.put((False,str(e)))
            try:app.workers.start('Inventário',worker)
            except Exception:state['busy']=False;run.configure(state='normal');load_button.configure(state='normal');raise
            w.after(50,poll)
        except Exception as e:status.set(str(e))
    def selected():
        guard();sel=tree.selection()
        if not sel or 'report' not in state:raise ValueError('Selecione um registro analisado.')
        return state['report']['rows'][int(sel[0])]
    def detail(_=None):
        try:
            r=selected();app.put(out,json.dumps({k:v for k,v in r.items() if k!='item_text'},ensure_ascii=False,indent=2))
        except Exception as e:status.set(str(e))
    def transfer():
        try:
            r=selected()
            if not r['item_text']:raise ValueError('Selecione um equipamento com texto copiado.')
            app.go('qol');app.qnb.select(app.qtabs['loot']);app.put(app.lootraw,r['item_text']);app.qinspect();w.destroy()
        except Exception as e:status.set(str(e))
    buttons=ttk.Frame(f);buttons.pack(fill='x');load_button=ttk.Button(buttons,text='Importar JSON',command=load);load_button.pack(side='left');run=ttk.Button(buttons,text='Analisar stash',command=analyze);run.pack(side='left');ttk.Button(buttons,text='Resumo',command=summary).pack(side='left');ttk.Button(buttons,text='Enviar item ao Loot Inspector',command=transfer).pack(side='left')
    tree=ttk.Treeview(f,columns=('tab','name','qty','value','state'),show='headings',height=10);scroll=ttk.Scrollbar(f,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=scroll.set)
    for k,label,width in [('tab','Aba',90),('name','Item',230),('qty','Qtd.',60),('value','Referência',100),('state','Estado',110)]:tree.heading(k,text=label);tree.column(k,width=width)
    scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True);out=app.text(f,8);tree.bind('<<TreeviewSelect>>',detail);return w
