"""Read-only valuation from a user-selected authorized offer export."""
import tkinter as tk
from tkinter import ttk,filedialog
import time
import market_comparables as mc
import lootcraft as lc


def open_comparables(app,initial=None):
    profile=app.current;game,league=app.qscope()
    w=tk.Toplevel(app.r);w.title('Comparáveis — '+game+' / '+league);w.geometry('800x690')
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,'Importe JSON de ofertas públicas autorizadas (formato Wraeclast v1). Importação manual ou consulta explícita ao provedor local (se configurado). Copie texto avançado completo do item.')
    raw=app.text(f,6);app.put(raw,app.get(app.lootraw) if initial is None else initial);path=tk.StringVar();ttk.Entry(f,textvariable=path).pack(fill='x')
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Conferi origem autorizada e textos completos do item e das ofertas',variable=confirmed).pack(anchor='w')
    row=ttk.Frame(f);row.pack(fill='x');tol=tk.StringVar(value='10');budget=tk.StringVar();craft=tk.StringVar()
    ttk.Label(row,text='Rolls próximos ±%').pack(side='left');ttk.Combobox(row,textvariable=tol,values=('5','10','20'),state='readonly',width=4).pack(side='left',padx=3)
    ttk.Label(row,text='Orçamento na moeda do JSON').pack(side='left');ttk.Entry(row,textvariable=budget,width=10).pack(side='left',padx=3)
    ttk.Label(row,text='Custo de craft informado').pack(side='left');ttk.Entry(row,textvariable=craft,width=10).pack(side='left',padx=3)
    out=app.text(f,15)
    def guard():
        if profile!=app.current:raise ValueError('Perfil mudou; reabra o painel')
    def analyze(near=False,compare=False,save=False):
        try:
            guard()
            if not confirmed.get():raise ValueError('Confirme texto avançado completo e origem autorizada')
            txt=app.get(raw);snapshot=mc.load(path.get(),game,league);x=mc.evaluate(snapshot,txt,confirmed.get())
            lines=[f"{x['count']} ofertas de texto idêntico (nome raro ignorado); {x['skipped']} descartadas na validação.",f"{game} / {league} | Fonte declarada: {x['source']} | {time.strftime('%Y-%m-%d %H:%M:%S %z',time.localtime(x['observed_at']))}"]
            if x['count']:lines.append(f"Anúncios observados: {x['minimum']:g}–{x['maximum']:g} {x['unit']}")
            if x['median'] is not None:lines.append(f"Mediana {x['median']:g}; faixa central {x['lower']:g}–{x['upper']:g} {x['unit']}")
            else:lines.append('Amostra insuficiente (<5): preço do item desconhecido.')
            lines.append('Não são vendas confirmadas. Texto idêntico não comprova estados ocultos ou disponibilidade atual; confira no trade. Não libera o requisito de mercado automático.')
            if near:
                v=mc.nearby(snapshot,txt,confirmed.get(),int(tol.get()))
                lines.append(f"\nRolls próximos ±{v['tolerance']}% por linha reconhecida (não equivalentes): {v['count']}")
                if not v['supported']:lines.append('Texto fora do subconjunto de raros comuns em inglês; mantenha análise literal.')
                if v['count']:lines.append(f"Anúncios próximos: {v['minimum']:g}–{v['maximum']:g} {x['unit']} | maior desvio {v['maximum_deviation']:.2f}%")
                if v['median'] is not None:lines.append(f"Mediana descritiva dos próximos: {v['median']:g} {x['unit']}; NÃO é preço do item alvo.")
                lines.append('Não inferimos tiers, equivalência, preço ajustado ou liquidez. Não combinamos as duas amostras.')
            if compare:
                b=mc.exact_budget(x,budget.get(),craft.get())
                lines.append(f"\nOrçamento {b['budget']:g} {b['unit']}; mediana exata {'dentro' if b['within'] else 'fora'} do teto.")
                lines.append('Há anúncio observado dentro do teto.' if b['observed_min_within'] else 'Nenhum anúncio observado dentro do teto.')
                if b['difference'] is not None:lines.append(f"Mediana menos custo de craft informado: {b['difference']:+g} {b['unit']}. Não considera chance de falha ou revenda; não é lucro esperado.")
            report='\n'.join(lines);app.put(out,report)
            if save:app.qadd(lc.item(txt)['name'],'Loot',report+'\n\n'+txt)
        except Exception as e:app.put(out,str(e))
    def recipe():
        try:
            guard()
            if not confirmed.get():raise ValueError('Confirme origem e texto completo')
            from valuation_recipe_ui import open_recipe
            open_recipe(app,path.get(),app.get(raw),profile,game,league)
        except Exception as e:app.put(out,str(e))
    def choose():
        p=filedialog.askopenfilename(parent=w,filetypes=[('Ofertas JSON','*.json')]);
        if p:path.set(p)
    def clipboard():
        try:guard();app.put(raw,w.clipboard_get());confirmed.set(False);app.put(out,'')
        except Exception as e:app.put(out,str(e))
    def changed(event):
        if raw.edit_modified():confirmed.set(False);raw.edit_modified(False)
    raw.edit_modified(False);raw.bind('<<Modified>>',changed);path.trace_add('write',lambda *_:confirmed.set(False))
    app.buttons(f,[('Ler clipboard',clipboard),('Selecionar JSON',choose),('Avaliar comparáveis',analyze)])
    app.buttons(f,[('Rolls próximos',lambda:analyze(near=True)),('Comparar orçamento',lambda:analyze(compare=True)),('Salvar revisão',lambda:analyze(near=True,save=True)),('Custo de aquisição + materiais',recipe)])
    def provider():
        try:
            guard()
            from offer_bridge_ui import open_provider
            open_provider(app,app.get(raw),profile,game,league)
        except Exception as e:app.put(out,str(e))
    app.buttons(f,[('Provedor local de ofertas',provider)])
    return w
