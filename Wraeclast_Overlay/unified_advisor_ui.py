"""Single explicit report, scoped to the active profile. No polling or network."""
import json,tkinter as tk
from tkinter import ttk
import unified_advisor as ua
from offer_session import session
from offer_bridge_ui import open_provider
import market_quotes as mq
import engine_metrics
from build_requirements_ui import open_requirements


def open_unified(app):
    scope=app.current;game,league,character=json.loads(scope)
    w=tk.Toplevel(app.r);w.title('Advisor unificado — '+character);w.geometry('900x760');w.minsize(600,500)
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,f'{game} / {league}. Análises independentes, não plano de gasto cumulativo. Métricas salvas; preços anunciados; sem consulta automática.')
    r=ttk.Frame(f);r.pack(fill='x');vs={}
    for label,default in [('Orçamento','10'),('Unidade','Divine'),('Minutos','60'),('Res. alvo','75'),('Vida alvo','0'),('EHP alvo','0'),('DPS alvo','0')]:
        q=ttk.Frame(r);q.pack(side='left');ttk.Label(q,text=label).pack();v=tk.StringVar(value=default);vs[label]=v;ttk.Entry(q,textvariable=v,width=11).pack()
    goal=tk.StringVar(value='Balanceado');ttk.Combobox(f,textvariable=goal,values=['Balanceado','DPS','EHP'],state='readonly',width=14).pack(anchor='w')
    app.label(f,'Alvo / equipamento (texto avançado completo)');item=app.text(f,4);app.put(item,app.get(app.new))
    app.label(f,'Base inicial opcional');base=app.text(f,4)
    app.label(f,'Materiais de uma tentativa: nome; quantidade ou categoria; nome; quantidade');mats=app.text(f,2)
    consent=tk.BooleanVar();ttk.Checkbutton(f,text='Conferi origem autorizada, textos completos e materiais de uma tentativa',variable=consent).pack(anchor='w')
    out=app.text(f,14)
    def guard():
        if app.current!=scope or tuple(app.qscope())!=(game,league):raise ValueError('Perfil mudou; reabra o Advisor')
    def run():
        try:
            guard();v={k:x.get() for k,x in vs.items()}
            text=ua.report(profile=scope,game=game,league=league,character=character,data=app.db['profiles'][scope],raw_pob=app.raw_pob,offers=session(app),history=app.market_history,item=app.get(item),base=app.get(base),materials=app.get(mats),budget=v['Orçamento'],unit=v['Unidade'],minutes=v['Minutos'],targets=tuple(v[k] for k in ('Res. alvo','Vida alvo','EHP alvo','DPS alvo')),goal=goal.get(),map_text=app.get(app.mraw),flags={k:x.get() for k,x in app.mflags.items()},custom=app.get(app.mcustom) if hasattr(app,"mcustom") else "",source=mq.configured_source(app),confirmed=consent.get(),calculated=engine_metrics.current(getattr(app,"engine_metrics_record",None),scope,app.raw_pob),requirements=getattr(app,"requirements_record",None),upgrade_requirements=getattr(app,"upgrade_requirements_record",None))
            app.put(out,text)
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def query(widget):
        try:guard();open_provider(app,app.get(widget),scope,game,league)
        except ValueError as e:app.put(out,str(e))
    def invalidate(*_):app.put(out,'Atualize o relatório após alterar os dados.')
    def change(e):
        if e.widget.edit_modified():e.widget.edit_modified(False);consent.set(False);invalidate()
    for t in (item,base,mats):t.edit_modified(False);t.bind('<<Modified>>',change)
    for v in (*vs.values(),goal,consent):v.trace_add('write',invalidate)
    def copy():
        run();app.copy(app.get(out))
    app.buttons(f,[('Analisar tudo',run),('Consultar alvo',lambda:query(item)),('Consultar base',lambda:query(base)),('Copiar relatório atualizado',copy),('Requisitos / recursos',lambda:open_requirements(app))])
    run();return w
