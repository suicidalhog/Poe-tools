"""Explicit local inputs; reference to current PoB, no automatic changes."""
import json
import tkinter as tk
from tkinter import ttk
import intelligence as bi
from builder_utilities import reservation_plan,chromatic_plan


def open_utilities(app):
    scope=app.current;raw=app.raw_pob;game=json.loads(scope)[0]
    w=tk.Toplevel(app.r);w.title('Builder — Mana / Spirit / Sockets');w.geometry('780x630');w.minsize(550,400)
    f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    snap=bi.snapshot(raw) if raw else None
    app.label(f,'Perfil ativo: '+game+' | '+(snap['class']+' / '+snap['asc']+' | PoB '+snap['hash'][:12] if snap else 'sem PoB'))
    if snap:app.label(f,'Recursos salvos no PoB (não recalculados): '+', '.join(f'{k}={v:g}' for k,v in snap['stats'].items() if k in ('Mana','Spirit','Life')))
    app.label(f,'Edite o JSON ilustrativo. Reservas finais inteiras, um conjunto de armas por cálculo. Prioridades são escolhidas por você. Não altera o PoB.')
    mode=tk.StringVar(value='Reserva');ttk.Combobox(f,textvariable=mode,values=['Reserva','Sockets RGB'] if game=='PoE 1' else ['Reserva'],state='readonly').pack(anchor='w')
    src=app.text(f,13);out=app.text(f,10)
    def template(*_):
        if mode.get()=='Reserva':
            data={'resource':'Mana' if game=='PoE 1' else 'Spirit','capacity':100,'reserve':10,'skills':[{'name':'Exemplo A','cost':40,'priority':3,'required':True},{'name':'Exemplo B','cost':30,'priority':2},{'name':'Exemplo C','cost':30,'priority':1}]}
        else:data={'desired':[1,1,2],'probabilities':['0.2','0.2','0.6'],'methods':[{'name':'Exemplo livre','forced':[0,0,0],'cost':1},{'name':'Exemplo garantido R','forced':[1,0,0],'cost':4}]}
        app.put(src,json.dumps(data,ensure_ascii=False,indent=2));app.put(out,'Exemplo fictício. Informe dados do jogo/PoB e custos na mesma unidade. RGB: modelo independente, sem branco, não é uma fórmula oficial.')
    def run():
        try:
            if app.current!=scope or app.raw_pob!=raw:raise ValueError('Build/perfil mudou; reabra o painel')
            if len(app.get(src))>32000:raise ValueError('Entrada excede limite')
            d=json.loads(app.get(src));r=reservation_plan(game,**d) if mode.get()=='Reserva' else chromatic_plan(game,**d)
            app.put(out,'MODELO LOCAL — entradas fornecidas; não certifica gameplay.\n'+json.dumps(r,ensure_ascii=False,indent=2))
        except Exception as exc:app.put(out,'Não concluído: '+str(exc))
    mode.trace_add('write',template);template()
    app.buttons(f,[('Calcular',run),('Copiar resultado',lambda:app.copy(app.get(out))),('Craft of Exile',lambda:app.open('https://www.craftofexile.com/?game='+('poe1' if game=='PoE 1' else 'poe2')))])
    if game=='PoE 1':app.buttons(f,[('Vorici (referência)',lambda:app.open('https://siveran.github.io/calc.html')),('Mana (referência)',lambda:app.open('https://poe.mikelat.com/'))])
    return w
