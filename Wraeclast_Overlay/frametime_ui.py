"""Opt-in native CSV analyzer; no polling when idle or capture initiation."""
import csv
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog
import frametime as ft
import performance_compare as pc
from demand_poll import DemandPoll


def open_analyzer(app):
    old=getattr(app,'frametime_window',None)
    if old is not None and old.winfo_exists(): old.lift();return old
    w=tk.Toplevel(app.r);app.frametime_window=w;w.title('Frametime • CSV offline');w.geometry('730x520');w.minsize(460,350)
    f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True)
    ttk.Label(f,text='Importe uma captura encerrada. PresentMon: escolha intervalos de apresentação ou exibição. CSV genérico: frametime_ms por frame, não por amostra periódica.',wraplength=650).pack(anchor='w')
    controls=ttk.Frame(f);controls.pack(fill='x',pady=5)
    metric=tk.StringVar(value='present');target=tk.StringVar(value='60');application=tk.StringVar()
    ttk.Label(controls,text='Métrica').pack(side='left');ttk.Combobox(controls,textvariable=metric,values=tuple(ft.METRICS),state='readonly',width=10).pack(side='left',padx=4)
    ttk.Label(controls,text='FPS alvo').pack(side='left');ttk.Entry(controls,textvariable=target,width=7).pack(side='left',padx=4)
    filters=ttk.Frame(f);filters.pack(fill='x');ttk.Label(filters,text='Executável exato (opcional)').pack(side='left');ttk.Entry(filters,textvariable=application).pack(side='left',fill='x',expand=True,padx=4)
    out=tk.Text(f,height=14,wrap='word',state='disabled');out.pack(fill='both',expand=True,pady=8)
    q=queue.Queue(maxsize=1);cancel=threading.Event();busy=False
    def write(s):
        out.configure(state='normal');out.delete('1.0','end');out.insert('1.0',s);out.configure(state='disabled')
    def poll():
        nonlocal busy
        try: ok,value=q.get_nowait()
        except queue.Empty:return
        busy=False;button.configure(state='normal');compare_button.configure(state='normal');stop.configure(state='disabled');write('Análise cancelada.' if cancel.is_set() else value)
    timer=DemandPoll(w,poll,lambda:busy,200)
    def start(compare=False):
        nonlocal busy
        if busy:return
        path=filedialog.askopenfilename(parent=w,title='Captura ANTES' if compare else 'Captura CSV',filetypes=[('CSV','*.csv'),('Todos','*')]);
        if not path:return
        other=None
        if compare:
            other=filedialog.askopenfilename(parent=w,title='Captura DEPOIS (mesma cena e métrica)',filetypes=[('CSV','*.csv'),('Todos','*')])
            if not other:return
        try: fps=float(target.get());app.workers.require()
        except ValueError as e:write(str(e));return
        kind=metric.get();name=application.get().strip();cancel.clear()
        def worker():
            try: value=pc.report(pc.analyze_pair(path,other,kind,fps,name,cancel.is_set)) if compare else ft.report(ft.analyze(path,kind,fps,name,cancel.is_set))
            except (OSError,ValueError,csv.Error) as e:value='Análise recusada: '+str(e)
            except Exception as e:value='Falha na análise: '+type(e).__name__
            q.put((True,value))
        try: app.workers.start('Frametime CSV',worker)
        except (ValueError,RuntimeError) as e:write(str(e));return
        busy=True;button.configure(state='disabled');compare_button.configure(state='disabled');stop.configure(state='normal');write('Analisando…');timer.start()
    def destroy(e):
        if e.widget is w:
            cancel.set();timer.close()
            if getattr(app,'frametime_window',None) is w:app.frametime_window=None
    w.bind('<Destroy>',destroy,add='+')
    button=ttk.Button(f,text='Importar CSV',command=start);button.pack(side='left')
    compare_button=ttk.Button(f,text='Comparar 2 CSVs',command=lambda:start(True));compare_button.pack(side='left',padx=4)
    stop=ttk.Button(f,text='Cancelar',command=cancel.set,state='disabled');stop.pack(side='left',padx=4)
    ttk.Button(f,text='Fechar',command=w.destroy).pack(side='right');write('Pronto. Nenhuma coleta em andamento.');return w
