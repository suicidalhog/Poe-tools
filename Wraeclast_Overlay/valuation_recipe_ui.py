"""Separate on-demand scenario; does not persist estimated prices in craft fields."""
import tkinter as tk
from tkinter import ttk
import market_comparables as mc
import market_quotes as mq
import valuation_recipe as vr
import lootcraft as lc
from offer_session import session


def open_recipe(app,path,target,profile,game,league):
    w=tk.Toplevel(app.r);w.title('Custo de aquisição + materiais — '+game+' / '+league);w.geometry('780x700')
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,'Cole a base inicial completa e informe materiais para uma tentativa. Compara medianas exatas de arquivo ou das coletas locais desta sessão com cotações recentes do histórico. Não valida a receita nem calcula lucro esperado.')
    try:
        it=lc.item(target);app.label(f,f"Alvo: {it['name']} | {it['base']} | ilvl {it['ilvl']}")
    except ValueError:app.label(f,'Alvo inválido; volte ao painel de comparáveis.')
    base=app.text(f,6);app.label(f,'Materiais: nome; quantidade ou categoria; nome; quantidade, um por linha.');mats=app.text(f,4)
    row=ttk.Frame(f);row.pack(fill='x');budget=tk.StringVar();ttk.Label(row,text='Orçamento na unidade do snapshot').pack(side='left');ttk.Entry(row,textvariable=budget,width=12).pack(side='left')
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Conferi origem autorizada, textos completos, unidade e materiais de uma tentativa',variable=confirmed).pack(anchor='w')
    mode=tk.BooleanVar(value=not bool(path));ttk.Checkbutton(f,text='Usar coletas locais desta sessão',variable=mode,command=lambda:confirmed.set(False)).pack(anchor='w')
    out=app.text(f,12)
    def calc(save=False):
        try:
            if profile!=app.current:raise ValueError('Perfil mudou; reabra')
            if not confirmed.get():raise ValueError('Confirme origem e materiais')
            start=app.get(base)
            if mode.get():
                s=session(app).get(profile,game,league,start);t=session(app).get(profile,game,league,target)
            else:s=mc.load(path,game,league);t=None
            x=vr.scenario(app.market_history,s,start,target,app.get(mats),budget.get(),True,mq.configured_source(app),target_snapshot=t);r=vr.report(x);app.put(out,r)
            if save:app.qadd('Aquisição + materiais','Craft',r+'\n\nBASE:\n'+start+'\n\nALVO:\n'+target)
        except Exception as e:app.put(out,str(e))
    def changed(event):
        if event.widget.edit_modified():confirmed.set(False);event.widget.edit_modified(False);app.put(out,'')
    for widget in (base,mats):widget.edit_modified(False);widget.bind('<<Modified>>',changed)
    def query(txt):
        try:
            if profile!=app.current or tuple(app.qscope())!=(game,league):raise ValueError('Perfil mudou; reabra')
            from offer_bridge_ui import open_provider
            open_provider(app,txt,profile,game,league)
        except Exception as e:app.put(out,str(e))
    app.buttons(f,[('Consultar base',lambda:query(app.get(base))),('Consultar alvo',lambda:query(target))])
    app.buttons(f,[('Calcular custo',calc),('Salvar cenário',lambda:calc(True))]);return w
