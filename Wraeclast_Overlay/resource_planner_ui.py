"""Resource planning for user-observed offers. No invented game rules."""
import json,tkinter as tk
from tkinter import ttk
import resource_planner as rp

EXAMPLE={'capacities':{'Tribute atual':100,'Currency':10},'options':[{'name':'Comprar A','group':'A','kind':'buy','costs':{'Tribute atual':70,'Currency':2},'net_value':8},{'name':'Reservar B','group':'B','kind':'reserve','required':True,'costs':{'Tribute atual':20},'net_value':None}]}

def open_resources(app):
    scope=app.current;w=tk.Toplevel(app.r);w.title('Planejador de recursos — Ritual / Expedition');w.geometry('780x620');f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    app.label(f,'Ritual: informe Tribute exibido; reserva/adiamento escolhido explicitamente não conta como recompensa recebida. Expedition: use um recurso por tipo de artefato. Sem previsão de retorno, reroll ou regras por patch. Valores líquidos em uma única moeda informada por você.')
    consent=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmei valores, custos, condições e grupos mutuamente exclusivos',variable=consent).pack(anchor='w')
    raw=app.text(f,14);out=app.text(f,9)
    def example():consent.set(False);app.put(raw,json.dumps(EXAMPLE,ensure_ascii=False,indent=2))
    def run():
        try:
            if scope!=app.current:raise ValueError('Perfil mudou; reabra o painel')
            text=app.get(raw)
            if len(text)>50000:raise ValueError('Entrada excessiva')
            data=json.loads(text);result=rp.plan(data['capacities'],data['options'],consent.get());app.put(out,json.dumps(result,ensure_ascii=False,indent=2))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def changed(e):
        if raw.edit_modified():raw.edit_modified(False);consent.set(False);app.put(out,'Revise e confirme os dados alterados.')
    raw.bind('<<Modified>>',changed);example();app.buttons(f,[('Exemplo fictício',example),('Otimizar recursos',run),('Copiar resultado',lambda:app.copy(app.get(out)))])
    return w
