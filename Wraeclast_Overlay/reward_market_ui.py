import json, tkinter as tk
from tkinter import ttk
import market_quotes as mq
import reward_market as rm


def open_reward_market(app):
    from suite_ui import panel,safe
    w,f=panel(app,'Recompensas — valor de mercado');scope=app.current;game,league,_=json.loads(scope)
    app.label(f,f'{game} / {league}. Compare opções mutuamente exclusivas e imediatas (ex.: recompensas do Ritual). Pontos da mecânica não são moeda. Não modela rerolls, deferrals ou risco da luta. Use nomes exatos do histórico.')
    app.label(f,'Formato: nome | pontos | taxa na unidade da cotação | material=qtd; categoria:material=qtd. Exemplo sintático: Opção A | 1200 | 0 | Exalted Orb=3')
    raw=app.text(f,6);r=ttk.Frame(f);r.pack(fill='x');points=tk.StringVar(value='3000');money=tk.StringVar(value='0')
    for label,v in [('Pontos disponíveis',points),('Limite de taxa monetária',money)]:ttk.Label(r,text=label).pack(side='left');ttk.Entry(r,textvariable=v,width=9).pack(side='left')
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmei quantidades, recompensas imediatas e taxas na unidade das cotações',variable=confirmed).pack(anchor='w')
    def report():
        if scope!=app.current:raise ValueError('Perfil mudou; reabra')
        x=rm.compare(app.market_history,game,league,app.get(raw),points.get(),money.get(),confirmed.get(),mq.configured_source(app));u=x['unit'];return '\n'.join([f'Fonte: {x["source"]} | unidade {u} | {x["excluded"]} opções fora do orçamento', 'Valor de referência (não garantia de venda); escolha no máximo uma opção.']+[f'{i+1}. {r["name"]}: bruto {r["gross"]:g} {u}; líquido estimado {r["net"]:g} {u}; {r["points"]:g} pontos; taxa {r["fee"]:g} {u}' for i,r in enumerate(x['rows'])])
    independent=tk.BooleanVar();ttk.Checkbutton(f,text='Para combinação: confirmei que posso adquirir cada opção uma vez, independentemente',variable=independent).pack(anchor='w')
    def combined():
        if scope!=app.current:raise ValueError('Perfil mudou; reabra')
        if not independent.get():raise ValueError('Confirme a independência das opções')
        x=rm.plan(app.market_history,game,league,app.get(raw),points.get(),money.get(),confirmed.get(),mq.configured_source(app));u=x['unit'] or 'unidade não disponível'
        return '\n'.join([f'Combinação ótima das opções informadas | fonte {x["source"] or "N/D"}',f'Líquido de referência {x["net"]:g} {u}; taxa {x["fee"]:g}; pontos {x["points"]:g}',f'Restam {x["point_remaining"]:g} pontos e {x["money_remaining"]:g} de orçamento.', 'Não modela reroll, adiamento, descontos ou regras especiais.']+[f'- {r["name"]}: {r["net"]:g} {u}' for r in x['selected']]+([] if x['selected'] else ['Nenhuma compra selecionada.']))
    app.buttons(f,[('Comparar recompensas',lambda:safe(app,out,report)),('Combinar opções',lambda:safe(app,out,combined)),('Copiar relatório',lambda:app.copy(app.get(out)))]);out=app.text(f,12);return w
