"""On-demand Tk companion. Reads existing Data Hub cache; no writes or HTTP."""
from demand_poll import DemandPoll
import time, threading, queue, json, os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from craft_pool import odds, resolve_base
import craft_intelligence as ci
import brain_bridge as bb
import datahub as dh
import lootcraft as lc
import market_quotes as mq
from market_history import freshness, convert_snapshot


def open_pool(app):
    game,league=app.qscope(); profile=app.current; revision=getattr(app.hcache,'equipment_revision',0)
    def current():return app.current==profile and revision==getattr(app.hcache,'equipment_revision',0)
    win=tk.Toplevel(app.r);win.title(f'Craft Pool • {game} / {league}');win.geometry(f'{min(1100,win.winfo_screenwidth()-60)}x{min(740,win.winfo_screenheight()-100)}')
    frame=ttk.Frame(win,padding=8);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Pool ordinário de um afixo • Rare comum 3P/3S • sem ações no jogo').pack(anchor='w')
    ttk.Label(frame,text='Cache Data Hub • Ctrl+C avançado • confira candidatos e IDs explícitos.').pack(anchor='w')
    raw=tk.Text(frame,height=5);raw.pack(fill='x')
    try:raw.insert('1.0',app.get(app.lootraw))
    except Exception:pass
    fields=ttk.Frame(frame);fields.pack(fill='x')
    vals={k:tk.StringVar(value=v) for k,v in [('base',''),('level',''),('existing',''),('side','both'),('floor','0'),('cost','')]}
    for col,(k,label,w) in enumerate([('base','Base / ID',24),('level','ilvl',5),('existing','IDs atuais (;)',33),('side','Lado',9),('floor','Filtro nível',6),('cost','Preço de 1 ação',10)]):
        ttk.Label(fields,text=label).grid(row=0,column=col,sticky='w')
        widget=ttk.Combobox(fields,textvariable=vals[k],values=('both','prefix','suffix'),state='readonly',width=w) if k=='side' else ttk.Entry(fields,textvariable=vals[k],width=w)
        widget.grid(row=1,column=col,sticky='w')
    confirm=tk.BooleanVar();ttk.Checkbutton(frame,text='Confirmei item comum não corrompido, todos os afixos explícitos, tags e regra de uma adição ponderada; sem influência/omen especial.',variable=confirm).pack(anchor='w')
    translated=tk.BooleanVar();ttk.Checkbutton(frame,text='Base traduzida: confirmei manualmente que o ID informado corresponde ao item copiado.',variable=translated).pack(anchor='w')
    status=tk.StringVar(value='Sincronize bases/mods no Data Hub se não houver cache.');ttk.Label(frame,textvariable=status,wraplength=880).pack(anchor='w')
    result=tk.StringVar();ttk.Label(frame,textvariable=result,wraplength=880).pack(anchor='w')
    box=ttk.Frame(frame);box.pack(fill='both',expand=True)
    cols=('side','name','level','weight','stats');tree=ttk.Treeview(box,columns=cols,show='tree headings',selectmode='extended')
    for k,title,width in [('#0','ID do afixo',235),('side','Lado',65),('name','Nome',100),('level','Nível',45),('weight','Peso',65),('stats','Stats / min–max',360)]:
        tree.heading(k,text=title);tree.column(k,width=width,minwidth=35,stretch=k in ('#0','stats'))
    sy=ttk.Scrollbar(box,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=sy.set);sy.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
    state={'rows':[], 'fingerprint':None, 'quote':None, 'meta':None}
    def signature():return (raw.get('1.0','end'),tuple(vals[k].get() for k in ('base','level','existing','side','floor')),confirm.get(),translated.get())
    def clear():
        tree.delete(*tree.get_children());state.update(rows=[],fingerprint=None,meta=None);result.set('')
    def read_item():
        clear();confirm.set(False);translated.set(False)
        try:
            item=lc.item(raw.get('1.0','end'));vals['base'].set(item['base']);vals['level'].set(str(item['ilvl'] or ''));vals['existing'].set('')
            status.set('Base e nível extraídos. Informe IDs atuais de prefixos/sufixos; texto literal não identifica grupos com segurança.')
        except Exception as e:status.set(str(e))
    def clipboard():
        try: text=win.clipboard_get();raw.delete('1.0','end');raw.insert('1.0',text);read_item()
        except Exception as e:status.set(str(e))
    def calculate():
        clear()
        try:
            if not current():raise ValueError('Perfil/catálogo mudou; feche e reabra este painel.')
            it=lc.item(raw.get('1.0','end'))
            if it['rarity']!='Rare' or it['flags'] or ci.SPECIAL.search(ci.norm(raw.get('1.0','end'))):raise ValueError('Item fora do escopo: apenas Rare comum sem estado especial reconhecido.')
            if not confirm.get():raise ValueError('Confirme o estado completo e as regras antes de calcular.')
            if int(vals['level'].get())!=it['ilvl']:raise ValueError('ilvl deve corresponder ao item copiado.')
            ids=[x.strip() for x in vals['existing'].get().split(';') if x.strip()]
            if not ids:raise ValueError('Informe os IDs explícitos atuais do Rare.')
            data,meta=ci.catalogs(app.hcache,game)
            try:original,_=resolve_base(data['bases'],it['base'])
            except ValueError:
                if not translated.get():raise ValueError('Base traduzida/ambígua: informe o ID e confirme a equivalência manualmente.')
                original=None
            selected,_=resolve_base(data['bases'],vals['base'].get())
            if original is not None and original!=selected:raise ValueError('Base informada não corresponde ao item copiado.')
            full,rows=ci.weighted_selection(data['bases'],data['mods'],selected,it['ilvl'],ids,vals['side'].get(),int(vals['floor'].get()))
            for a in rows:tree.insert('','end',iid=a.id,text=a.id,values=(a.side,a.name,a.level,str(a.weight),'; '.join(f'{s} [{lo}–{hi}]' for s,lo,hi in a.stats)))
            stamps=[k+' '+time.strftime('%d/%m/%Y %H:%M',time.localtime(v['fetched']))+(' (antigo)' if v['stale'] else '') for k,v in meta.items()]
            state.update(rows=full,fingerprint=signature(),meta=meta);status.set(f'{len(rows)} visíveis / {len(full)} elegíveis. Filtro não altera o denominador. '+ ' | '.join(stamps)+' | '+ci.catalog_label(meta)+'; selecione alvos.')
        except Exception as e:status.set(str(e))
    def selected():
        try:
            if state['fingerprint']!=signature() or not current():raise ValueError('Entrada/perfil alterado; recalcule o pool.')
            p=odds(state['rows'],tree.selection());text=f'Chance condicional de 1 adição atingir qualquer ID selecionado: {float(p):.4%}. Não é chance da receita completa.'
            if vals['cost'].get().strip():
                cost=lc.number(vals['cost'].get());q=state['quote'];unit=q['unit'] if q and q['price']==cost else 'unidade informada'
                text+=f' | Próxima ação: {cost:g} {unit}'+(f' ({q.get("received","?")}; {q.get("state","?")})' if q and q['price']==cost else '')
            result.set(text)
        except Exception as e:result.set(str(e))
    def identify():
        clear();confirm.set(False)
        try:
            data,_=ci.catalogs(app.hcache,game)
            base,it,rows,issues=ci.identify(raw.get('1.0','end'),data['bases'],data['mods'],vals['base'].get() if translated.get() else None)
            report=[];ids=[]
            for h,choices in rows:
                report.append(f'{h.side} | {h.name} | tier exibido: {h.tier or "?"}')
                report.extend(f'  {a.id} | nível {a.level} | {a.stats}' for a in choices[:20])
                if len(choices)==1:ids.append(choices[0].id)
                else:report.append(f'  {len(choices)} candidatos; confirme manualmente.')
            report.extend(issues)
            if rows and len(ids)==len(rows) and len(ids)==len(set(ids)) and not issues:
                vals['existing'].set(';'.join(ids));status.set('IDs sugeridos por nome/lado. Compare valores, tiers e grupos antes de confirmar.')
            else:status.set('Reconhecimento parcial; nenhum ID ambíguo foi selecionado.')
            popup=tk.Toplevel(win);popup.title('Candidatos de afixos — revisar');t=tk.Text(popup,width=100,height=25,wrap='word');t.pack(fill='both',expand=True);t.insert('1.0','\n'.join(report));t.configure(state='disabled')
        except Exception as e:status.set(str(e))
    def sync():
        if not current():status.set('Perfil/catálogo mudou; reabra.');return
        app.hstart();status.set('Sincronização solicitada no Data Hub (respeita modo offline, TTL e pausas). Confira a aba Data Hub e tente novamente.')
    def price():
        try:
            if not current():raise ValueError('Perfil/catálogo mudou; reabra.')
            name=simpledialog.askstring('Currency','Nome exato da currency (como no catálogo):',parent=win,initialvalue='Exalted Orb')
            if not name:return
            q=mq.from_history(app.market_history,game,league,name,mq.configured_source(app));state['quote']=q;vals['cost'].set(str(q['price']));status.set(f"{q['name']}: {q['price']:g} {q['unit']} | {q.get('received','?')} | {q.get('state','?')}. Confirme a atualidade.")
        except Exception as e:status.set(str(e))
    def conversion():
        try:
            if not current():raise ValueError('Perfil/catálogo mudou; reabra.')
            a=simpledialog.askstring('Conversão','Nome exato da moeda de origem:',parent=win)
            if not a:return
            b=simpledialog.askstring('Conversão','Nome exato da moeda de destino:',parent=win)
            if not b:return
            n=simpledialog.askstring('Conversão','Quantidade:',parent=win,initialvalue='1')
            if n is None:return
            qa=mq.from_history(app.market_history,game,league,a,mq.configured_source(app));qb=mq.from_history(app.market_history,game,league,b,mq.configured_source(app));x=convert_snapshot(qa,qb,lc.number(n))
            result.set(f'{n} {a} ≈ {x:.5g} {b} | {qa.get("received","?")} / {qb.get("received","?")} | {qa.get("state","?")} / {qb.get("state","?")} | estimativa, não oferta.')
        except Exception as e:result.set(str(e))
    def compare():
        try:
            if state['fingerprint']!=signature() or not current():raise ValueError('Recalcule o pool.')
            p=float(odds(state['rows'],tree.selection()))
            cost=lc.number(vals['cost'].get())
            q=state['quote'];
            if q and q['price']==cost and 'stamp' in q and not freshness(game,q['stamp']):raise ValueError('Cotação automática expirou; atualize ou informe outro valor manual.')
            unit=q['unit'] if q and q['price']==cost else 'a mesma unidade informada no custo'
            budget=simpledialog.askstring('Stop Loss',f'Orçamento restante em {unit}:',parent=win)
            if budget is None:return
            trade=simpledialog.askstring('Craft vs. Trade',f'Preço observado do item equivalente em {unit} (opcional):',parent=win)
            if trade is None:return
            d=ci.one_step_decision(p,cost,budget,trade)
            msg=f'Chance da próxima ação: {p:.3%} | custo: {cost:g} {unit} | orçamento: {d["budget"]:g}. '
            msg+=f'Restante após ação: {d["remaining"]:g}. ' if d['can_attempt'] else 'STOP: ação excede orçamento. '
            if d['trade'] is not None:msg+=f'Compra informada: {d["trade"]:g}; '+('cabe no orçamento. ' if d['buy_within_budget'] else 'fora do orçamento. ')
            result.set(msg+d['note'])
        except Exception as e:result.set(str(e))
    def sequence():
        try:
            if state['fingerprint']!=signature() or not current() or not state['meta']:raise ValueError('Recalcule o pool.')
            if vals['side'].get()!='both':raise ValueError('Para Exalted comum, use lado both e recalcule.')
            targets=tuple(tree.selection());odds(state['rows'],targets)
            from craft_sequence_ui import open_sequence
            snap=signature();meta=state['meta'];q=None
            try:q=mq.from_history(app.market_history,game,league,'Exalted Orb',mq.configured_source(app))
            except ValueError:pass
            def valid():
                try:return current() and signature()==snap and tuple(tree.selection())==targets and state['meta']==meta
                except tk.TclError:return False
            open_sequence(win,app.hcache,game,vals['base'].get(),int(vals['level'].get()),tuple(x.strip() for x in vals['existing'].get().split(';') if x.strip()),targets,meta,valid,q)
        except Exception as e:status.set(str(e))
    def recipes():
        try:
            if not current() or not confirm.get():raise ValueError('Confirme o item e perfil.')
            it=lc.item(raw.get('1.0','end'))
            if it['rarity']!='Rare' or it['flags'] or it['special'] or ci.SPECIAL.search(ci.norm(raw.get('1.0','end'))):raise ValueError('Somente Rare comum.')
            if int(vals['level'].get())!=it['ilvl']:raise ValueError('ilvl deve corresponder ao item.')
            data,_=ci.catalogs(app.hcache,game)
            base,_=resolve_base(data['bases'],vals['base'].get())
            try:original,_=resolve_base(data['bases'],it['base'])
            except ValueError:
                if not translated.get():raise ValueError('Confirme equivalência da base traduzida.')
                original=None
            if original is not None and original!=base:raise ValueError('Base não corresponde ao item.')
            ids=tuple(x.strip() for x in vals['existing'].get().split(';') if x.strip())
            from craft_pool import validate_state
            validate_state(data['bases'],data['mods'],base,it['ilvl'],ids)
            if not ids:raise ValueError('Informe os IDs atuais.')
            targets=tuple(tree.selection()) if state['fingerprint']==signature() else ()
            snap=signature()
            def valid():
                try:return current() and signature()==snap
                except tk.TclError:return False
            from craft_recipe_ui import open_recipes
            open_recipes(win,app,game,league,profile,base,it['ilvl'],ids,targets,valid)
        except Exception as e:status.set(str(e))
    pending=queue.Queue();cancel=threading.Event();working=[False];job_signature=[None];job_kind=[None]
    def brain():
        if working[0]:status.set('Já existe uma tarefa em execução.');return
        if os.getenv('WRAECLAST_OFFLINE')=='1':status.set('Modo offline: CLI externa não será iniciada.');return
        if game!='PoE 2' or not current():status.set('PoE2Brain somente no perfil PoE 2 atual.');return
        try:exe=bb.discover()
        except Exception as e:status.set(str(e));return
        targets=simpledialog.askstring('PoE2Brain','Alvos conforme a CLI, separados por ponto e vírgula:',parent=win)
        if not targets:return
        budget=simpledialog.askstring('PoE2Brain','Orçamento em Exalted (opcional; confira contrato da versão):',parent=win)
        if budget is None:return
        try:app.workers.require()
        except ValueError as e:status.set(str(e));return
        text=raw.get('1.0','end');job_signature[0]=signature();job_kind[0]='brain';cancel.clear();working[0]=True;status.set('Consultando CLI externa; pode usar rede conforme a configuração do PoE2Brain.')
        def worker():
            try:pending.put((True,bb.next_action(exe,text,[t.strip() for t in targets.split(';') if t.strip()],budget,cancel)))
            except Exception as e:pending.put((False,str(e)))
        try:app.workers.start('Craft: CLI',worker);polling.start()
        except Exception as e:working[0]=False;status.set(str(e))
    def audit():
        if working[0]:status.set('Já existe uma tarefa em execução.');return
        try:
            if not current():raise ValueError('Perfil/catálogo mudou; feche e reabra este painel.')
            base=vals['base'].get().strip();ilvl=int(vals['level'].get())
            if not base or not 1<=ilvl<=100:raise ValueError('Informe base/ID e ilvl de 1 a 100.')
            ids=tuple(x.strip() for x in vals['existing'].get().split(';') if x.strip())
            side=vals['side'].get();app.workers.require()
        except ValueError as e:status.set(str(e));return
        clear();job_signature[0]=signature();job_kind[0]='audit';cancel.clear();working[0]=True
        status.set('Auditando cache local para o estado informado; nenhum cálculo de chance.')
        cache=app.hcache
        def worker():
            try:
                from craft_pool import audit_pool
                data,meta=ci.catalogs(cache,game)
                key,_=resolve_base(data['bases'],base)
                report={'base':key,'ilvl':ilvl,'side':side,'existing':ids,'catalogs':meta,
                        **audit_pool(data['bases'],data['mods'],key,ilvl,ids,side,cancel=cancel)}
                pending.put((True,report))
            except Exception as e:pending.put((False,str(e)))
        try:app.workers.start('Craft: auditoria local',worker);polling.start()
        except Exception as e:working[0]=False;status.set(str(e))
    def poll():
        try:
            ok,value=pending.get_nowait();working[0]=False
            if current() and not cancel.is_set() and signature()==job_signature[0]:
                if not ok:status.set(value)
                else:
                    is_audit=job_kind[0]=='audit'
                    popup=tk.Toplevel(win);popup.title('Auditoria do pool — sem probabilidades' if is_audit else 'PoE2Brain — resposta externa (não validada pelo motor local)')
                    t=tk.Text(popup,width=95,height=25,wrap='word');t.pack(fill='both',expand=True);t.insert('1.0',json.dumps(value,ensure_ascii=False,indent=2));t.configure(state='disabled')
                    if is_audit:
                        status.set(f"Auditoria: {value['known_eligible']} elegíveis conhecidos, {value['unknown_essence']} flags desconhecidas, {value['invalid_rows']} entradas inválidas. {value['status']}. Sem chance.")
                    else:status.set('Resposta JSON recebida; confira patch, orçamento e riscos antes de aplicar manualmente.')
            else:status.set('Tarefa cancelada ou contexto alterado; resultado descartado.')
        except queue.Empty:pass
    def close():cancel.set();win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);win.bind('<Destroy>',lambda e:cancel.set() if e.widget==win else None,add='+');polling=DemandPoll(win,poll,lambda:working[0],150)
    bar=ttk.Frame(frame);bar.pack(fill='x')
    for label,fn in [('Ler clipboard',clipboard),('Extrair base/ilvl',read_item),('Reconhecer afixos',identify),('Calcular pool',calculate),('Chance dos selecionados',selected)]:ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
    bar2=ttk.Frame(frame);bar2.pack(fill='x')
    for label,fn in [('Sincronizar Data Hub',sync),('Preço de currency',price),('Converter moedas',conversion),('Orçamento / Trade',compare)]:ttk.Button(bar2,text=label,command=fn).pack(side='left',padx=3)
    bar3=ttk.Frame(frame);bar3.pack(fill='x')
    for label,fn in [('PoE2Brain: próxima ação',brain),('Cancelar tarefa',cancel.set),('Auditar catálogo',audit),('Solver de sequência',sequence),('Receitas mistas',recipes)]:ttk.Button(bar3,text=label,command=fn).pack(side='left',padx=3)
    ttk.Label(frame,text='Passos: confira os mods e slots → calcule → selecione IDs desejados → confira a currency no patch → aplique manualmente uma vez → reavalie.').pack(anchor='w')
    read_item()
