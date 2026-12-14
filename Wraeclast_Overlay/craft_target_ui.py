"""Goal-first craft panel tied to active PoB. Never modifies the build or game."""
import queue, threading, time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import craft_goal_import as cgi
from craft_retry import evaluate as retry_evaluate
from craft_sequence import SearchLimit
import craft_target as ct
import craft_blueprints as cb
import craft_item_generation as cig
import build_variants as bv
import base_offers
import craft_candidate_import as cci
import craft_ready_offers as cro
import craft_inventory as cinv
import craft_stock_retry as csr
import craft_stock_optimizer as cso
import stash_review as sr
import craft_intelligence as ci
import market_quotes as mq
from market_history import freshness
from craft_recipe import ACTIONS
from craft_methods import OMENS, combined_costs
from offer_session import session,ready_price


def open_target(app,initial_goals=None,initial_slot=None):
    scope=app.current;raw=app.raw_pob;catalog_revision=getattr(app.hcache,'equipment_revision',0);game,league=app.qscope();slots=dict(app.build.get('slots',{}))
    w=tk.Toplevel(app.r);w.title('Craft por objetivo • Build ativa');w.geometry(f'900x{min(800,w.winfo_screenheight()-65)}')
    f=ttk.Frame(w,padding=9);f.pack(fill='both',expand=True)
    ttk.Label(f,text=f'{game} / {league} | Equipamento de referência do PoB (somente leitura)').pack(anchor='w')
    slot=tk.StringVar(value=app.slot.get() if app.slot.get() in slots else next(iter(slots),''))
    if initial_slot is not None:
        if initial_slot not in slots:raise ValueError('Slot de referência ausente')
        slot.set(initial_slot)
    ttk.Combobox(f,textvariable=slot,values=list(slots),state='readonly').pack(fill='x')
    ref=tk.Text(f,height=4,wrap='word');ref.pack(fill='x')
    def reference(*_):
        ref.configure(state='normal');ref.delete('1.0','end');ref.insert('1.0',slots.get(slot.get(),'Sem PoB/slot; objetivos manuais.'));ref.configure(state='disabled')
    slot.trace_add('write',reference);reference()
    row=ttk.Frame(f);row.pack(fill='x');term=tk.StringVar();ttk.Entry(row,textvariable=term).pack(side='left',fill='x',expand=True)
    ttk.Label(f,text='Objetivos: stat_id;mínimo inteiro (um por linha). Não são IDs de afixo. Confira o catálogo.').pack(anchor='w')
    goals=tk.Text(f,height=3);goals.pack(fill='x')
    if initial_goals is not None:goals.insert('1.0','\n'.join(f'{k};{v}' for k,v in ct.parse_goals(initial_goals)))
    basebar=ttk.Frame(f);basebar.pack(fill='x');baseclass=tk.StringVar(value='Bow');maxlevel=tk.StringVar(value='100')
    ttk.Label(basebar,text='Classe exata do catálogo').pack(side='left');ttk.Entry(basebar,textvariable=baseclass,width=16).pack(side='left');ttk.Label(basebar,text='Ilvl máximo').pack(side='left');ttk.Entry(basebar,textvariable=maxlevel,width=5).pack(side='left')
    ttk.Label(f,text='Rare comum inicial: base ID;ilvl;IDs dos afixos separados por vírgula;preço de aquisição (uma linha por candidato).').pack(anchor='w')
    candidates=tk.Text(f,height=3);candidates.pack(fill='x')
    fields=ttk.Frame(f);fields.pack(fill='x');vals={k:tk.StringVar(value=v) for k,v in [('add',''),('remove',''),('replace',''),('budget',''),('unit',''),('horizon','3'),('trade','')]}
    fieldspec=[('add','Exalted'),('remove','Annulment')]+([('replace','Chaos (PoE 2)')] if game=='PoE 2' else [])+[('budget','Orçamento total'),('unit','Moeda comum'),('horizon','Horizonte 1–4'),('trade','Compra pronta (opcional)')]
    for i,(k,label) in enumerate(fieldspec):
        ttk.Label(fields,text=label).grid(row=0,column=i,sticky='w');ttk.Entry(fields,textvariable=vals[k],width=12).grid(row=1,column=i,sticky='ew');fields.columnconfigure(i,weight=1)
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmo Rare 3P/3S (ou Magic para preparação confirmada), preços na mesma moeda e hipóteses de pesos/remoção.',variable=confirmed).pack(anchor='w')
    special=tk.BooleanVar();ov={k:tk.StringVar() for k in OMENS} if game=='PoE 2' else {}
    if ov:
        ttk.Checkbutton(f,text='PoE 2: confirmo métodos do patch, mapeamento da Essence e fratura natural se informados.',variable=special).pack(anchor='w')
        specialbar=ttk.Frame(f);specialbar.pack(fill='x')
        for i,(k,label) in enumerate(zip(OMENS,('Omen Exalt P','Omen Exalt S','Omen Annul P','Omen Annul S'))):
            ttk.Label(specialbar,text=label).grid(row=0,column=i,sticky='w');ttk.Entry(specialbar,textvariable=ov[k],width=12).grid(row=1,column=i,sticky='ew');specialbar.columnconfigure(i,weight=1)
        ttk.Label(f,text='Omens: preço só do Omen, somado ao orb base. Fratura: ;ID_fraturado. Magic: ;magic;nome Essence;ID garantido;preço Essence.',wraplength=850).pack(anchor='w')
    bench_confirmed=tk.BooleanVar()
    if game=='PoE 1':ttk.Checkbutton(f,text='Bancada terminal: receita desbloqueada e compatível confirmada; candidato ;bench;ID;preço. Rare sem craft anterior.',variable=bench_confirmed).pack(anchor='w')
    status=tk.StringVar();ttk.Label(f,textvariable=status,wraplength=850).pack(anchor='w')
    bar=ttk.Frame(f);bar.pack(fill='x');out=tk.Text(f,height=12,wrap='word');out.pack(fill='both',expand=True)
    q=queue.Queue();cancel=threading.Event();state={'busy':False,'quote':None,'sig':None,'proposal':None,'ready':None,'acquisition':None,'candidate_proposal':None,'candidate_context':None}
    def current():return scope==app.current and raw==app.raw_pob and catalog_revision==getattr(app.hcache,'equipment_revision',0)
    def text(t):return t.get('1.0','end').strip()
    def put(s):out.delete('1.0','end');out.insert('1.0',s)
    def sig():return (slot.get(),term.get(),baseclass.get(),maxlevel.get(),text(goals),text(candidates),tuple(v.get() for v in vals.values()),confirmed.get(),special.get(),bench_confirmed.get(),tuple(v.get() for v in ov.values()))
    def action_ids():return tuple(a for a in ACTIONS if (game=='PoE 2' or a!='replace') and vals[a].get().strip())
    def quotes(include_omens=False):
        try:
            if not current():raise ValueError('Perfil/build/catálogo mudou; reabra.')
            actions=tuple(a for a in ACTIONS if game=='PoE 2' or a!='replace')
            quantities={('Currency',ACTIONS[a]):1 for a in actions}
            if include_omens:
                if not special.get() or not ov:raise ValueError('Confirme os métodos PoE 2 primeiro.')
                quantities.update({('Ritual',OMENS[a][2]):1 for a in ov})
            b=mq.material_basket(app.market_history,game,league,quantities,mq.configured_source(app))
            lookup={name:price for _,name,_,price,_ in b['rows']}
            for a in actions:vals[a].set(str(lookup[ACTIONS[a]]))
            for a in ov:
                if include_omens:ov[a].set(str(lookup[OMENS[a][2]]))
            vals['unit'].set(b['unit'])
            rawcost={a:vals[a].get() for a in actions}
            full=combined_costs(rawcost,{a:ov[a].get() for a in ov} if include_omens else {})
            state['quote']=(b,tuple(full.items()),b['unit']);status.set('Preços de ações preenchidos; informe aquisição na MESMA moeda. '+b['source'])
        except Exception as e:status.set(str(e))
    def goal_key():return (slot.get(),baseclass.get(),maxlevel.get(),text(goals))
    def load_ready():
        try:
            if not current() or state['busy']:raise ValueError('Contexto mudou ou cálculo em andamento')
            if not text(goals):raise ValueError('Defina as metas primeiro')
            unit=vals['unit'].get().strip()
            target=w.clipboard_get();snap=session(app).get(scope,game,league,target)
            x=ready_price(snap,target,unit,True)
            key=goal_key()
            if not messagebox.askyesno('Compra pronta','Confirma que o item copiado atende TODAS as metas, incluindo base, rolls e estados? Mediana de '+str(x['count'])+' anúncios: '+str(x['median'])+' '+unit+'. Não é venda confirmada.',parent=w):return
            if not current() or key!=goal_key() or unit!=vals['unit'].get().strip():raise ValueError('Contexto alterado; repita')
            vals['trade'].set(str(x['median']));state['ready']=(key,target,snap,vals['trade'].get());status.set('Mediana de compra pronta preenchida; será revalidada no cálculo.')
        except Exception as e:status.set(str(e))
    def start(search=False, rule_path=None):
        if state['busy']:return
        try:
            if not current():raise ValueError('Perfil/build/catálogo mudou; reabra.')
            used_offers=[];material_stamp=None
            if search=='translate':
                if not rule_path:return
                query=(slots.get(slot.get(),''),int(maxlevel.get()),rule_path);params=None
            elif search in ('designs','synthesize'):
                if search=='synthesize' and not rule_path:return
                if not confirmed.get():raise ValueError('Confirme as hipóteses.')
                query=(term.get(),int(maxlevel.get()),[(a.strip(),int(b)) for a,b in (s.split(';') for s in text(goals).splitlines() if s.strip())]);params=None
                if search=='synthesize':chosen_slot=slot.get();translation_path=rule_path
            elif search is True:
                query=term.get();params=None
            elif search in ("bases","base_offers","candidate_offers","ready_offers"):
                query=(baseclass.get(),int(maxlevel.get()),[(a.strip(),int(b)) for a,b in (s.split(';') for s in text(goals).splitlines() if s.strip())]);params=None
                if search in ('base_offers','candidate_offers','ready_offers'):
                    if not confirmed.get():raise ValueError('Confirme hipóteses e catálogos para revisar as ofertas')
                    unit=vals['unit'].get().strip();snap=session(app).imported(scope,game,league)
                    if not unit or unit!=snap['unit']:raise ValueError('Moeda da coleta distinta; informe a mesma unidade')
                    acquisition=(snap,unit);used_offers.append(snap['observed_at'])
                    if search=='candidate_offers': acquisition_budget=vals['budget'].get()
            else:
                if not confirmed.get():raise ValueError('Confirme as hipóteses.')
                g=[(a.strip(),int(b)) for a,b in (s.split(';') for s in text(goals).splitlines() if s.strip())]
                c=[]
                for line in text(candidates).splitlines():
                    if not line.strip():continue
                    parts=line.split(';')
                    if len(parts) not in (4,5,7,8):raise ValueError('Candidato: base;ilvl;IDs;preço[;ID_fraturado OU ;magic;nome Essence;ID garantido;preço Essence OU ;bench;ID;preço]')
                    a,b,ids,p=parts[:4];candidate=dict(base=a.strip(),ilvl=int(b),existing=[x.strip() for x in ids.split(',') if x.strip()],price=p.strip())
                    if len(parts)==5:
                        if not special.get() or not parts[4].strip():raise ValueError('Confirme a fratura natural existente.')
                        candidate['fractured']=[parts[4].strip()]
                    if len(parts)==7:
                        if game!='PoE 1' or not bench_confirmed.get() or parts[4].strip()!='bench':raise ValueError('Confirme receita final de bancada PoE 1')
                        candidate['bench']=dict(mod=parts[5].strip(),price=parts[6].strip(),confirmed=True)
                    if len(parts)==8:
                        if not special.get() or parts[4].strip()!='magic':raise ValueError('Confirme Magic comum e o efeito da Essence no patch, sem craft anterior.')
                        candidate['preparation']=dict(essence=parts[5].strip(),mod=parts[6].strip(),price=parts[7].strip())
                    c.append(candidate)
                actions=action_ids();omenprices={a:v.get() for a,v in ov.items() if v.get().strip()};enabled=special.get()
                if omenprices and not enabled:raise ValueError('Confirme métodos especiais ou limpe preços de Omens.')
                costs=combined_costs({a:vals[a].get() for a in actions},omenprices);actions=tuple(costs);unit=vals['unit'].get().strip();budget=vals['budget'].get();depth=int(vals['horizon'].get())
                if not unit or len(unit)>40:raise ValueError('Informe moeda comum.')
                quote=state['quote'];note='Preços manuais; não são cotações verificadas.'
                accepted=state['acquisition'];accepted_current=accepted is not None and text(candidates)==accepted[0]
                if accepted_current:
                    if unit!=accepted[1]['unit'] or session(app).imported(scope,game,league)!=accepted[1]:raise ValueError('Coleta de aquisição alterada ou expirada; proponha candidatos novamente.')
                    if goal_key()!=accepted[2]:raise ValueError('Metas alteradas; proponha candidatos novamente ou revise os estados manualmente.')
                    used_offers.append(accepted[1]['observed_at'])
                if quote and unit==quote[2] and all((a,costs[a]) in quote[1] for a in actions):
                    if not freshness(game,quote[0]['oldest']):raise ValueError('Cotações expiradas; atualize.')
                    material_stamp=quote[0]['oldest']
                    note='Custos de ações do histórico '+quote[0]['source']+' | '+time.strftime('%d/%m %H:%M',time.localtime(quote[0]['oldest']))+'; aquisição/preparação manual.'
                if accepted_current:
                    stamp=accepted[1]['observed_at']
                    if material_stamp is not None and max(stamp,quote[0]['latest'])-min(stamp,material_stamp)>300:raise ValueError('Aquisição e materiais separados por mais de 5 minutos; atualize.')
                    note+=' Aquisição: anúncios da coleta '+accepted[1]['source']+' | '+time.strftime('%d/%m %H:%M:%S',time.localtime(stamp))+' | IDs confirmados pelo usuário, disponibilidade não garantida.'
                from craft_sequence import money
                trade=money(vals["trade"].get()) if vals["trade"].get().strip() else None
                selected=state.get('ready_selected')
                if selected is not None and vals['trade'].get()==selected[3]:
                    key,snap,row,_=selected
                    if key!=goal_key() or unit!=snap['unit'] or session(app).imported(scope,game,league)!=snap:raise ValueError('Compra pronta: metas, moeda ou coleta alteradas; busque novamente.')
                    stamp=snap['observed_at']
                    if material_stamp is not None and max(stamp,quote[0]['latest'])-min(stamp,material_stamp)>300:raise ValueError('Compra pronta e materiais separados por mais de 5 minutos; atualize.')
                    if accepted_current and abs(stamp-accepted[1]['observed_at'])>300:raise ValueError('Aquisição e compra pronta em coletas separadas por mais de 5 minutos.')
                    used_offers.append(stamp)
                    note+=f' Compra pronta: anúncio individual confirmado pelo usuário ({row.signature[:12]}) de {snap["source"]}; não é mediana nem venda confirmada.'
                ready=state['ready']
                if ready is not None and vals['trade'].get()==ready[3]:
                    if goal_key()!=ready[0]:raise ValueError('Metas alteradas; reconfirme a compra pronta ou limpe o preço.')
                    latest=session(app).get(scope,game,league,ready[1])
                    if latest!=ready[2]:raise ValueError('Coleta substituída; reconfirme a compra pronta.')
                    x=ready_price(latest,ready[1],unit,True,quote[0] if material_stamp is not None else None)
                    used_offers.append(x['observed_at'])
                    if accepted_current and abs(x['observed_at']-accepted[1]['observed_at'])>300:raise ValueError('Aquisição e compra pronta em coletas separadas por mais de 5 minutos.')
                    note+=f" Compra pronta: mediana de {x['count']} anúncios exatos; fonte {x['source']} | "+time.strftime('%d/%m %H:%M:%S',time.localtime(x['observed_at']))+". Não é venda confirmada; atendimento às metas confirmado pelo usuário."
                params=(g,c,costs,budget,unit,depth,note,trade,enabled)
            app.workers.require()
            state.update(busy=True,sig=sig(),generated_rows=None,inventory_rows=None,inventory_report=None,proposal=None,candidate_proposal=None,candidate_context=None,ready_proposal=None,ready_context=None,offer_revision=session(app).revision if used_offers else None,stamps=tuple(used_offers)+((material_stamp,) if material_stamp is not None else ())); cancel.clear();put('');status.set('Calculando sob demanda…')
            def worker():
                try:
                    patch=bv.inspect(raw)['patch'] if raw and getattr(app.hcache,'equipment_selection',{}).get(game) else None
                    data,meta=ci.catalogs(app.hcache,game,patch)
                    if search=='translate':
                        item,ilvl,path=query;rules,digest=cgi.read_rules(path)
                        proposal=cgi.propose(item,data['bases'],data['mods'],rules,digest,ilvl=ilvl,cancel=cancel)
                        q.put((True,'Catálogos: '+ ' | '.join(k+' '+v['sha256'][:12] for k,v in meta.items())+' | '+ci.catalog_label(meta)+'.\n\n'+cgi.report(proposal),proposal));return
                    elif search=='synthesize':
                        rules,digest=cgi.read_rules(translation_path)
                        result=cig.generate(raw,chosen_slot,data['bases'],data['mods'],*query,rules,digest,True,cancel=cancel)
                        q.put((True,'Catálogos: '+' | '.join(k+' '+v['sha256'][:12] for k,v in meta.items())+' | '+ci.catalog_label(meta)+'.\n\n'+cig.report(result),('generated',result['rows'])));return
                    elif search=='designs':
                        msg=cb.report(cb.design(data['bases'],data['mods'],*query,True,cancel=cancel))
                    elif search is True:
                        rows=ct.search_stats(data['mods'],query);msg='Busca textual global (não prova compatibilidade da base). Até 80 ocorrências.\n'+'\n'.join(f'{s} | {lo}–{hi} | {k} | {name} | {side} | essence_only={ess}' for s,lo,hi,k,name,side,ess in rows)
                    elif search in ("bases","base_offers","candidate_offers","ready_offers"):
                        if search=='ready_offers':
                            snap,unit=acquisition;proposal=cro.search(snap,data['bases'],data['mods'],*query,game,league,unit,True,cancel=cancel)
                            q.put((True,ci.catalog_label(meta)+'\n'+cro.report(proposal),('ready',proposal,snap)));return
                        rows,issues=ct.discover_bases(data["bases"],data["mods"],*query,cancel=cancel)
                        msg="Compatibilidade estática ordinária (não garante receita, DPS ou preço). Menor ilvl estrutural dos mods (não o nível de obtenção da base).\n"+"\n".join(f"{name} | ID {key} | ilvl >= {level} | exemplo de afixos: {', '.join(ids)}" for key,name,level,ids in rows)+"\nExclusões:\n"+"\n".join(f"{key}: {reason}" for key,reason in issues)
                        if search=='candidate_offers':
                            snap,unit=acquisition;proposal=cci.propose(snap,data['bases'],data['mods'],rows,game,league,unit,acquisition_budget,query[1],True,cancel=cancel)
                            q.put((True,ci.catalog_label(meta)+'\n'+cci.report(proposal),('candidates',proposal,snap)));return
                        if search=='base_offers':
                            snap,unit=acquisition;x=base_offers.search(snap,game,league,rows,query[1],unit,True)
                            msg+='\n\nAnúncios de Rare comum filtrados por base/ilvl, NÃO por afixos já existentes. Confirme estado, IDs, disponibilidade e preço antes de preencher candidatos. Não são medianas nem garantia de venda.\n'+f"Fonte declarada {x['source']} | {time.strftime('%d/%m %H:%M:%S',time.localtime(x['observed_at']))} | {x['count']} textos distintos elegíveis\n"+'\n'.join(f"{r['name']} | {r['base']} | ilvl {r['ilvl']} | {r['price']:g} {unit} | texto {r['signature'][:12]}" for r in x['rows'])
                    else:
                        g,c,costs,budget,unit,depth,note,trade,enabled=params
                        if search=='caps':
                            rows,front,issues=ct.compare_caps(data['bases'],data['mods'],c,g,costs,budget,game=game,confirmed=True,horizon=depth,cancel=cancel,special=enabled)
                            msg=note+'\n'+ct.cap_report(rows,front,issues,unit)
                            if trade is not None:msg+='\nCompra pronta: '+str(float(trade))+' '+unit+' (referência; o ranking de tetos não usa este preço).' 
                            q.put((True,'Catálogos: '+' | '.join(k+' '+v['sha256'][:12] for k,v in meta.items())+' | '+ci.catalog_label(meta)+'.\n\n'+msg,None));return
                        rows,front,issues=ct.compare(data['bases'],data['mods'],c,g,costs,budget,game=game,confirmed=True,horizon=depth,cancel=cancel,special=enabled)
                        msg=note+'\n'+ct.report(rows,front,issues,unit)
                        msg+='\n\nReinícios com o MESMO orçamento total (até 10 tentativas; reserva do gasto máximo antes de cada tentativa, sem revenda; política fixa):'
                        for r in rows:
                            if not r.chance:continue
                            try:
                                ev=retry_evaluate(r.policy.recipe,r.price,budget,cancel=cancel)
                                msg+=f'\n{r.base} ilvl {r.ilvl}: chance acumulada {float(ev["chance"]):.3%} | gasto médio total {float(ev["expected_spend"]):.4g} {unit} | tentativas médias {float(ev["expected_attempts"]):.3g}'
                            except SearchLimit as exc:msg+=f'\n{r.base}: {exc}'
                        if trade is not None:
                            msg+=f'\n\nCompra pronta informada: {float(trade):.4g} {unit}. Compare com custo esperado de reinícios (não garantia); confirme que a oferta atende TODAS as metas.\n'
                            msg+='\n'.join(f'{r.base} ilvl {r.ilvl}: '+('custo esperado de reinício menor que compra' if r.restart<trade else 'custos iguais na média do modelo' if r.restart==trade else 'compra mais barata na média do modelo') for r in rows if r.restart is not None)
                    q.put((True,'Catálogos: '+ ' | '.join(k+' '+v['sha256'][:12] for k,v in meta.items())+' | '+ci.catalog_label(meta)+'.\n\n'+msg,('inventory',rows) if search is False else None))
                except Exception as e:q.put((False,str(e),None))
            try:app.workers.start('Craft: metas/estoque',worker)
            except Exception:state['busy']=False;raise
        except Exception as e:status.set(str(e))
    def poll():
        try:
            ok,msg,proposal=q.get_nowait();state['busy']=False
            if current() and not cancel.is_set() and sig()==state['sig'] and (state['offer_revision'] is None or session(app).revision==state['offer_revision']) and all(freshness(game,stamp) for stamp in state['stamps']):
                if isinstance(proposal,tuple) and proposal[0]=='candidates':state['candidate_proposal']=proposal[1];state['candidate_context']=proposal[2]
                elif isinstance(proposal,tuple) and proposal[0]=='ready':state['ready_proposal']=proposal[1];state['ready_context']=proposal[2]
                elif isinstance(proposal,tuple) and proposal[0]=='inventory':state['inventory_rows']=proposal[1];state['inventory_report']=msg
                elif isinstance(proposal,tuple) and proposal[0]=='generated':state['generated_rows']=proposal[1]
                else:state['proposal']=proposal
                put(msg);status.set('Concluído; revise as hipóteses.' if ok else 'Falha de cálculo.')
            else:status.set('Resultado descartado: contexto alterado ou cancelado.');put('')
        except queue.Empty:pass
        if not current() and not state['busy'] and not state.get('stale_notice'):
            put('');status.set('Perfil/build/catálogo mudou; reabra.');state['stale_notice']=True
        elif current():state['stale_notice']=False
        if w.winfo_exists():w.after(100 if state['busy'] else 1000,poll)
    def choose_translation():
        if state['busy']:return
        path=filedialog.askopenfilename(parent=w,title='RePoE stat_translations.json do jogo/patch correto',filetypes=[('JSON','*.json')])
        if path:start('translate',path)
    def apply_proposal():
        p=state['proposal']
        if not p or not p.goals or not current() or sig()!=state['sig']:
            status.set('Nenhuma proposta válida; traduza novamente.');return
        if not messagebox.askyesno('Confirmar metas parciais','Conferiu jogo, patch, traduções e linhas pendentes? Substituir metas atuais apenas pelas propostas exibidas?',parent=w):return
        if not current() or sig()!=state['sig'] or state['proposal'] is not p:
            status.set('Contexto alterado; traduza novamente.');return
        baseclass.set(p.item_class);goals.delete('1.0','end');goals.insert('1.0','\n'.join(f'{k};{v}' for k,v in p.goals));put(cgi.report(p));status.set('Metas propostas aplicadas; ajuste valores e complete as pendências antes de planejar.')
    def apply_candidates():
        try:
            p=state['candidate_proposal'];snap=state['candidate_context']
            if not p or not p.rows or not current() or sig()!=state['sig']:raise ValueError('Nenhuma proposta atual; gere novamente.')
            if session(app).imported(scope,game,league)!=snap:raise ValueError('Coleta alterada; gere novamente.')
            if not messagebox.askyesno('Confirmar candidatos','Conferiu os IDs, estado Rare comum, patch e preços anunciados de TODOS os candidatos? Substituir a lista atual?',parent=w):return
            if not current() or sig()!=state['sig'] or session(app).imported(scope,game,league)!=snap:raise ValueError('Contexto alterado; gere novamente.')
            candidates.delete('1.0','end');candidates.insert('1.0',p.lines());state['acquisition']=(p.lines(),snap,goal_key());put(cci.report(p));status.set('Estados propostos aplicados. Revise antes de planejar; coleta revalidada no cálculo.')
        except Exception as e:status.set(str(e))
    def apply_ready():
        try:
            p=state.get('ready_proposal');snap=state.get('ready_context')
            if not p or not p.rows or state['busy'] or not current() or sig()!=state['sig']:raise ValueError('Nenhuma proposta atual; busque novamente.')
            if session(app).imported(scope,game,league)!=snap:raise ValueError('Coleta alterada; busque novamente.')
            row=p.rows[0];key=goal_key()
            if not messagebox.askyesno('Compra pronta',f'Usar menor anúncio da busca limitada: {row.price:g} {p.unit}?\nConfirme o texto, TODOS os rolls/metas, base e patch. Não é mediana nem compra garantida.\n\n{row.raw}',parent=w):return
            if not current() or sig()!=state['sig'] or session(app).imported(scope,game,league)!=snap:raise ValueError('Contexto alterado; busque novamente.')
            vals['trade'].set(str(row.price));state['ready_selected']=(key,snap,row,vals['trade'].get());put(cro.report(p));status.set('Anúncio de compra pronta aplicado; será revalidado no cálculo.')
        except Exception as e:status.set(str(e))
    def inventory():
        try:
            def guard():
                if not current() or state['busy'] or cancel.is_set() or not state.get('inventory_rows') or sig()!=state['sig']:
                    raise ValueError('Calcule Planejar craft com o contexto atual primeiro.')
                if (state['offer_revision'] is not None and session(app).revision!=state['offer_revision']) or not all(freshness(game,stamp) for stamp in state['stamps']):
                    raise ValueError('Coleta alterada ou expirada; recalcule.')
            guard()
            path=filedialog.askopenfilename(parent=w,filetypes=[('Inventário JSON','*.json')])
            if not path:return
            doc=sr.read(path)
            if not messagebox.askyesno('Inventário','Confirme origem autorizada, quantidades atuais, categorias, nomes e disponibilidade dos materiais. Não modifica o stash.',parent=w):return
            guard()
            rows=state['inventory_rows'];previous=state['inventory_report']
            ordinary={a:vals[a].get() for a in action_ids()};omens={a:v.get() for a,v in ov.items() if v.get().strip()}
            unit=vals['unit'].get().strip();budget=vals['budget'].get();trade=vals['trade'].get().strip() or None
            app.workers.require()
            state['busy']=True;status.set('Calculando cobertura, desembolso e reinícios com estoque…')
            def worker():
                try:
                    result=cinv.coverage(rows,doc,game,league,True)
                    cash=cinv.cash_plan(rows,result,ordinary,omens,unit)
                    retry=csr.plan(rows,result,ordinary,omens,unit,budget,cancel=cancel)
                    try:strategy=cso.report(cso.optimize(rows,result,ordinary,omens,unit,budget,cancel=cancel))
                    except (ValueError,ArithmeticError) as e:strategy='SELEÇÃO DE ESTRATÉGIAS COM ESTOQUE — indisponível: '+str(e)
                    if trade is not None and not cancel.is_set():
                        try:strategy+='\n\n'+cso.report(cso.optimize(rows,result,ordinary,omens,unit,budget,cancel=cancel,trade=trade))
                        except (ValueError,ArithmeticError) as e:strategy+='\n\nCenário com compra pronta indisponível: '+str(e)
                    q.put((True,previous+'\n\n'+cinv.report(result)+'\n\n'+cinv.cash_report(cash)+'\n\n'+csr.report(retry)+'\n\n'+strategy,None))
                except Exception as e:q.put((False,str(e),None))
            try:app.workers.start('Craft: metas/estoque',worker)
            except Exception:state['busy']=False;raise
        except Exception as e:status.set(str(e))
    def synthesize():
        if state['busy']:return
        path=filedialog.askopenfilename(parent=w,title='RePoE stat_translations.json do mesmo jogo/patch',filetypes=[('JSON','*.json')])
        if path and messagebox.askyesno('Itens experimentais','Confirme origem autorizada, jogo, patch e revisão do texto no PoB. A base deve ser igual à do slot e sem implícitos. Qualidade, sockets e estados especiais não são preservados.',parent=w):start('synthesize',path)
    def generated():
        if not current() or state['busy'] or cancel.is_set() or sig()!=state['sig'] or not state.get('generated_rows'):raise ValueError('Gere itens novamente no contexto atual.')
        return state['generated_rows']
    def export_generated():
        try:
            generated();path=filedialog.asksaveasfilename(parent=w,defaultextension='.zip',filetypes=[('ZIP','*.zip')])
            if path:bv.export_batch(path,game,league,generated());status.set('Lote XML experimental exportado. Revise no PoB antes de avaliar.')
        except Exception as e:status.set(str(e))
    def save_generated():
        try:
            generated()
            if not messagebox.askyesno('Roleta experimental','Salvar variantes sem métricas ou compatibilidade certificada?',parent=w):return
            profiles=app.db['profiles'];new=bv.library(profiles,game,league,generated());profiles.update(new)
            if not app.save():
                for k in new:profiles.pop(k,None)
                raise ValueError('Falha ao salvar; alterações revertidas')
            status.set(f'{len(new)} variantes adicionadas à roleta; build ativa intacta.')
        except Exception as e:status.set(str(e))
    def evaluate_generated():
        try:
            from build_variants_ui import open_variants
            open_variants(app,initial_rows=generated())
        except Exception as e:status.set(str(e))
    genbar=ttk.Frame(f);genbar.pack(fill='x',before=fields)
    ttk.Button(genbar,text='Gerar itens PoB…',command=synthesize).pack(side='left')
    ttk.Button(genbar,text='Exportar itens em lote XML',command=export_generated).pack(side='left')
    ttk.Button(genbar,text='Salvar itens na roleta',command=save_generated).pack(side='left')
    ttk.Button(genbar,text='Avaliar lote de itens',command=evaluate_generated).pack(side='left')
    ttk.Button(row,text='Traduzir item PoB…',command=choose_translation).pack(side='left')
    ttk.Button(row,text='Aplicar metas propostas',command=apply_proposal).pack(side='left')
    ttk.Button(basebar,text='Buscar bases compatíveis',command=lambda:start('bases')).pack(side='left')
    ttk.Button(basebar,text='Bases em ofertas',command=lambda:start('base_offers')).pack(side='left')
    candidatebar=ttk.Frame(f);candidatebar.pack(fill='x',before=fields)
    ttk.Button(candidatebar,text='Propor candidatos',command=lambda:start('candidate_offers')).pack(side='left')
    ttk.Button(candidatebar,text='Aplicar candidatos',command=apply_candidates).pack(side='left')
    ttk.Button(basebar,text='Projetar afixos (ID na busca)',command=lambda:start('designs')).pack(side='left')
    ttk.Button(row,text='Pesquisar stats',command=lambda:start(True)).pack(side='left')
    ttk.Button(candidatebar,text='Buscar compra pronta',command=lambda:start('ready_offers')).pack(side='left')
    ttk.Button(candidatebar,text='Aplicar menor anúncio',command=apply_ready).pack(side='left')
    ttk.Button(fields,text='Preço pronto do item copiado',command=load_ready).grid(row=2,column=0,columnspan=len(fieldspec),sticky='w')
    ttk.Button(fields,text='Conferir materiais no stash…',command=inventory).grid(row=3,column=0,columnspan=len(fieldspec),sticky='w')
    if ov:ttk.Button(bar,text='Preencher orb + Omens',command=lambda:quotes(True)).pack(side='left',padx=3)
    for name,fn in [('Preencher preços recentes',quotes),('Planejar craft',start),('Comparar tetos',lambda:start('caps')),('Cancelar',cancel.set)]:ttk.Button(bar,text=name,command=fn).pack(side='left',padx=3)
    def invalidate(*_):state['generated_rows']=None;state['inventory_rows']=None;state['inventory_report']=None;state['proposal']=None;state['candidate_proposal']=None;state['candidate_context']=None;state['ready_proposal']=None;state['ready_context']=None;put('')
    for v in (slot,term,baseclass,maxlevel,confirmed,special,bench_confirmed,*vals.values(),*ov.values()):v.trace_add('write',invalidate)
    vals['trade'].trace_add('write',lambda *_:state.update(ready=None,ready_selected=None))
    for t in (goals,candidates):t.bind('<KeyRelease>',invalidate)
    w.bind('<Destroy>',lambda e:cancel.set() if e.widget==w else None,add='+');w.after(100,poll)
    return w
