"""Native appearance settings; no GPU renderer or new dependencies."""
import tkinter as tk
from tkinter import ttk
import performance as perf
from window_safety import effective_pin


def apply_appearance(app):
    p=app.preferences;bg,panel,fg,gold=perf.PALETTES[p['palette']];size=p['font']
    pin=effective_pin(p['pin'],getattr(app,'safe_window',False))
    app.r.configure(bg=bg);app.pin.set(pin);app.r.attributes('-topmost',pin)
    s=ttk.Style(app.r);s.configure('.',background=bg,foreground=fg,fieldbackground=panel,font=('Segoe UI',size))
    for name in ('TButton','TEntry','TCombobox','Treeview'):s.configure(name,background=panel,foreground=fg,fieldbackground=panel)
    s.configure('TButton',padding=4 if p['mode']=='Econômico' else 6)
    s.configure('TNotebook',background=bg);s.configure('Treeview.Heading',background=bg,foreground=gold)
    s.map('TCombobox',fieldbackground=[('readonly',panel)],foreground=[('readonly',fg)])
    # Main window only, including the existing text widgets. Auxiliary dialogs keep
    # their semantic highlight colours and fixed-font layouts.
    def walk(parent):
        for w in parent.winfo_children():
            if isinstance(w,tk.Toplevel):continue
            if isinstance(w,tk.Text):w.configure(bg=panel,fg=fg,insertbackground=fg,font=('Consolas',size))
            elif isinstance(w,tk.Listbox):w.configure(bg=panel,fg=fg,font=('Segoe UI',size))
            elif isinstance(w,tk.Label):w.configure(bg=bg,fg=gold)
            walk(w)
    walk(app.r)


def open_preferences(app):
    w=tk.Toplevel(app.r);w.title('Aparência e desempenho');w.geometry('540x410');w.minsize(460,350)
    f=ttk.Frame(w,padding=14);f.pack(fill='both',expand=True);p=app.preferences
    mode=tk.StringVar(value=p['mode']);palette=tk.StringVar(value=p['palette']);size=tk.StringVar(value=str(p['font']));pin=tk.BooleanVar(value=p['pin']);motion=tk.BooleanVar(value=p['motion'])
    for label,var,values in [('Perfil de desempenho',mode,list(perf.POLICIES)),('Paleta nativa',palette,list(perf.PALETTES)),('Fonte principal',size,[str(n) for n in range(9,14)])]:
        ttk.Label(f,text=label).pack(anchor='w',pady=(6,0));ttk.Combobox(f,textvariable=var,values=values,state='readonly').pack(fill='x')
    ttk.Checkbutton(f,text='Manter painel acima de outras janelas',variable=pin,state='disabled' if getattr(app,'safe_window',False) else 'normal').pack(anchor='w')
    if getattr(app,'safe_window',False):ttk.Label(f,text='Janela segura: fixação desativada apenas nesta sessão.').pack(anchor='w')
    ttk.Checkbutton(f,text='Animação da roleta (desativada no Econômico)',variable=motion).pack(anchor='w')
    description=tk.StringVar();ttk.Label(f,textvariable=description,wraplength=450).pack(fill='x',pady=8)
    def describe(*_):
        q=perf.POLICIES[mode.get()];description.set(f'Fila inativa: {q.idle_poll} ms | autosave: {q.autosave//1000} s | leitura de log ativa: {q.log_poll/1000:g} s. Alterações explícitas continuam sendo salvas imediatamente. Sem alteração do jogo, GPU ou plano de energia.')
    mode.trace_add('write',describe);describe()
    def apply():
        if app.apply_preferences(dict(mode=mode.get(),palette=palette.get(),font=int(size.get()),pin=pin.get(),motion=motion.get())):w.destroy()
        else:description.set('Configuração aplicada nesta sessão, mas o salvamento falhou. Confira Diagnóstico.')
    app.buttons(f,[('Aplicar',apply),('Restaurar padrão',lambda:(mode.set(perf.DEFAULT['mode']),palette.set(perf.DEFAULT['palette']),size.set(str(perf.DEFAULT['font'])),pin.set(True),motion.set(True))),('Cancelar',w.destroy)])
    return w
