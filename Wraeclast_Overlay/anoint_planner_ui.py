"""Native offline recipe dialog."""
import json,tkinter as tk
from tkinter import ttk,filedialog
import anoint_planner as ap
import market_quotes as mq

def open_anoint(app):
    w=tk.Toplevel(app.r);w.title('Anoint / Instill');w.geometry('760x490')
    f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True)
    profile=app.current;game,league,_=json.loads(profile)
    app.label(f,f'{game} / {league} | catálogo autorizado, sem consulta de rede.')
    patch=tk.StringVar();budget=tk.StringVar(value='0');notable=tk.StringVar();confirmed=tk.BooleanVar()
    app.label(f,'Patch exato');ttk.Entry(f,textvariable=patch).pack(fill='x')
    ttk.Checkbutton(f,text='Confirmei origem e receitas do patch',variable=confirmed).pack(anchor='w')
    app.label(f,'Notável exato');combo=ttk.Combobox(f,textvariable=notable,state='readonly');combo.pack(fill='x')
    app.label(f,'Orçamento na moeda do histórico');ttk.Entry(f,textvariable=budget).pack(fill='x')
    out=app.text(f,12);state={'catalog':None}
    def clear(*args):
        state['catalog']=None;combo['values']=();notable.set('');app.put(out,'Importe um catálogo deste patch.')
    patch.trace_add('write',clear);confirmed.trace_add('write',clear)
    def guard():
        if app.current!=profile:raise ValueError('Perfil mudou; reabra o painel.')
        if not confirmed.get():raise ValueError('Confirme origem e patch.')
    def load():
        try:
            guard();path=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json')])
            if not path:return
            cat=ap.read_catalog(path,game,patch.get(),True);state['catalog']=cat
            combo['values']=tuple(r[0] for r in cat['recipes']);combo.current(0)
            app.put(out,f'{len(cat["recipes"])} receitas declaradas; selecione o notável.')
        except (ValueError,OSError,TypeError,RecursionError) as e:clear();app.put(out,'Não concluído: '+str(e))
    def estimate():
        try:
            guard()
            if state['catalog'] is None:raise ValueError('Importe catálogo primeiro.')
            r=ap.estimate(state['catalog'],app.market_history,game,league,patch.get(),notable.get(),budget.get(),mq.configured_source(app))
            app.put(out,ap.report(r))
        except (ValueError,OSError,TypeError) as e:app.put(out,'Não concluído: '+str(e))
    app.buttons(f,[('Importar receitas',load),('Calcular custo',estimate)])
    return w
