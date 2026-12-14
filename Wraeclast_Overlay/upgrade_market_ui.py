"""On-demand market upgrade audit; no CLI calls and no persistent private imports."""
import json, tkinter as tk
from tkinter import ttk,filedialog
from pathlib import Path
import intelligence as bi
import market_comparables as mc
import upgrade_market as um
from engine import MAX_XML
from offer_session import session


def open_upgrade_market(app):
    from suite_ui import panel,safe
    w,f=panel(app,'Upgrade Advisor — PoB + mercado');scope=app.current;raw=app.raw_pob;game,league,_=json.loads(scope)
    app.label(f,f'{game} / {league}: compara métricas salvas, não executa PoB. Exige dois XMLs com um único slot alterado, texto avançado do candidato e ofertas autorizadas recentes. Não soma ganhos de upgrades.')
    state={'snapshot':None,'audit':None,'rows':[]};status=tk.StringVar(value='Importe uma coleta de ofertas e um XML candidato.');ttk.Label(f,textvariable=status,wraplength=790).pack(anchor='w')
    r=ttk.Frame(f);r.pack(fill='x');slot=tk.StringVar(value=app.slot.get());ttk.Label(r,text='Slot').pack(side='left');ttk.Combobox(r,textvariable=slot,values=list(app.build.get('slots',{})),state='readonly',width=18).pack(side='left')
    budget=tk.StringVar(value='10');ttk.Label(r,text='Orçamento na unidade da coleta').pack(side='left');ttk.Entry(r,textvariable=budget,width=8).pack(side='left')
    goal=tk.StringVar(value='Balanceado');ttk.Combobox(r,textvariable=goal,values=['Balanceado','DPS','EHP'],state='readonly',width=12).pack(side='left')
    r2=ttk.Frame(f);r2.pack(fill='x');dl=tk.StringVar(value='0');hl=tk.StringVar(value='0')
    for label,v in [('Perda DPS máxima %',dl),('Perda EHP máxima %',hl)]:ttk.Label(r2,text=label).pack(side='left');ttk.Entry(r2,textvariable=v,width=6).pack(side='left')
    app.label(f,'Item do XML candidato (somente leitura)');itemp=app.text(f,4);itemp.configure(state='disabled');app.label(f,'Texto avançado copiado do jogo para consultar ofertas exatas');item=app.text(f,4);app.put(item,app.get(app.new))
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmei equivalência do item, jogo/patch, mesma habilidade e origem autorizada das ofertas',variable=confirmed).pack(anchor='w')
    mode=tk.BooleanVar();ttk.Checkbutton(f,text='Usar consultas locais desta sessão',variable=mode,command=lambda: (state['rows'].clear(),confirmed.set(False))).pack(anchor='w')
    def guard():
        if scope!=app.current or raw!=app.raw_pob:raise ValueError('Perfil/build mudou; reabra')
        if not raw:raise ValueError('Importe a build de referência')
    def invalidate(*_):
        state['audit']=None;confirmed.set(False);itemp.configure(state='normal');app.put(itemp,'');itemp.configure(state='disabled')
    slot.trace_add('write',invalidate)
    def load_market():
        guard();p=filedialog.askopenfilename(parent=w,filetypes=[('Ofertas JSON','*.json')]);
        if not p:return 'Importação cancelada'
        state['snapshot']=mc.load(p,game,league);state['rows']=[];confirmed.set(False);s=state['snapshot'];status.set(f'Fonte {s["source"]} | unidade {s["unit"]} | {len(s["rows"])} ofertas aceitas; ranking anterior limpo.');return status.get()
    def load_candidate():
        guard();p=filedialog.askopenfilename(parent=w,filetypes=[('PoB XML','*.xml')]);
        if not p:return 'Importação cancelada'
        invalidate()
        if Path(p).stat().st_size>MAX_XML:raise ValueError('XML excessivo')
        a=um.audit(raw,Path(p).read_text(encoding='utf-8-sig'),slot.get());state['audit']=a;itemp.configure(state='normal');app.put(itemp,a['item_text']);itemp.configure(state='disabled');return 'Auditoria estrutural passou: apenas '+a['slot']+' mudou. Confira os textos antes de precificar.'
    def add():
        guard()
        if not state['audit']:raise ValueError('Importe XML candidato')
        s=session(app).get(scope,game,league,app.get(item)) if mode.get() else state['snapshot']
        if not s:raise ValueError('Importe coleta')
        x=um.price_candidate(state['audit'],s,app.get(item),confirmed.get());rows=state['rows']
        if mode.get():um.rank_session([*rows,x],bi.snapshot(raw)['hash'],game,league,1e12)
        if any(r['candidate']==x['candidate'] for r in rows):raise ValueError('Candidato já adicionado')
        if len(rows)>=30:raise ValueError('Limite de 30 candidatos por coleta')
        rows.append(x);return f'{x["name"]} | {x["price"]:g} {x["unit"]} (mediana de {x["count"]} anúncios) | DPS {x["dps"]:+.2f}% | EHP {x["ehp"]:+.2f}%'
    def ranking():
        guard()
        if mode.get():rows=um.rank_session(state['rows'],bi.snapshot(raw)['hash'],game,league,budget.get(),goal.get(),dl.get(),hl.get())
        else:
            if not state['snapshot']:raise ValueError('Importe ofertas')
            rows=um.rank(state['rows'],bi.snapshot(raw)['hash'],state['snapshot'],budget.get(),goal.get(),dl.get(),hl.get())
        return '\n'.join(f'{i+1}. {x["name"]} | DPS {x["dps"]:+.2f}% | EHP {x["ehp"]:+.2f}% | {x["price"]:g} {x["unit"]} | ganho/unidade {x["score"]:.3g} | n={x["count"]}' for i,x in enumerate(rows)) or 'Nenhum candidato atende orçamento, metas e limites.'
    def query():
        guard()
        from offer_bridge_ui import open_provider
        open_provider(app,app.get(item),scope,game,league)
        return 'Consulta aberta; após receber ofertas, ative modo sessão e confirme equivalência.'
    app.buttons(f,[('Consultar candidato',lambda:safe(app,out,query))]);app.buttons(f,[('Ofertas JSON',lambda:safe(app,out,load_market)),('XML candidato',lambda:safe(app,out,load_candidate)),('Precificar e adicionar',lambda:safe(app,out,add)),('Ranking',lambda:safe(app,out,ranking))]);out=app.text(f,7)
    def edited(event=None):
        if item.edit_modified():
            confirmed.set(False);item.edit_modified(False)
    item.edit_modified(False);item.bind('<<Modified>>',edited);return w
