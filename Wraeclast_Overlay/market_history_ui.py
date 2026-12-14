"""On-demand history dashboard; no additional polling or network."""
import json, time, tkinter as tk
import economy, datahub
from tkinter import ttk
from market_history import freshness, alert, convert_snapshot
from lootcraft import number

def stamp(t):return time.strftime('%d/%m/%Y %H:%M',time.localtime(t)) if t is not None else '—'
def open_history(app):
    profile=app.current;game,league,_=json.loads(profile);db=app.market_history
    w=tk.Toplevel(app.r);w.title('Smart Economy • Histórico e favoritos');w.geometry('1000x650');w.minsize(640,450)
    f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    ttk.Label(f,text=f'{game} / {league} • estimativas do backend configurado; não são ofertas individuais',wraplength=850).pack(anchor='w')
    ttk.Label(f,text='Sem novas consultas. Retenção na sincronização: 90 dias / 100 mil observações; favoritos por jogo e liga.').pack(anchor='w')
    line=ttk.Frame(f);line.pack(fill='x');query=tk.StringVar();cat=tk.StringVar();only=tk.BooleanVar();msg=tk.StringVar(value='')
    ttk.Entry(line,textvariable=query,width=22).pack(side='left');ttk.Combobox(line,textvariable=cat,values=['','Currency',*economy.CATEGORIES[game][1:],*datahub.UNIQUE[game]],state='readonly',width=18).pack(side='left');ttk.Checkbutton(line,text='Só favoritos',variable=only).pack(side='left')
    cols=('name','cat','price','unit','date','source','alert');area=ttk.Frame(f);area.pack(fill='both',expand=True);tree=ttk.Treeview(area,columns=cols,show='headings',height=9,selectmode='extended');
    for k,label,width in zip(cols,['Item / variante','Categoria','Preço','Unidade','Coleta em','Fonte / estado','Alerta'],[205,100,75,85,135,145,125]):tree.heading(k,text=label);tree.column(k,width=width,minwidth=55)
    sx=ttk.Scrollbar(area,orient='horizontal',command=tree.xview);sx.pack(side='bottom',fill='x');sb=ttk.Scrollbar(area,orient='vertical',command=tree.yview);sb.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True);tree.configure(yscrollcommand=sb.set,xscrollcommand=sx.set)
    selected={};out=tk.Text(f,height=8,wrap='word',bg='#20252d',fg='#e6e0d6');out.pack(fill='both',expand=True,pady=4)
    def check():
        if app.current!=profile:raise ValueError('Perfil mudou: feche e reabra o painel.')
    def report(text):out.delete('1.0','end');out.insert('1.0',text)
    def refresh():
        try:
            check();rows=db.latest(game,league,query.get(),cat.get(),only.get());selected.clear();tree.delete(*tree.get_children())
            for r in rows:
                selected[r['id']]=r;name=' / '.join(x for x in (r['name'],r['base'],r['variant'], 'Corrompido' if r['corrupted']=='True' else '') if x)
                state='recente' if r['stamp'] is not None and freshness(game,r['stamp']) else 'antigo/ausente'
                tree.insert('', 'end',iid=r['id'],values=(name,r['category'],f"{r['price']:.6g}" if r['price'] is not None else '—',r['unit'],stamp(r['stamp']),r['source'][:8]+' / '+state,alert(r)+(f" ({'≤' if r['direction']=='below' else '≥'} {r['threshold']:.5g})" if r['direction'] in ('below','above') else '')))
            msg.set(f'{len(rows)} resultados (máx. 300). Use filtros para buscar mais. Alertas avaliados ao atualizar o painel (abaixo/acima inclui igualdade).')
        except Exception as e:msg.set(str(e))
    def chosen(n=1):
        check();ids=tree.selection()
        if len(ids)!=n:raise ValueError(f'Selecione {n} linha(s).')
        return [selected[i] for i in ids]
    def details():
        try:
            r,=chosen();points=db.points(game,league,r['id']);lines=[f"{r['name']} | {r['base']} | {r['variant']} | corrupção={r['corrupted']} | {r['unit']}",f"Liga fonte: {r['ident']} | fonte ID: {r['source']}"]
            if len(points)>1 and points[-1]['price']>0:lines.append(f"Variação entre os extremos exibidos: {(points[0]['price']/points[-1]['price']-1)*100:+.2f}% (não é uma janela fixa)")
            lines.extend(f"{stamp(p['stamp'])} | {p['price']:.6g}" for p in points);report('\n'.join(lines))
        except Exception as e:msg.set(str(e))
    opts=ttk.Frame(f);opts.pack(fill='x');direction=tk.StringVar(value='Favorito');threshold=tk.StringVar(value='1');amount=tk.StringVar(value='1')
    ttk.Combobox(opts,textvariable=direction,values=['Favorito','Abaixo de','Acima de'],state='readonly',width=10).pack(side='left');ttk.Entry(opts,textvariable=threshold,width=9).pack(side='left')
    def save():
        try:r,=chosen();db.watch(game,league,r['id'],{'Favorito':'favorite','Abaixo de':'below','Acima de':'above'}[direction.get()],None if direction.get()=='Favorito' else number(threshold.get()));refresh()
        except Exception as e:msg.set(str(e))
    def remove():
        try:r,=chosen();db.unwatch(game,league,r['id']);refresh()
        except Exception as e:msg.set(str(e))
    def convert():
        try:
            a,b=chosen(2);v=convert_snapshot(a,b,number(amount.get()));rev=convert_snapshot(b,a,number(amount.get()));report(f"{amount.get()} {a['name']} ≈ {v:.6g} {b['name']}\n{amount.get()} {b['name']} ≈ {rev:.6g} {a['name']}\nEstimativa, mesmo snapshot; não inclui taxas/slippage.")
        except Exception as e:msg.set(str(e))
    for label,cb in [('Atualizar',refresh),('Histórico',details)]:ttk.Button(line,text=label,command=cb).pack(side='left')
    for label,cb in [('Salvar alerta/favorito',save),('Remover',remove)]:ttk.Button(opts,text=label,command=cb).pack(side='left')
    ttk.Entry(opts,textvariable=amount,width=7).pack(side='left');ttk.Button(opts,text='Converter 2 linhas',command=convert).pack(side='left');ttk.Label(f,textvariable=msg,wraplength=850).pack(anchor='w')
    tree.bind('<Double-1>',lambda e:details());refresh();return w
