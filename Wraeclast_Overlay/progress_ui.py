import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json, time, threading, os
from pathlib import Path
import progress as pg, datahub as dh, economy, market_sync
import equipment_source as es
import craft_intelligence as ci
from market_history import History, source_id

class ProgressUI:
    def make_progress(self,folder):
        self.market_history=History(folder/'market-history.sqlite3');self.hcache=dh.Cache(folder/'catalog-cache');self.hcache.worker_gate=self.workers;self.hbusy=False;self.hlast=0;self.hcataloglast=0;self.hgeneration=0;self.hscope=None;self.hquotes=[];self.hmarket=None;self.haccount_until=0;self.haccount=None;self.haccount_auto=tk.BooleanVar(value=False);self.logtail=pg.LogTail();self.logwatch=False;self._lv_id=None;self._lv_reads=0
        opts=self.db.get('datahub',{});opts=opts if isinstance(opts,dict) else {}
        self.henabled=tk.BooleanVar(value=opts.get('auto',False) is True and os.getenv('WRAECLAST_OFFLINE')!='1');self.hbackend=tk.StringVar(value=str(opts.get('backend','')));self.hmessage=tk.StringVar(value='Aguardando sincronização');self.hkind=tk.StringVar(value='tree');self.hquery=tk.StringVar();self.hcategory=tk.StringVar(value='Currency')
        self.hmarketauto=tk.BooleanVar(value=opts.get('auto_market',False) is True and os.getenv('WRAECLAST_OFFLINE')!='1');self.hinterval=tk.StringVar(value=str(opts.get('market_minutes',60)))
        f=self.tabs['datahub'];self.label(f,'Catálogos públicos: GGG + RePoE. Economia: backend próprio configurável. Nenhuma API de builds privada. Cache compactado, sem envio de clipboard, logs ou PoB.')
        r=ttk.Frame(f);r.pack(fill='x');ttk.Checkbutton(r,text='Auto catálogos + mercado',variable=self.henabled,command=self.happly).pack(side='left');ttk.Button(r,text='Sincronizar agora',command=self.hstart).pack(side='left');ttk.Button(r,text='Aplicar configuração',command=self.happly).pack(side='left')
        r=ttk.Frame(f);r.pack(fill='x');ttk.Button(r,text='Selecionar bases/mods versionados…',command=self.hselect_equipment).pack(side='left');ttk.Button(r,text='Voltar ao cache móvel',command=self.hclear_equipment).pack(side='left');ttk.Button(r,text='Rever DNS',command=self.hretry_dns).pack(side='left')
        r=ttk.Frame(f);r.pack(fill='x');ttk.Label(r,text='Backend economia (opcional)').pack(side='left');ttk.Entry(r,textvariable=self.hbackend).pack(side='left',fill='x',expand=True)
        r=ttk.Frame(f);r.pack(fill='x');ttk.Checkbutton(r,text='Auto apenas preços',variable=self.hmarketauto,command=self.happly).pack(side='left');ttk.Label(r,text='Intervalo (min)').pack(side='left');ttk.Entry(r,textvariable=self.hinterval,width=5).pack(side='left');ttk.Button(r,text='Atualizar preços',command=lambda:self.hstart(True)).pack(side='left')
        ttk.Label(f,textvariable=self.hmessage,wraplength=750).pack(anchor='w');self.hsummary=self.text(f,5)
        r=ttk.Frame(f);r.pack(fill='x');self.hkindbox=ttk.Combobox(r,textvariable=self.hkind,state='readonly',width=10);self.hkindbox.pack(side='left');ttk.Entry(r,textvariable=self.hquery).pack(side='left',fill='x',expand=True);ttk.Button(r,text='Buscar catálogo',command=self.hsearch).pack(side='left')
        r=ttk.Frame(f);r.pack(fill='x');self.hcatbox=ttk.Combobox(r,textvariable=self.hcategory,state='readonly',width=19);self.hcatbox.pack(side='left');self.hcatbox.bind('<<ComboboxSelected>>',lambda e:self.hcategory_changed());ttk.Button(r,text='Cotação por nome',command=self.hprice).pack(side='left');ttk.Button(r,text='Copiar saída',command=lambda:self.copy(self.get(self.hout))).pack(side='left');self.hout=self.text(f,8)
        f=self.tabs['leveling'];self.label(f,'Árvores importadas do PoB, nível real informado ou detectado no Client.txt. Recompensas e conclusão de quests precisam de confirmação. Nenhuma passiva é inventada.')
        self.lv=tk.StringVar(value='1');self.lvarea=tk.StringVar(value='Área não detectada');self.lvstatus=tk.StringVar(value='Monitor desligado');r=ttk.Frame(f);r.pack(fill='x');ttk.Label(r,text='Nível atual').pack(side='left');ttk.Entry(r,textvariable=self.lv,width=6).pack(side='left');ttk.Button(r,text='Atualizar roteiro',command=self.lvreport).pack(side='left');ttk.Button(r,text='Importar PoB',command=self.import_file).pack(side='left');ttk.Button(r,text='Guia da campanha',command=self.lvguide).pack(side='left');ttk.Button(r,text='Checklist',command=lambda:self.go('campaign')).pack(side='left')
        self.buttons(f,[('Copiar roteiro',lambda:self.copy(self.get(self.lvout))),('Equipamentos por estágio',self.lvloadouts),('Escolher Client.txt',self.choose_log),('Detectar Steam/Proton',self.discover_log),('Iniciar/pausar leitura',self.lvtoggle),('Sincronizar personagem GGG',self.lvaccount)]);ttk.Checkbutton(f,text='GGG: atualizar personagem a cada 15 min nesta sessão (OAuth)',variable=self.haccount_auto,command=self.lvauto).pack(anchor='w');ttk.Label(f,textvariable=self.lvarea,wraplength=750).pack(anchor='w');ttk.Label(f,textvariable=self.lvstatus,wraplength=750).pack(anchor='w');self.lvout=self.text(f,13)
        f=self.tabs['atlas'];self.label(f,'Ranking por lucro líquido/h REAL registrado no perfil. Não estima loot que não foi registrado. Compare amostras e custos na mesma currency.');self.buttons(f,[('Atualizar ranking',self.atreport),('Registrar farm',lambda:self.go('farm')),('Atlas / guia',self.atguide),('Buscar passivas',self.atnodes)]);self.atout=self.text(f,13)
        f=self.tabs['mapinspect'];self.label(f,'Cole mapa/waystone manualmente. Regras conservadoras EN/PT; não substitui a leitura dos modificadores. Ausência de alertas NÃO significa mapa seguro.');self.mflags={k:tk.BooleanVar(value=False) for k in ('elemental','physical','regen','leech')};r=ttk.Frame(f);r.pack(fill='x');
        for k,n in [('elemental','Dano elemental'),('physical','Dano físico'),('regen','Depende de regen'),('leech','Depende de leech')]:ttk.Checkbutton(r,text=n,variable=self.mflags[k]).pack(side='left')
        self.mraw=self.text(f,6);self.label(f,'Trechos perigosos adicionais (um por linha)');self.mcustom=self.text(f,3);self.buttons(f,[('Ler clipboard + analisar',self.mclip),('Analisar',self.mreport),('Salvar critérios',self.msave),('Copiar relatório',lambda:self.copy(self.get(self.mout)))]);self.mout=self.text(f,7)
        self.r.after(1500,self.htick)
    def hretry_dns(self):
        if self.hbusy or not self.workers.available():self.hmessage.set('Operação em curso; tente após concluir.');return
        self.hcache.reset_dns();self.hmessage.set('Pausa DNS limpa nesta sessão. Clique em Sincronizar agora; limites HTTP continuam ativos.')
    def hselect_equipment(self):
        if not self.workers.available():self.hmessage.set("Operação em curso; tente após concluir.");return
        game,_,_=json.loads(self.current);scope=self.current
        path=filedialog.askopenfilename(parent=self.r,filetypes=[('Par versionado ZIP','*.zip')])
        if not path:return
        try:
            m,data,identity=es.inspect(path,game);del data
            if not messagebox.askyesno('Catálogo versionado',f"{game} | patch declarado {m['patch']} | commit {m['revision']}\nConfirme origem autorizada e correspondência commit/patch. Seleção vale nesta sessão; feche e reabra painéis de craft.",parent=self.r):return
            if self.current!=scope:raise ValueError('Perfil mudou; selecione novamente')
            self.workers.require();es.select(self.hcache,path,game,True,identity);self.hgeneration+=1;self.put(self.hout,'');self.hmessage.set(f"Par ativo nesta sessão: {game} / {m['patch']} / {m['revision'][:12]}. Reabra painéis de craft.")
        except Exception as e:self.hmessage.set(str(e))
    def hclear_equipment(self):
        if not self.workers.available():self.hmessage.set("Operação em curso; tente após concluir.");return
        g=json.loads(self.current)[0]
        if messagebox.askyesno('Cache móvel','Desativar par versionado e voltar ao cache sem patch confirmado?',parent=self.r):
            if not self.workers.available():self.hmessage.set('Operação em curso; tente após concluir.');return
            es.clear(self.hcache,g);self.hgeneration+=1;self.put(self.hout,'');self.hmessage.set('Cache móvel ativo; reabra painéis de craft.')
    def happly(self):
        try:
            base=self.hbackend.get().strip()
            if base:dh.backend_url(base,'/test')
            minutes=int(self.hinterval.get());market_sync.interval(json.loads(self.current)[0],minutes)
            if self.hmarketauto.get() and not base:raise ValueError('Configure um backend autorizado antes de ativar preços automáticos')
            self.db['datahub']={'auto':self.henabled.get(),'auto_market':self.hmarketauto.get(),'market_minutes':minutes,'backend':base};self.hgeneration+=1;self.hquotes=[];self.hmarket=None;self.hscope=None;self.hlast=0;self.hcataloglast=0;self.clear_market(False);self.put(self.hout,'');self.hmessage.set('Configuração aplicada; backend não recebe credenciais GGG.');self.save()
            self.htick_once()
        except Exception as e:
            prior=self.db.get('datahub',{});prior=prior if isinstance(prior,dict) else {}
            self.henabled.set(prior.get('auto',False) is True and os.getenv('WRAECLAST_OFFLINE')!='1');self.hmarketauto.set(prior.get('auto_market',False) is True and os.getenv('WRAECLAST_OFFLINE')!='1');self.hmessage.set(str(e))
    def preset(self):
        g,l,c=json.loads(self.current);p=self.db['profiles'][self.current];self.hgeneration+=1;self.hscope=None;self.hquotes=[];self.hmarket=None;self.hlast=0;self.hcataloglast=0;self.haccount=None;self.haccount_auto.set(False);self.pause_log();self.logtail=pg.LogTail();self.lvarea.set('Área não detectada');self.lvstatus.set('Monitor desligado (ative no perfil correto)');self.lv.set(str(p.get('leveling_level','1')));self.hkindbox['values']=list(dh.catalog(g));self.hkind.set('tree');self.hcatbox['values']=economy.CATEGORIES[g]+dh.UNIQUE[g];self.hcategory.set('Currency');self.hquery.set('');self.put(self.hsummary,'');self.put(self.hout,'');self.hmessage.set('Dados do perfil serão sincronizados se habilitado; confira a seleção versionada');self.put(self.mraw,'');self.put(self.mout,'');self.put(self.mcustom,p.get('map_custom',''));mf=p.get('map_flags',{});mf=mf if isinstance(mf,dict) else {}
        for k,v in self.mflags.items():v.set(mf.get(k,False) is True)
        self.lvreport(False);self.atreport();self.r.after(1500,self.htick_once)
    def htick_once(self):
        if self.gaming.get() or not self.workers.available() or self.hbusy or not self.current or os.getenv('WRAECLAST_OFFLINE')=='1':return
        now=time.monotonic();g=json.loads(self.current)[0];opts=self.db.get('datahub',{});opts=opts if isinstance(opts,dict) else {}
        try:delay=market_sync.interval(g,opts.get('market_minutes',60))
        except ValueError:delay=market_sync.interval(g)
        if self.henabled.get() and (not self.hcataloglast or now-self.hcataloglast>=86400):self.hstart()
        elif (self.henabled.get() or self.hmarketauto.get()) and (not self.hlast or now-self.hlast>=delay):self.hstart(True)
    def htick(self):
        self.htick_once()
        if not self.gaming.get() and self.workers.available() and self.haccount_auto.get() and time.monotonic()>=self.haccount_until:self.lvaccount()
        self.r.after(60000,self.htick)
    def hcategory_changed(self):
        self.hgeneration+=1;self.hlast=0;self.put(self.hout,'Categoria alterada; sincronize para atualizar cotações.');self.r.after(500,self.htick_once)
    def hstart(self,market_only=False):
        if self.hbusy or not self.current or os.getenv('WRAECLAST_OFFLINE')=='1':return
        try:self.workers.require()
        except ValueError as e:self.hmessage.set(str(e));return
        scope=self.current;g,l,c=json.loads(scope);gen=self.hgeneration;opts=self.db.get('datahub',{});base=opts.get('backend','') if isinstance(opts,dict) else '';cat=self.hcategory.get();marketcat=self.marketcat.get();self.hbusy=True;self.hlast=time.monotonic()
        if not market_only:self.hcataloglast=self.hlast
        self.hmessage.set('Sincronizando preços em worker separado...' if market_only else 'Sincronizando em worker separado...')
        def worker():
            summary=[];leagues={};quotes=[];market=None;success=False
            try:
                if not market_only:
                    for kind,url in dh.catalog(g).items():
                        if self.stop.is_set():break
                        try:
                            v,state=self.hcache.get(url,kind,86400);summary.append(f'{kind}: {state}'+(f" • recebido {time.strftime('%d/%m %H:%M',time.localtime(v['fetched']))}" if v else ''))
                            del v
                        except Exception as e:summary.append(f'{kind}: {type(e).__name__}')
                result=market_sync.collect(self.hcache,self.market_history,base,g,l,cat,marketcat,self.stop)
                summary.extend(result['summary']);leagues=result['leagues'];quotes=result['quotes'];market=result['market'];success=True
            except Exception as e:summary.append('Falha parcial: '+type(e).__name__)
            self.hotq.put(('hub',(scope,gen,summary,leagues,quotes,market,success)))
        try:self.workers.start('Sincronização Data Hub',worker)
        except Exception as e:self.hbusy=False;self.hlast=0;self.hcataloglast=0;self.hmessage.set(str(e))
    def hdone(self,value):
        self.hbusy=False;scope,gen,lines,leagues,quotes,market,ok=value
        if scope!=self.current or gen!=self.hgeneration:
            self.hlast=0;self.htick_once();return
        g,l,c=json.loads(scope);self.hscope=scope;self.hquotes=quotes;self.hmarket=market;self.put(self.hsummary,'\n'.join(lines));self.hmessage.set('Sincronização encerrada; confira origem, idade e falhas por fonte.')
        if leagues:self.league_ids[g]=leagues;self.leaguebox['values']=list(dict.fromkeys(['Standard','Hardcore','SSF Standard','SSF Hardcore']+list(leagues)))
        if market and self.marketcat.get()==market[4]:
            unit,rr,stamp,state,cat=market;self.market_rows=rr;self.market_scope=(g,l,cat,unit);self.marketmsg.set(f'{g} / {l} / {cat} • {unit} • recebido {stamp} • {state}');self.render_market()
    def hsearch(self):
        g,_,_=json.loads(self.current);kind=self.hkind.get();q=self.hquery.get().strip();url=dh.catalog(g).get(kind)
        if not url or not q:self.put(self.hout,'Informe termo ou ID.');return
        scope=self.current;gen=self.hgeneration
        def worker():
            try:
                pair=es.selected(self.hcache,g) if kind in ('bases','mods') else None
                if pair is not None:
                    data,meta=pair;rows=dh.search_records(kind,data[kind],q);out=ci.catalog_label(meta)+'\n'+('\n\n'.join(f'{k} | {n}\n{r}' for k,n,r in rows) or 'Nenhum resultado.');self.hotq.put(('hubsearch',(scope,gen,kind,q,out)));return
            except Exception as e:self.hotq.put(('hubsearch',(scope,gen,kind,q,str(e))));return
            try:
                result=self.hcache.search_local(url,kind,q)
                if result is None:out='Sem cache válido para este catálogo. Sincronize primeiro.'
                else:
                    fetched,rows=result;out=f'{url}\nRecebido: {time.strftime("%d/%m %H:%M",time.localtime(fetched))} • versão do jogo não confirmada\n'+('\n\n'.join(f'{k} | {n}\n{r}' for k,n,r in rows) or 'Nenhum resultado.')
            except (ValueError,OSError,OverflowError,TypeError) as e:out=str(e)
            self.hotq.put(('hubsearch',(scope,gen,kind,q,out)))
        try:self.workers.start('Busca Data Hub',worker)
        except Exception as e:self.hmessage.set(str(e))
    def hprice(self):
        q=self.hquery.get().strip().casefold();cat=self.hcategory.get();rows=[r for r in self.hquotes if r['category']==cat and q in r['name'].casefold()] if q and self.hscope==self.current else []
        self.put(self.hout,'Estimativas de mercado (não ofertas individuais ou vendas garantidas).\n'+('\n'.join(f"{r['name']} | {r.get('base','')} {r.get('variant','')} | {r['price']:.5g} {r['unit']} | corrompido: {r.get('corrupted','—')} | {r['received']} ({r['state']})" for r in rows[:100]) or 'Sem dados correspondentes. Selecione categoria e sincronize.'))
    def hloot_hint(self,it):
        if self.hscope!=self.current:return ''
        names={str(it.get('name','')).casefold(),str(it.get('base','')).casefold()}; rarity=str(it.get('rarity','')).casefold()
        if rarity not in ('unique','único','unico','currency','moeda'):return ''
        rows=[r for r in self.hquotes if r['name'].casefold() in names and (('variant' in r)==(rarity in ('unique','único','unico')))]
        if not rows:return ''
        return '\n'.join(f"Estimativa {r['name']}: {r['price']:.4g} {r['unit']} | variante {r.get('variant','—')} | corrompido {r.get('corrupted','—')} | {r['received']} ({r['state']}); confirme equivalência." for r in rows[:8])
    def lvguide(self):self.open('https://domistae.github.io/poe2-leveling/' if json.loads(self.current)[0]=='PoE 2' else 'https://www.poewiki.net/wiki/Act')
    def lvloadouts(self):
        from leveling_loadout_ui import open_loadout
        return open_loadout(self)
    def lvreport(self,persist=True):
        try:
            level=int(self.lv.get());assert 1<=level<=100,'Nível deve estar entre 1 e 100'
            if persist:self.db['profiles'][self.current]['leveling_level']=str(level);self.save()
            report=pg.stage_report(self.raw_pob,level) if self.raw_pob else 'Importe uma build com árvores nomeadas Level 10, Level 20 etc.\nChecklist e guia externo estão disponíveis sem PoB.'
            if self.haccount:report+='\n\n'+pg.account_report(self.haccount)
            self.put(self.lvout,report)
        except Exception as e:self.put(self.lvout,str(e))
    def lvtoggle(self):
        if self.logwatch:self.pause_log();return
        p=self.logpath.get()
        if not p or not Path(p).is_file():self.lvstatus.set('Selecione Client.txt do jogo atual');return
        if not messagebox.askyesno('Leitura local','Ler novas linhas do Client.txt para detectar área e nível? Nada será enviado à internet. Confirme jogo e personagem corretos.'):return
        self.logtail=pg.LogTail();self.logwatch=True;self.lvstatus.set('Leitura ativa; área é do log, confirme personagem. Quest não é marcada automaticamente.')
        try:self.logtail.read(p,json.loads(self.current)[2])
        except Exception as e:self.pause_log(str(e))
        self.schedule_log()
    def pause_log(self,message="Monitor pausado"):
        self.logwatch=False;self.schedule_log();self.lvstatus.set(message)
    def schedule_log(self):
        if self._lv_id is not None:self.r.after_cancel(self._lv_id);self._lv_id=None
        if self.logwatch:self._lv_id=self.r.after(self.policy.log_poll,self.lvtick)
    def lvtick(self):
        self._lv_id=None
        if self.logwatch:
            try:
                self._lv_reads+=1;a,l=self.logtail.read(self.logpath.get(),json.loads(self.current)[2])
                if a:self.lvarea.set('Área (log): '+a);self.record_area(a)
                if l:self.lv.set(str(l));self.lvreport()
            except Exception as e:self.pause_log('Monitor pausado: '+str(e))
        self.schedule_log()
    def lvauto(self):
        if self.haccount_auto.get():
            if not all(os.getenv(k) for k in ('WRAECLAST_GGG_TOKEN','WRAECLAST_GGG_CLIENT_ID','WRAECLAST_GGG_CONTACT')) or not messagebox.askyesno('OAuth GGG','Consultar periodicamente o snapshot do personagem selecionado usando a autorização oficial configurada? Somente leitura; dados do inventário permanecem locais.'):
                self.haccount_auto.set(False);return
            self.lvaccount()
    def lvaccount(self):
        if time.monotonic()<self.haccount_until:self.lvstatus.set('Consulta em pausa (cooldown)');return
        if not all(os.getenv(k) for k in ('WRAECLAST_GGG_TOKEN','WRAECLAST_GGG_CLIENT_ID','WRAECLAST_GGG_CONTACT')):self.lvstatus.set('OAuth oficial não configurado. Consulte ATUALIZACAO_0.6.md.');return
        try:self.workers.require()
        except ValueError as e:self.lvstatus.set(str(e));return
        scope=self.current;g,l,c=json.loads(scope);self.haccount_until=time.monotonic()+900;self.lvstatus.set('Consultando API oficial...')
        def worker():
            try:
                ch=dh.official_character(g,c)
                if ch.get('league')!=l:raise ValueError('Liga retornada não coincide com perfil')
                self.hotq.put(('account',(scope,ch,'OK')))
            except Exception as e:
                from urllib.error import HTTPError
                msg=f'HTTP {e.code}' if isinstance(e,HTTPError) else type(e).__name__;delay=dh.retry_after(e.headers.get('Retry-After','')) if isinstance(e,HTTPError) else 0
                self.hotq.put(('account',(scope,None,msg,max(3600,delay))))
        try:self.workers.start('Consulta GGG',worker)
        except Exception as e:self.haccount_until=0;self.lvstatus.set(str(e))
    def account_done(self,v):
        scope,ch,msg=v[:3]
        if len(v)>3:self.haccount_until=max(self.haccount_until,time.monotonic()+v[3])
        if scope!=self.current:return
        if not ch:self.haccount_auto.set(False);self.lvstatus.set('GGG: '+msg+'; verifique credenciais e escopos. Atualização automática pausada.');return
        self.haccount=ch;lvl=ch.get('level');self.lvstatus.set(f"GGG: {ch.get('name')} / {ch.get('class','?')} / {ch.get('league')} • snapshot de servidor, não estado ao vivo")
        if isinstance(lvl,int) and 1<=lvl<=100:self.lv.set(str(lvl));self.lvreport()
        else:self.lvreport(False)
    def atreport(self):
        if not self.current:return
        p=self.db['profiles'][self.current];rows=pg.atlas_rank(p.get('farm',[]));u=p.get('farm_unit','Divine');g=json.loads(self.current)[0];lines=['PROGRESSÃO — checklist genérico, confirme patch','1. Concluir campanha e revisar defesas.','2. Iniciar mapas/waystones de menor risco.','3. Progredir tiers e objetivos de Atlas conforme guia do patch.','4. Medir custo, tempo, mortes e lucro; comparar estratégias.','','RANKING DO PERFIL (amostra, não previsão)']
        for n,count,m,pf,rate in rows:lines.append(f'{n} | {count} sessões | {m:.0f} min | {pf:.3g} {u} líquido | {rate:.3g} {u}/h'+(' • amostra pequena' if count<3 else ''))
        if not rows:lines.append('Registre sessões na aba Farm.')
        lines.append('\n'+('Árvore oficial do Atlas disponível no Data Hub (PoE 1).' if g=='PoE 1' else 'PoE 2: guia externo de Atlas; não há export oficial do Atlas nesta integração.'));self.put(self.atout,'\n'.join(lines))
    def atguide(self):self.open('https://domistae.github.io/poe2-leveling/' if json.loads(self.current)[0]=='PoE 2' else 'https://www.poewiki.net/wiki/Atlas_of_Worlds')
    def atnodes(self):
        self.go('datahub');self.hkind.set('atlas' if json.loads(self.current)[0]=='PoE 1' else 'areas');self.put(self.hout,'Pesquise nome/ID; confira versão do catálogo.')
    def mclip(self):
        try:self.put(self.mraw,self.r.clipboard_get());self.mreport()
        except Exception as e:self.put(self.mout,str(e))
    def mreport(self):
        try:
            hits=pg.map_inspect(self.get(self.mraw),{k:v.get() for k,v in self.mflags.items()},self.get(self.mcustom));self.put(self.mout,('ALERTAS (heurística):\n'+'\n'.join(f'{a} | {b} | {c}' for a,b,c in hits) if hits else 'Nenhum padrão conhecido identificado.')+'\n\nLeia TODOS os mods, inclusive os não reconhecidos. Nenhuma garantia de segurança; não é simulação PoB.')
        except Exception as e:self.put(self.mout,str(e))
    def msave(self):
        c=self.get(self.mcustom)
        if len(c)>3000:self.status.set('Regras acima de 3000 caracteres');return
        p=self.db['profiles'][self.current];p['map_custom']=c;p['map_flags']={k:v.get() for k,v in self.mflags.items()};self.save();self.mreport()
