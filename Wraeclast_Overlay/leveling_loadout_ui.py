"""Explicit handoff of reference loadouts to the existing item comparator."""
import tkinter as tk
from tkinter import ttk, messagebox
from leveling_loadout import loadout
from engine import item_label
from tkinter import simpledialog
from offer_session import session
from leveling_shopping import plan,report
import json


def open_loadout(app):
    if not app.raw_pob:
        app.status.set('Importe ou sorteie um PoB primeiro.');return
    try:
        level=int(app.lv.get());data=loadout(app.raw_pob,level)
    except Exception as e:app.status.set(str(e));return
    scope=app.current;raw=app.raw_pob
    w=tk.Toplevel(app.r);w.title('Equipamentos do leveling — referência PoB');w.geometry('690x430');w.minsize(450,340)
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,f'Nível {level} • {data["gear_note"]}. Itens do plano, não inventário. Comparação literal, não DPS/EHP. Confirme requisitos e preços antes de comprar.')
    status=tk.StringVar(value='Selecione um slot do próximo conjunto.');ttk.Label(f,textvariable=status,wraplength=630).pack(anchor='w')
    tree=ttk.Treeview(f,columns=('slot','current','next'),show='headings',height=7)
    for k,title,width in [('slot','Slot',100),('current','Referência atual',230),('next','Próximo estágio',230)]:tree.heading(k,text=title);tree.column(k,width=width)
    tree.pack(fill='both',expand=True);out=app.text(f,6)
    rows=[]
    for slot,new in (data['next_gear'] or {}).items():
        old=(data['gear'] or {}).get(slot)
        rows.append((slot,old,new));tree.insert('','end',iid=str(len(rows)-1),values=(slot,item_label(old) if old else 'N/D',item_label(new)))
    if not rows:status.set('Sem próximo conjunto de equipamentos explícito e inequívoco no PoB.')
    def selected():
        if app.current!=scope or app.raw_pob!=raw or app.lv.get()!=str(level):raise ValueError('Perfil, build ou nível mudou; reabra este painel.')
        ids=tree.selection()
        if not ids:raise ValueError('Selecione um slot.')
        return rows[int(ids[0])]
    def detail(_=None):
        try:slot,old,new=selected();app.put(out,'REFERÊNCIA ATUAL:\n'+(old or 'N/D')+'\n\nPRÓXIMO ESTÁGIO:\n'+new)
        except Exception as e:status.set(str(e))
    def compare():
        try:
            slot,old,new=selected()
            if not old:raise ValueError('Sem item de referência no mesmo slot; copie o próximo item para revisão manual.')
            if not messagebox.askyesno('Comparação de referências','Substituir os textos temporários do comparador? Não altera o PoB nem o personagem.',parent=w):return
            app.put(app.old,old);app.put(app.new,new);app.go('items');app.compare_items();w.destroy()
        except Exception as e:status.set(str(e))
    def copy():
        try:app.copy(selected()[2]);status.set('Texto original do PoB copiado. Pode não ser equivalente ao clipboard do jogo.')
        except Exception as e:status.set(str(e))
    def basket():
        try:
            if app.current!=scope or app.raw_pob!=raw or app.lv.get()!=str(level):raise ValueError('Perfil, build ou nível mudou; reabra este painel.')
            game,league,_=json.loads(scope);snap=session(app).imported(scope,game,league)
            value=simpledialog.askstring('Orçamento de referência',f'Informe o orçamento total em {snap["unit"]}. Confirme que a coleta foi obtida de origem autorizada e o PoB é apenas referência.',parent=w)
            if value is None:return
            if app.current!=scope or app.raw_pob!=raw or app.lv.get()!=str(level) or session(app).imported(scope,game,league)!=snap:raise ValueError('Contexto ou coleta mudou; reabra ou recalcule.')
            app.put(out,report(plan(raw,level,snap,game,league,snap['unit'],value,True)));status.set('Cesta calculada com a coleta importada; não é inventário ou compra garantida.')
        except Exception as e:app.put(out,'Cesta indisponível: '+str(e));status.set('Revise os dados.')
    def requirements():
        try:
            if app.current!=scope or app.raw_pob!=raw or app.lv.get()!=str(level):raise ValueError('Perfil, build ou nível mudou; reabra.')
            target=simpledialog.askinteger('Checklist de estágio','Nível do cenário (conjuntos e árvore com título explícito):',parent=w,minvalue=1,maxvalue=100,initialvalue=level)
            if target is None:return
            if app.current!=scope or app.raw_pob!=raw or app.lv.get()!=str(level):raise ValueError('Contexto alterado; reabra.')
            from leveling_requirements import stage
            from build_requirements_ui import open_requirements
            game,league,_=json.loads(scope);text,seed,labels=stage(raw,target,game,league)
            open_requirements(app,text,seed,False,f'Leveling {target}: '+ ' / '.join(labels.values())+' — cenário separado, sem publicar na build ativa.')
        except Exception as e:status.set(str(e))
    tree.bind('<<TreeviewSelect>>',detail);app.buttons(f,[('Comparar referências',compare),('Copiar próximo item PoB',copy),('Cesta do próximo estágio',basket),('Requisitos por estágio',requirements)])
    return w
