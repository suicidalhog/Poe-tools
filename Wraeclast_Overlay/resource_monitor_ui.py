"""Single user-initiated sample with explicit cancellation on close."""
import tkinter as tk
from tkinter import ttk
import resource_monitor as rm

def open_monitor(app,path):
    old=getattr(app,'resource_window',None)
    if old is not None and old.winfo_exists():old.lift();return old
    w=tk.Toplevel(app.r);app.resource_window=w;w.title('Recursos • amostra local');w.geometry('620x390');w.minsize(440,300)
    f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True)
    ttk.Label(f,text='Amostra de 2 segundos sob demanda. Não altera o jogo ou o sistema.',wraplength=570).pack(anchor='w')
    out=tk.Text(f,height=13,wrap='word',state='disabled');out.pack(fill='both',expand=True,pady=8)
    pending=None
    def write(text):
        out.configure(state='normal');out.delete('1.0','end');out.insert('1.0',text);out.configure(state='disabled')
    def finish(before):
        nonlocal pending
        pending=None
        try:write(rm.report(rm.delta(before,rm.snapshot(path)))+'\nWorkers: '+str(app.workers.snapshot()))
        except Exception as e:write('Amostra indisponível: '+type(e).__name__)
        finally:button.configure(state='normal')
    def start():
        nonlocal pending
        if pending is not None:return
        try:before=rm.snapshot(path)
        except Exception as e:write('Amostra indisponível: '+type(e).__name__);return
        write('Coletando amostra local…');button.configure(state='disabled');pending=w.after(2000,lambda:finish(before))
    def destroy(e):
        nonlocal pending
        if e.widget is w:
            if pending is not None:w.after_cancel(pending);pending=None
            if getattr(app,'resource_window',None) is w:app.resource_window=None
    w.bind('<Destroy>',destroy,add='+')
    button=ttk.Button(f,text='Medir recursos (2 s)',command=start);button.pack(side='left')
    ttk.Button(f,text='Fechar',command=w.destroy).pack(side='right')
    write('Pronto. Clique em Medir recursos. Nenhuma amostra em andamento.')
    return w
