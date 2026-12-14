"""Explicit local market planning; scoped, no new polling or calls to game."""
import json, tkinter as tk
from tkinter import ttk
import mechanics_market as mm
import market_quotes as mq

EXAMPLE={'unit':'Chaos','capacities':{'Tribute':1000,'Chaos':5},'options':[
    {'name':'Compra A','group':'A','costs':{'Tribute':700,'Chaos':1},'materials':[{'category':'Currency','name':'Exalted Orb','quantity':3}]},
    {'name':'Adiar B','group':'B','kind':'reserve','required':True,'costs':{'Tribute':200}}]}


def open_mechanics_market(app):
    scope=app.current;game,league,_=json.loads(scope)
    w=tk.Toplevel(app.r);w.title('Recompensas e recursos — mercado local');w.geometry('800x670')
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,f'{game} / {league} • custos observados. Use Tribute ou recursos separados por tipo, mais a unidade monetária. Reservas são escolhas obrigatórias, não recompensas recebidas.')
    app.label(f,'JSON: unit, capacities e options. Cada compra contém costs e materials (category, name, quantity). group exclui alternativas. Sem cotação recente, não calcula.')
    raw=app.text(f,13);out=app.text(f,10);consent=tk.BooleanVar(master=w)
    ttk.Checkbutton(f,text='Conferi custos, quantidades, exclusões e origem autorizada',variable=consent).pack(anchor='w')
    def invalidate(*_):app.put(out,'Dados ou confirmação alterados. Calcule novamente.')
    def changed(e):
        if raw.edit_modified():raw.edit_modified(False);consent.set(False);invalidate()
    def example():
        consent.set(False);app.put(raw,json.dumps(EXAMPLE,ensure_ascii=False,indent=2));raw.edit_modified(False);invalidate()
    def run():
        try:
            if app.current!=scope or tuple(app.qscope())!=(game,league):raise ValueError('Perfil mudou; reabra')
            text=app.get(raw)
            if len(text)>50000:raise ValueError('Entrada excessiva')
            x=mm.optimize(app.market_history,game,league,json.loads(text),consent.get(),mq.configured_source(app))
            app.put(out,mm.report(x));return True
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:app.put(out,'Não concluído: '+str(e));return False
    def copy():
        if run():app.copy(app.get(out))
    raw.bind('<<Modified>>',changed);consent.trace_add('write',invalidate);example()
    app.buttons(f,[('Exemplo de formato',example),('Otimizar com preços',run),('Copiar cálculo atualizado',copy)])
    return w
