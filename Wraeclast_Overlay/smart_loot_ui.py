"""On-demand loot and trade review, scoped to the active character."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import time
import smart_loot as sl
import comparable_ui
import lootcraft as lc
from offer_session import session,describe


def open_review(app):
    profile=app.current;game,league=app.qscope()
    w=tk.Toplevel(app.r);w.title('Smart Loot & Trade — '+game+' / '+league);w.geometry('780x670');w.minsize(600,480)
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,'Avaliação local por coleta de ofertas; coleta ao vivo PENDENTE. Referências de uniques/currencies são estimativas; raros exigem anúncios equivalentes. Sem compra ou descarte automático.')
    raw=app.text(f,5);app.put(raw,app.get(app.lootraw));r=ttk.Frame(f);r.pack(fill='x')
    unit=tk.StringVar(value=app.qval('tradeunit'));budget=tk.StringVar(value=app.qval('tradebudget'));confirmed=tk.BooleanVar(value=False)
    for title,v in [('Moeda',unit),('Teto',budget)]:
        ttk.Label(r,text=title).pack(side='left');ttk.Entry(r,textvariable=v,width=12).pack(side='left',padx=4)
    app.label(f,'Preços unitários de anúncios comparáveis (manuais, um por linha).')
    quotes=app.text(f,3);app.put(quotes,app.get(app.tradequotes))
    ttk.Checkbutton(f,text='Conferi mesma base, mods/variante, estado, quantidade e moeda',variable=confirmed).pack(anchor='w')
    out=app.text(f,12);last={}
    def guard():
        if app.current!=profile:raise ValueError('Perfil mudou: feche e reabra este painel.')
    def analyze():
        last.clear()
        try:
            guard();txt=app.get(raw);it=sl.identity(txt);rows=app.market_history.exact(game,league,it['name']);result=sl.review(txt,lc.targets(app.get(app.qtargets)),app.qval('ilvl'),app.get(app.old),game,league,rows)
            lines=[result['decision'],f"{it['name']} | {it['base']} | {it['rarity']} | ilvl {it['ilvl'] or 'N/D'}",'Alvos: '+', '.join(result['hits']),'Ausentes/não reconhecidos: '+', '.join(result['unknown']),'Abaixo: '+', '.join(result['miss'])]
            if result['delta']:lines.append('Diferenças literais (mesma base, não DPS): '+str(result['delta']))
            lines.append('\n'+describe(app,txt))
            lines.append('\nReferências do histórico — não preço do item exato:')
            for row in result['references'][:12]:
                lines.append(f"{row['price']:g} {row['unit']}/un. | {row.get('variant') or 'variante não informada'} | corrupção {row.get('corrupted')} | {'recente' if row['recent'] else 'ANTIGA'} | {time.strftime('%d/%m %H:%M',time.localtime(row['stamp']))} | fonte {row.get('source','N/D')}")
            if not result['references']:lines.append('Sem referência compatível. Preço desconhecido.')
            if app.get(quotes).strip():
                x=sl.offers(app.get(quotes),budget.get(),unit.get(),game,league,confirmed.get())
                lines+=['\nAnúncios informados manualmente; não vendas confirmadas.',f"{x['count']} anúncios | mín. {x['minimum']:g} | mediana {x['median']:g} | máx. {x['maximum']:g} {x['unit']}",f"{x['within']}/{x['count']} dentro do teto de {x['budget']:g} {x['unit']}"]
                if x['small']:lines.append('Amostra pequena (<5); não inferir preço de venda.')
                if x['low']:lines.append('Ofertas muito abaixo da mediana: revisar disponibilidade/equivalência; não excluídas.')
            lines.append('\nNunca descarte com base em ausência de cotação. Automação de mercado é requisito aberto da versão 1.0.')
            report='\n'.join(lines);app.put(out,report);last.update(item=it,report=report,raw=txt)
        except Exception as e:app.put(out,str(e))
    def clipboard():
        try:guard();app.put(raw,w.clipboard_get());confirmed.set(False);app.put(quotes,'');last.clear();analyze()
        except Exception as e:app.put(out,str(e))
    def transfer():
        try:
            guard();it=sl.identity(app.get(raw));lc.trade_brief(game,league,it['base'] or it['name'],'',budget.get(),unit.get());app.put(app.lootraw,app.get(raw));app.qvars['tradebase'][0].set(it['base'] or it['name']);app.qvars['tradebudget'][0].set(budget.get());app.qvars['tradeunit'][0].set(unit.get());app.put(app.tradequotes,app.get(quotes) if confirmed.get() else '');app.go('qol');app.qnb.select(app.qtabs['trade']);w.destroy()
        except Exception as e:app.put(out,str(e))
    def comparables():
        try:guard();comparable_ui.open_comparables(app,app.get(raw))
        except Exception as e:app.put(out,str(e))
    def load_offers():
        try:
            guard();path=filedialog.askopenfilename(parent=w,filetypes=[('Ofertas JSON','*.json')])
            if not path:return
            if not messagebox.askyesno('Importar coleta','Confirma origem autorizada e textos completos? A coleta será reutilizada neste perfil até expirar ou ser removida.',parent=w):return
            guard();session(app).import_snapshot(profile,game,league,path,True);analyze()
        except Exception as e:app.put(out,str(e))
    def clear_offers():
        try:guard();session(app).clear_import(profile,game,league);analyze()
        except Exception as e:app.put(out,str(e))
    def save():
        analyze()
        if last:app.qadd(last['item']['name'],'Loot',last['report']+'\n\n'+last['raw'])
    app.buttons(f,[('Ler clipboard',clipboard),('Analisar',analyze),('Salvar revisão',save),('Enviar ao Smart Trade',transfer),('Comparáveis JSON',comparables)])
    app.buttons(f,[('Importar coleta de ofertas',load_offers),('Remover coleta importada',clear_offers)])
    # Invalidate equivalence confirmation on edits, not merely on clipboard use.
    def changed(event):
        if event.widget.edit_modified():confirmed.set(False);last.clear();event.widget.edit_modified(False)
    for widget in (raw,quotes):widget.edit_modified(False);widget.bind('<<Modified>>',changed)
    unit.trace_add('write',lambda *_:confirmed.set(False))
    return w
