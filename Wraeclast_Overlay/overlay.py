import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import platform_support
import os, json, time, webbrowser, subprocess, threading, queue, shutil, sys, hashlib, tempfile, logging, traceback
import storage, economy, intelligence as bi
import performance as perf
import window_safety
from task_gate import TaskGate
from performance_ui import open_preferences, apply_appearance
import brain_bridge
import engine_contract
import engine_metrics
from deferred_ui import action
open_history=action("market_history_ui","open_history")
from suite_ui import add_suite
from compact_overlay_ui import add_compact,close_web,open_compact,open_web,hot_item
from endgame_ui import add_endgame
from intelligence_ui import IntelligenceUI
from qol_ui import QoLUI
from progress_ui import ProgressUI
from companion_ui import CompanionUI
from build_roulette_ui import open_roulette
from logging.handlers import RotatingFileHandler
from engine import *
HOME=Path(__file__).resolve().parent
DATA=platform_support.data_dir(); DATA.mkdir(parents=True,exist_ok=True)
CONFIG=DATA/'profiles.json'
logging.basicConfig(level=logging.INFO,handlers=[RotatingFileHandler(DATA/'overlay.log',maxBytes=500000,backupCount=2,encoding='utf-8')],format='%(asctime)s %(levelname)s %(message)s')
BG='#14171c'; PANEL='#20252d'; FG='#e6e0d6'; GOLD='#d7b675'
LINKS={'PoE2 MultiTool':'https://poe2mt.com/','PoE2Brain':'https://github.com/lifan-builds/poe2brain','PoE2Brain Windows':'https://github.com/lifan-builds/poe2brain/blob/main/docs/zh/QUICKSTART_WINDOWS.md','Guia do Exilado':'https://github.com/zahduk/guia-do-exilado/releases','PoE Lurker':'https://github.com/C1rdec/Poe-Lurker','PoEconomics':'https://poeconomics.com/','Exile Compare':'https://exilecompare.com/','Craft of Exile':'https://www.craftofexile.com/','PoE 2 campanha':'https://domistae.github.io/poe2-leveling/','PoE 1 wiki':'https://www.poewiki.net/','FilterBlade':'https://www.filterblade.xyz/','PoEDB':'https://poedb.tw/','PoE2DB':'https://poe2db.tw/','GGG regras':'https://www.pathofexile.com/developer/docs'}
DEFAULT_TASKS=['Conferir rota e recompensas permanentes no guia da versão','Conferir pontos passivos e ascendência','Atualizar arma ou fonte principal de dano','Revisar resistências e vida/ES','Conferir gemas e suportes','Revisar equipamentos antes do endgame']
class App(IntelligenceUI, QoLUI, ProgressUI, CompanionUI):
    def __init__(self,root,safe_window=False):
        self.safe_window=bool(safe_window)
        self.r=root; root.title('Wraeclast Overlay 0.73-dev | Desktop Windows / Linux'); root.geometry('1050x720'); root.minsize(660,440); root.configure(bg=BG)
        self.window_trace=window_safety.attach(root,'main')
        logging.info('Inicialização desktop 0.73-dev: sistema=%s sessão=%s Tk=%s janela_segura=%s',sys.platform,platform_support.desktop_info()['session'],tk.TkVersion,self.safe_window)
        signature=storage.file_signature(CONFIG);self.db,self.storage_warning=storage.load(CONFIG);
        if signature!=storage.file_signature(CONFIG):self.storage_warning="Arquivo de perfis mudou durante a leitura; reinicie após revisão."
        self.writer=None
        if not self.storage_warning:
            try:self.writer=storage.ProfileWriter(CONFIG,self.db,signature)
            except (ValueError,TypeError,OverflowError) as exc:self.storage_warning='Perfil não serializável; salvamento bloqueado: '+str(exc)
        self.workers=TaskGate();self.gaming=tk.BooleanVar(value=False);self.preferences=perf.preferences(self.db.get("appearance"));self.policy=perf.policy(self.preferences);self._poll_id=None;self._autosave_id=None;self._clock_id=None;self._poll_count=0;self.queue_adaptive=perf.AdaptiveQueue();self._poll_delay=0;self._text_updates=0; self.raw_pob=''; self.engine_metrics_record=None; self.market_rows=[]; self.market_scope=None; self.league_ids={}; self.brainproc=None; self.proc_lock=threading.Lock()
        root.report_callback_exception=self.callback_error
        self.db.setdefault('profiles',{}); self.current=None; self.hotq=queue.Queue(); self.stop=threading.Event(); self.job=False; self.timer=None; self.elapsed=0
        s=ttk.Style(); s.theme_use('clam'); s.configure('.',background=BG,foreground=FG,fieldbackground=PANEL,font=('Segoe UI',10)); s.configure('TButton',background=PANEL,foreground=FG,padding=6); s.map('TButton',background=[('active','#38414a')]); s.configure('TNotebook',background=BG,borderwidth=0); s.configure('TNotebook.Tab',padding=(9,6)); s.map('TNotebook.Tab',background=[('selected','#594829')],foreground=[('selected','#fff2d4')]); s.configure('TEntry',fieldbackground=PANEL,foreground=FG); s.configure('TCombobox',fieldbackground=PANEL,foreground=FG); s.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)]); s.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=FG); s.configure('Treeview.Heading',background=BG,foreground=GOLD)
        head=ttk.Frame(root,padding=10); head.pack(fill='x'); tk.Label(head,text='W R A E C L A S T   /   OVERLAY',bg=BG,fg=GOLD,font=('Segoe UI',17,'bold')).pack(anchor='w')
        row=ttk.Frame(head); row.pack(fill='x',pady=6); self.game=tk.StringVar(value=self.db.get('game','PoE 2')); self.league=tk.StringVar(value=self.db.get('league','Standard')); self.char=tk.StringVar(value=self.db.get('char','Principal'))
        self.gamebox=ttk.Combobox(row,textvariable=self.game,values=['PoE 1','PoE 2'],state='readonly',width=8); self.gamebox.pack(side='left'); self.leaguebox=ttk.Combobox(row,textvariable=self.league,values=['Standard','Hardcore','SSF Standard','SSF Hardcore'],width=19); self.leaguebox.pack(side='left',padx=4); ttk.Entry(row,textvariable=self.char,width=15).pack(side='left'); ttk.Button(row,text='Aplicar perfil',command=self.switch).pack(side='left',padx=4); ttk.Button(row,text='Ocultar',command=self.toggle).pack(side='right'); self.pin=tk.BooleanVar(value=window_safety.effective_pin(self.preferences['pin'],self.safe_window)); self.pin_button=ttk.Checkbutton(row,text='Fixar',variable=self.pin,command=self.set_pin); self.pin_button.pack(side='right'); self.pin_button.configure(state='disabled' if self.safe_window else 'normal')
        self.status=tk.StringVar(value='Pronto • copie itens manualmente com Ctrl+C'); ttk.Label(root,textvariable=self.status,wraplength=810,padding=(12,3)).pack(side='bottom',fill='x')
        self.nb=ttk.Notebook(root); self.nb.pack(fill='both',expand=True,padx=10,pady=5); self.tabs={}
        for key,title in [('home','Painel'),('intel','Build Intel'),('items','Itens / PoB'),('campaign','Campanha'),('craft','Craft'),('trade','Trade'),('regex','Regex'),('notes','Notas'),('brain','Integrações'),('market','Economia'),('farm','Farm'),('qol','Smart QoL'),('leveling','Leveling'),('atlas','Atlas'),('mapinspect','Map Inspector'),('datahub','Data Hub'),('companion','Companion'),('diag','Diagnóstico')]:
            f=ttk.Frame(self.nb,padding=10); self.nb.add(f,text=title); self.tabs[key]=f
        nav=ttk.Frame(head);nav.pack(fill='x');self.navnames={self.nb.tab(f,'text'):k for k,f in self.tabs.items()};self.navchoice=tk.StringVar(value='Painel');navbox=ttk.Combobox(nav,textvariable=self.navchoice,values=list(self.navnames),state='readonly',width=22);navbox.pack(side='left');navbox.bind('<<ComboboxSelected>>',lambda e:self.go(self.navnames[self.navchoice.get()]));self.nb.bind('<<NotebookTabChanged>>',lambda e:self.navchoice.set(self.nb.tab(self.nb.select(),'text')));ttk.Button(nav,text='Aparência / desempenho',command=lambda:open_preferences(self)).pack(side='right');ttk.Label(nav,text='Módulos').pack(side='left',padx=5);ttk.Checkbutton(nav,text='Gaming',variable=self.gaming,command=self.set_gaming).pack(side='right',padx=6)
        self.make_home(); self.make_items(); self.make_intelligence(); self.make_farm(); self.make_campaign(); self.make_craft(); self.make_trade(); self.make_regex(); self.make_notes(); self.make_brain(); self.make_market(); self.make_diag(); self.make_qol(); self.make_progress(DATA); self.companion_home=HOME; self.make_companion(); add_suite(self); add_endgame(self); add_compact(self); apply_appearance(self); self.switch(); root.protocol('WM_DELETE_WINDOW',self.close)
        if os.name=='nt' and os.getenv('WRAECLAST_DIAGNOSTIC')!='1': threading.Thread(target=self.hotkeys,daemon=True).start()
        else: self.status.set('Atalhos locais Ctrl+Shift+F7–F12; globais indisponíveis nesta sessão')
        self.bind_local_shortcuts()
        root.bind("<Map>",self._queue_mapped,add="+");self.schedule_poll(); self.tick(); self.schedule_autosave()
        if self.storage_warning: self.r.after(200,lambda:messagebox.showwarning('Recuperação',self.storage_warning))
    def bind_local_shortcuts(self):
        actions={7:self.open_wheel,8:self.qhot,9:self.toggle,10:lambda:hot_item(self),11:lambda:self.go('campaign'),12:lambda:self.go('craft')}
        def bind_action(cb):
            def run(event):cb();return 'break'
            return run
        for key,cb in actions.items():self.r.bind(f'<Control-Shift-F{key}>',bind_action(cb))
    def text(self,parent,height=6):
        _,panel,fg,_=perf.PALETTES[self.preferences['palette']];t=tk.Text(parent,height=height,bg=panel,fg=fg,insertbackground=fg,wrap='word',font=('Consolas',self.preferences['font']),undo=True,maxundo=20,relief='flat'); t.pack(fill='both',expand=True,pady=4); return t
    def put(self,t,txt):
        if t.get('1.0','end-1c')==txt:return
        t.delete('1.0','end'); t.insert('1.0',txt)
        # Programmatic replacement is a new report/context, not user typing.
        t.edit_reset();self._text_updates+=1
    def set_pin(self):
        if self.safe_window:
            self.pin.set(False); return
        logging.info('Janela main: fixação solicitada=%s',self.pin.get())
        self.preferences={**self.preferences,'pin':self.pin.get()};self.db['appearance']=self.preferences
        self.r.attributes('-topmost',self.pin.get());self.save()
    def apply_preferences(self,values):
        if self.safe_window:values={**values,'pin':self.preferences['pin']}
        self.preferences=perf.preferences(values);self.policy=perf.GAMING_POLICY if self.gaming.get() else perf.policy(self.preferences);self.db['appearance']=self.preferences
        apply_appearance(self);self.queue_adaptive.reset();self.schedule_poll();self.schedule_autosave();self.schedule_log();self.tick();return self.save()
    def set_gaming(self):
        enabled=self.gaming.get();self.policy=perf.GAMING_POLICY if enabled else perf.policy(self.preferences)
        self.queue_adaptive.reset();self.schedule_poll();self.schedule_autosave();self.schedule_log()
        self.status.set('Gaming: auto catálogos/preços e OAuth pausados; leitura de log mais lenta. Operações iniciadas podem terminar.' if enabled else 'Gaming desativado; preferências e sincronização automática retomam no próximo tick.')
    def queue_active(self):
        return self.job or not self.workers.available() or getattr(self,'hbusy',False) or not self.hotq.empty()
    def _queue_mapped(self,event):
        if event.widget is self.r and self.gaming.get() and not self.stop.is_set():
            self.queue_adaptive.reset();self.schedule_poll()
    def schedule_poll(self):
        if self._poll_id is not None:self.r.after_cancel(self._poll_id)
        self._poll_delay=self.queue_adaptive.delay(self.policy,gaming=self.gaming.get(),active=self.queue_active(),hidden=self.r.state() in ('withdrawn','iconic'),windows=os.name=='nt')
        self._poll_id=self.r.after(self._poll_delay,self.poll)
    def schedule_autosave(self):
        if self._autosave_id is not None:self.r.after_cancel(self._autosave_id)
        self._autosave_id=self.r.after(self.policy.autosave,self.autosave)
    def get(self,t): return t.get('1.0','end-1c')
    def buttons(self,parent,items):
        r=ttk.Frame(parent); r.pack(fill='x',pady=3)
        for name,cb in items: ttk.Button(r,text=name,command=cb).pack(side='left',padx=(0,4))
        return r
    def label(self,f,t): ttk.Label(f,text=t,wraplength=790).pack(anchor='w',pady=3)
    def go(self,key): self.nb.select(self.tabs[key]); self.r.deiconify(); self.r.lift()
    def open(self,url): webbrowser.open(url)
    def copy(self,text): self.r.clipboard_clear(); self.r.clipboard_append(text); self.status.set('Copiado para área de transferência. Nenhum input enviado ao jogo.')
    def save(self):
        if self.current is None:return
        try: self.qstore()
        except Exception as e: self.status.set(str(e)); return False
        p=self.db['profiles'][self.current]; p.update(raw_pob=self.raw_pob,craft_settings={'values':[v.get() for v in self.cvars],'target':self.target.get(),'budget':self.budget.get()},notes=self.get(self.notes),tasks=self.tasks,elapsed=self.elapsed+(time.monotonic()-self.timer if self.timer else 0),trades=self.trades,craftlog=self.craftlog,build=self.build,brain=self.brainpath.get(),logpath=self.logpath.get())
        if self.storage_warning: self.status.set(self.storage_warning); return False
        try:
            if self.writer is None:raise ValueError('Armazenamento bloqueado')
            self.writer.save(self.db); return True
        except Exception as e:
            logging.exception('Falha ao salvar perfil'); self.status.set('Erro ao salvar: '+str(e)); return False
    def switch(self):
        if self.current is not None and getattr(self,'splits',None) and (self.splits.rows or self.splits.start is not None) and not messagebox.askyesno('Splits','Trocar perfil encerra o run e descarta splits em memória. Exporte antes se necessário. Continuar?'):return
        if self.job:
            self.status.set("Aguarde a CLI externa finalizar antes de trocar o perfil");return
        if self.current is not None and not self.save() and not self.storage_warning:
            self.status.set('Salvamento falhou. Corrija antes de trocar de perfil.');return
        g=self.game.get(); l=self.league.get().strip(); c=self.char.get().strip()
        if g not in ('PoE 1','PoE 2') or not l or not c: messagebox.showwarning('Perfil','Informe liga e personagem'); return
        self.engine_receipt=None; self.current=json.dumps([g,l,c],ensure_ascii=False); self.db.update(game=g,league=l,char=c); p=self.db['profiles'].setdefault(self.current,{})
        self.engine_metrics_record=None; self.put(self.notes,p.get('notes','')); self.tasks=p.get('tasks',[[x,False] for x in DEFAULT_TASKS]); self.trades=p.get('trades',[]); self.craftlog=p.get('craftlog',[]); self.build=p.get('build',{}); self.raw_pob=p.get('raw_pob','');
        if self.raw_pob:
            try:self.build=pob_load(self.raw_pob)
            except Exception:self.build={}
        cs=p.get('craft_settings',{}); vals=cs.get('values',['0','1','10','0']); [v.set(x) for v,x in zip(self.cvars,vals if isinstance(vals,list) and len(vals)==4 else ['0','1','10','0'])]; self.target.set(str(cs.get('target',''))); self.budget.set(str(cs.get('budget','0'))); self.cresult.set(''); self.clear_market(); self.elapsed=p.get('elapsed',0); self.timer=None; self.brainpath.set(p.get('brain','')); self.logpath.set(p.get('logpath','')); self.put(self.old,''); self.put(self.new,''); self.put(self.itemout,''); self.put(self.logtext,''); self.put(self.brainout,''); self.refresh_campaign(); self.refresh_trades(); self.refresh_craft(); self.refresh_build(); self.reset_intel(); self.reset_farm(); self.qreset(); self.preset(); self.reset_companion(); self.tick(); self.profilelabel.set(f'{g}  /  {l}  /  {c}'); self.status.set('Perfil ativo: '+self.profilelabel.get()); return self.save()
    def make_home(self):
        f=self.tabs['home']; self.profilelabel=tk.StringVar(); ttk.Label(f,textvariable=self.profilelabel,font=('Segoe UI',15,'bold'),foreground=GOLD).pack(anchor='w'); self.label(f,'Use o jogo em janela sem bordas. Atalhos globais Windows: Ctrl+Alt+F9 (mostrar/ocultar), F8 (Loot), F10 (ler clipboard), F11 (campanha), F12 (craft). Nenhum input é enviado ao jogo.')
        for title,items in [('BUILD & PROGRESSÃO',[('🎲 Roleta de builds',lambda:open_roulette(self)),('Build Intelligence',lambda:self.go('intel')),('Itens / PoB',lambda:self.go('items')),('Campanha',lambda:self.go('campaign'))]),('ECONOMIA & CRAFT',[('Smart QoL',lambda:self.go('qol')),('Craft manual',lambda:self.go('craft')),('Trade',lambda:self.go('trade')),('Economia',lambda:self.go('market')),('Farm',lambda:self.go('farm')),('Regex',lambda:self.go('regex'))]),('PERSONALIZAÇÃO',[('Notas',lambda:self.go('notes')),('Integrações',lambda:self.go('brain')),('Modo compacto',self.compact),('Companion',lambda:self.go('companion')),('Diagnóstico',lambda:self.go('diag'))])]:
            self.label(f,title); self.buttons(f,items)
        self.label(f,'Já tem sua build? Importe o PoB. Não sabe o que jogar? Gire a roleta e ative a escolha em um novo perfil.'); self.buttons(f,[('Já tenho: importar XML',self.import_file),('Já tenho: colar PoB',self.import_clip),('Não sei: girar roleta',lambda:open_roulette(self))]); self.label(f,'Os atalhos leem somente conteúdo já copiado por você. O cálculo de diferenças de atributos não substitui o motor PoB.')
    def compact(self): self.r.geometry('690x465')
    def make_items(self):
        f=self.tabs['items']; self.buildinfo=tk.StringVar(); ttk.Label(f,textvariable=self.buildinfo,wraplength=780).pack(anchor='w'); self.buttons(f,[('Importar XML PoB',self.import_file),('Importar código PoB',self.import_clip),('Resumo build',self.build_summary),('Não sei: girar roleta',lambda:open_roulette(self))]); r=ttk.Frame(f); r.pack(fill='x'); self.slot=tk.StringVar(); self.slotbox=ttk.Combobox(r,textvariable=self.slot,state='readonly',width=21); self.slotbox.pack(side='left'); ttk.Button(r,text='Usar equipamento PoB',command=self.use_slot).pack(side='left',padx=3); ttk.Button(r,text='Ler clipboard',command=self.clip_item).pack(side='left')
        self.label(f,'Item atual (cole ou selecione do PoB)'); self.old=self.text(f,4); self.label(f,'Item candidato (Ctrl+C no jogo, depois Ctrl+Alt+F10)'); self.new=self.text(f,4); self.buttons(f,[('Comparar atributos',self.compare_items),('Inspecionar loot',self.qfrom_item),('Copiar candidato',lambda:self.copy(self.get(self.new)))]); self.itemout=self.text(f,5)
    def import_file(self):
        p=filedialog.askopenfilename(filetypes=[('PoB XML','*.xml'),('Todos','*.*')]);
        if p:
            try:
                if Path(p).stat().st_size>MAX_XML:raise ValueError('Arquivo grande demais')
                self.import_raw(Path(p).read_text(encoding='utf-8-sig'))
            except Exception as e:messagebox.showerror('PoB',str(e))
    def import_clip(self):
        try:self.import_raw(self.r.clipboard_get())
        except Exception as e:messagebox.showerror('PoB',str(e))
    def import_raw(self,raw):
        parsed=pob_load(raw); self.engine_receipt=None; self.engine_metrics_record=None; self.put(self.old,''); self.put(self.new,''); self.build=parsed; self.raw_pob=raw.strip(); self.refresh_build(); self.build_summary(); self.refresh_intel(); self.lvreport(False); self.save()
    def refresh_build(self):
        b=self.build; self.buildinfo.set(f"{b.get('class','Sem build')} / {b.get('asc','—')} / nível {b.get('level','—')} • {len(b.get('slots',{}))} slots • confirme o jogo do arquivo"); slots=list(b.get('slots',{})); self.slotbox['values']=slots; self.slot.set(slots[0] if slots else '')
    def use_slot(self): self.put(self.old,self.build.get('slots',{}).get(self.slot.get(),''))
    def build_summary(self):
        b=self.build; lines=['GEMAS (conjunto ativo identificado):']+b.get('groups',[])+b.get('warnings',[])+['','ÁRVORES IMPORTADAS:']
        for t in b.get('trees',[]): lines.append(f"{t['title']} | {t['version']} | {len([n for n in t['nodes'].split(',') if n])} IDs de nós\n{t['url'] or '(sem URL)'}")
        self.put(self.itemout,'\n'.join(lines))
    def clip_item(self):
        self.go('items')
        try:
            t=self.r.clipboard_get()
            if not any(x in t.lower() for x in ('rarity:','raridade:','item class:','classe do item:')): raise ValueError('Copie primeiro um item do jogo usando Ctrl+C.')
            self.put(self.new,t);
            if not self.get(self.old).strip() and self.slot.get():self.use_slot()
            self.compare_items()
        except Exception as e:self.status.set(str(e))
    def compare_items(self):
        a,b=self.get(self.old),self.get(self.new)
        if not a.strip() or not b.strip():self.put(self.itemout,'Preencha o item atual e o candidato para comparar.');return
        lines=[item_label(a)+' → '+item_label(b),'Diferenças literais (não são DPS/EHP):']+[f'{k:20} {x:g} → {y:g} ({d:+g})' for k,x,y,d in compare(a,b)]; self.put(self.itemout,'\n'.join(lines+['','Modificadores não reconhecidos não são avaliados. Parser parcial, inglês prioritário.']))
    def make_campaign(self):
        f=self.tabs['campaign']; self.clock=tk.StringVar(value='00:00:00'); ttk.Label(f,textvariable=self.clock,font=('Segoe UI',22,'bold'),foreground=GOLD).pack(anchor='w'); self.buttons(f,[('Iniciar',self.start_timer),('Pausar',self.pause_timer),('Zerar',self.reset_timer),('Abrir guia',lambda:self.open(LINKS['PoE 2 campanha' if json.loads(self.current)[0]=='PoE 2' else 'PoE 1 wiki']))]); self.label(f,'Checklist editável por perfil. Modelo genérico, não é rota exata por patch.'); self.taskframe=ttk.Frame(f); self.taskframe.pack(fill='both',expand=True); self.taskentry=ttk.Entry(f); self.taskentry.pack(fill='x'); self.buttons(f,[('Adicionar etapa',self.add_task),('Excluir concluídas',self.del_tasks)])
    def refresh_campaign(self):
        for w in self.taskframe.winfo_children():w.destroy()
        for i,(txt,done) in enumerate(self.tasks):
            v=tk.BooleanVar(value=done); w=ttk.Checkbutton(self.taskframe,text=txt,variable=v,command=lambda i=i,v=v:self.check(i,v.get())); w.var=v; w.pack(anchor='w',pady=2)
    def check(self,i,v):self.tasks[i][1]=v; self.save()
    def add_task(self):
        t=self.taskentry.get().strip()
        if t:self.tasks.append([t,False]); self.taskentry.delete(0,'end'); self.refresh_campaign(); self.save()
    def del_tasks(self):self.tasks=[t for t in self.tasks if not t[1]];self.refresh_campaign();self.save()
    def start_timer(self):
        if self.timer is None:self.timer=time.monotonic();self.tick()
    def pause_timer(self):
        if self.timer:self.elapsed+=time.monotonic()-self.timer;self.timer=None;self.tick();self.save()
    def reset_timer(self):self.timer=None;self.elapsed=0;self.tick();self.save()
    def tick(self):
        if self._clock_id is not None:self.r.after_cancel(self._clock_id);self._clock_id=None
        sec=int(self.elapsed+(time.monotonic()-self.timer if self.timer else 0));text=f'{sec//3600:02}:{sec//60%60:02}:{sec%60:02}'
        if self.clock.get()!=text:self.clock.set(text)
        if self.timer is not None:self._clock_id=self.r.after(1000,self.tick)
    def make_craft(self):
        f=self.tabs['craft']; self.label(f,'Planejamento manual: use uma única moeda de referência em todos os valores. Nenhum clique ou craft é executado pelo aplicativo.'); r=ttk.Frame(f);r.pack(fill='x'); self.cvars=[]
        for i,(name,default) in enumerate([('Base','0'),('Tentativa','1'),('Chance %','10'),('Trade','0')]):
            ttk.Label(r,text=name).grid(row=0,column=i);v=tk.StringVar(value=default);self.cvars.append(v);ttk.Entry(r,textvariable=v,width=13).grid(row=1,column=i,padx=3)
        self.target=tk.StringVar();self.label(f,'Mod alvo / etapa do craft');ttk.Entry(f,textvariable=self.target).pack(fill='x');self.budget=tk.StringVar(value='0');self.label(f,'Limite de gasto registrado por perfil (0 = sem limite; mesma moeda)');ttk.Entry(f,textvariable=self.budget).pack(fill='x');self.buttons(f,[('Calcular',self.calc),('Registrar falha',lambda:self.record(False)),('Registrar sucesso',lambda:self.record(True)),('Craft of Exile',lambda:self.open(LINKS['Craft of Exile']))]);self.cresult=tk.StringVar();ttk.Label(f,textvariable=self.cresult,wraplength=780).pack(anchor='w');self.craftout=self.text(f,8);self.buttons(f,[('Anoint / Instill',lambda:action('anoint_planner_ui','open_anoint')(self))])
    def calc(self):
        try:
            b,c,p,m=[float(v.get().replace(',','.')) for v in self.cvars]; avg,n,hi=craft(b,c,p/100,m); self.cresult.set(f'Média: {avg:.2f} | 95%: {n} tentativas / {hi:.2f} | '+('Craft mais barato em média' if m>avg else 'Trade menor ou igual' if m>0 else 'Informe preço de compra')+'\nModelo independente, base reutilizável. Não modela pool de mods.')
        except Exception as e:self.cresult.set(str(e))
    def record(self,success):
        try:
            cost=float(self.cvars[1].get().replace(',','.')); craft(0,cost,1)
            budget=float(self.budget.get().replace(',','.')); craft(0,budget,1)
            if budget and sum(r['cost'] for r in self.craftlog)+cost>budget and not messagebox.askyesno('Orçamento','O registro excede o limite configurado. Registrar mesmo assim?'):return
            self.craftlog.append({'target':self.target.get(),'cost':cost,'success':success});self.refresh_craft();self.save()
        except Exception as e:self.cresult.set(str(e))
    def refresh_craft(self):
        x=self.craftlog; self.put(self.craftout,f'Tentativas: {len(x)} | Sucessos: {sum(r["success"] for r in x)} | Gasto: {sum(r["cost"] for r in x):.2f}\n'+ '\n'.join(f'{r["target"]} | {r["cost"]} | '+('OK' if r['success'] else 'Falha') for r in x[-100:]))
    def make_trade(self):
        f=self.tabs['trade'];self.buttons(f,[('Trade oficial',self.open_trade),('Economia poe.ninja',self.open_ninja),('Copiar nome item',lambda:self.copy(item_label(self.get(self.new))))]);self.label(f,'Registro local de preço / negociação. Digite valores consultados no mercado; não é cotação automática.');r=ttk.Frame(f);r.pack(fill='x');self.tentry=ttk.Entry(r);self.tentry.pack(side='left',fill='x',expand=True);ttk.Button(r,text='Salvar registro',command=self.add_trade).pack(side='left');self.tradeout=self.text(f,6);self.logpath=tk.StringVar();r=ttk.Frame(f);r.pack(fill='x');ttk.Entry(r,textvariable=self.logpath).pack(side='left',fill='x',expand=True);ttk.Button(r,text='Client.txt',command=self.choose_log).pack(side='left');ttk.Button(r,text='Ler whispers',command=self.read_log).pack(side='left');self.logtext=self.text(f,5)
    def open_trade(self):
        g,l,_=json.loads(self.current)
        if 'ssf' in l.casefold():self.status.set('SSF: negociação normal indisponível.');return
        self.open(trade_url(g,l))
    def open_ninja(self):
        g,_,_=json.loads(self.current); self.open('https://poe.ninja/poe2/economy' if g=='PoE 2' else 'https://poe.ninja/economy')
    def add_trade(self):
        t=self.tentry.get().strip()
        if t:self.trades.append(time.strftime('%Y-%m-%d %H:%M')+' | '+t);self.tentry.delete(0,'end');self.refresh_trades();self.save()
    def refresh_trades(self):self.put(self.tradeout,'\n'.join(self.trades[-150:]))
    def choose_log(self):
        p=filedialog.askopenfilename(filetypes=[('Logs','*.txt'),('Todos','*.*')]);
        if p:self.set_client_log(p)
    def set_client_log(self,p):
        if self.logwatch:self.pause_log('Monitor pausado; reative para ler o novo log')
        self.logpath.set(str(p));self.save()
    def discover_log(self):
        scope=self.current
        try:paths=platform_support.client_logs(json.loads(scope)[0])
        except (ValueError,OSError) as e:self.status.set(str(e));return
        if not paths:self.status.set('Nenhum Client.txt nos locais conhecidos; selecione manualmente.');return
        w=tk.Toplevel(self.r);w.title('Client.txt — instalações encontradas');w.geometry('780x250');self.label(w,'Selecione o log do jogo correto. Nenhuma leitura ou monitoramento será iniciado automaticamente.')
        box=tk.Listbox(w);box.pack(fill='both',expand=True)
        for p in paths:box.insert('end',str(p))
        box.selection_set(0)
        def choose():
            sel=box.curselection()
            if self.current!=scope:self.status.set('Perfil mudou; detecte novamente.');w.destroy();return
            if sel and paths[sel[0]].is_file():self.set_client_log(paths[sel[0]]);w.destroy()
            elif sel:self.status.set('Log não está mais disponível; detecte novamente.');w.destroy()
        self.buttons(w,[('Usar selecionado',choose),('Cancelar',w.destroy)])
    def read_log(self):
        try:
            with open(self.logpath.get(),'rb') as f:f.seek(max(0,os.path.getsize(self.logpath.get())-524288));raw=f.read().decode('utf-8',errors='replace')
            lines=[l for l in raw.splitlines() if re.search(r'@(?:From|To|De|Para)\b',l,re.I)];self.put(self.logtext,'\n'.join(lines[-30:]) or 'Nenhuma whisper reconhecida nas últimas 512 KiB.');self.save()
        except Exception as e:self.status.set(str(e))
    def make_regex(self):
        f=self.tabs['regex'];self.label(f,'Uma palavra ou trecho literal por linha. A expressão usa OR. Teste no próprio jogo; limites e suporte variam por interface.');self.regin=self.text(f,6);self.regout=self.text(f,4);self.buttons(f,[('Gerar',self.gen_regex),('Copiar',lambda:self.copy(self.get(self.regout))),('FilterBlade',lambda:self.open(LINKS['FilterBlade']))]);self.label(f,'Não envia teclas nem modifica filtros instalados.')
    def gen_regex(self):
        try:self.put(self.regout,regex_build(self.get(self.regin)))
        except Exception as e:self.status.set(str(e))
    def make_notes(self):
        f=self.tabs['notes'];self.label(f,'Notas salvas localmente por jogo, liga e personagem.');self.notes=self.text(f,15);self.buttons(f,[('Salvar',lambda:(self.save(),self.status.set('Notas salvas')))])
    def make_brain(self):
        f=self.tabs['brain']; self.label(f,'Motores opcionais: PoE 1 = pob4agents (pob no PATH); PoE 2 = PoE2Brain (CLI instalada ou uv + pasta abaixo). Inicialize separadamente. Slot exclusivo por perfil. Configure apenas software confiável.');self.brainpath=tk.StringVar();r=ttk.Frame(f);r.pack(fill='x');ttk.Entry(r,textvariable=self.brainpath).pack(side='left',fill='x',expand=True);ttk.Button(r,text='Pasta',command=self.choose_brain).pack(side='left')
        self.buttons(f,[('Status',lambda:self.brain('status')),('DPS / EHP',lambda:self.brain('stats')),('Auditar',lambda:self.brain('audit')),('Comparar item',lambda:self.brain('eval')),('Gemas',lambda:self.brain('supports'))]);self.buttons(f,[('Pesos de mods',lambda:self.brain('weights')),('Guia Windows',lambda:self.open(LINKS['PoE2Brain Windows'])),('Cancelar CLI',self.cancel_brain)])
        self.buttons(f,[('Nós / rodas',lambda:self.brain('nodes')),('Lacunas',lambda:self.brain('gaps')),('Spirit (2)',lambda:self.brain('spirit')),('Runas (2)',lambda:self.brain('runes')),('Regex (1)',lambda:self.brain('regex'))]);self.buttons(f,[('pob4agents',lambda:self.open('https://github.com/exilemoulei/pob4agents')),('Copiar saída',lambda:self.copy(self.get(self.brainout))),('Exportar diagnóstico CLI',self.export_engine_receipt) ]);self.brainout=self.text(f,9);r=ttk.Frame(f);r.pack(fill='x');self.link=tk.StringVar(value='Guia do Exilado');ttk.Combobox(r,textvariable=self.link,values=list(LINKS),state='readonly',width=25).pack(side='left');ttk.Button(r,text='Abrir referência',command=lambda:self.open(LINKS[self.link.get()])).pack(side='left');self.label(f,'Saída real da CLI (JSON quando disponível). PoE 1: Gemas testa um link adicional; Pesos usa modificadores genéricos. Não envia comandos ao jogo.')
    def export_engine_receipt(self):
        receipt=getattr(self,'engine_receipt',None)
        if not receipt:self.status.set('Sem diagnóstico válido desta sessão. Execute uma ação JSON primeiro.');return
        path=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json')])
        if not path:return
        try:
            with open(path,'x',encoding='utf-8') as f:json.dump(receipt,f,indent=2,ensure_ascii=False)
            self.status.set('Diagnóstico exportado; não comprova exatidão sem revisão real.')
        except OSError:self.status.set('Não foi possível criar o arquivo. Escolha um nome novo.')
    def choose_brain(self):
        p=filedialog.askdirectory()
        if p:self.brainpath.set(p);self.save()
    def cancel_brain(self):
        with self.proc_lock:
            self.brain_cancel=True
            if self.brainproc and self.brainproc.poll() is None:self.brainproc.kill()
    def brain(self,action):
        game=json.loads(self.current)[0]; p=Path(self.brainpath.get()); uv=shutil.which('uv'); pob=shutil.which('pob')
        if game=='PoE 2':
            try:prefix=[brain_bridge.discover(p if self.brainpath.get() else None)]
            except (ValueError,OSError):
                if not uv or not self.brainpath.get() or not (p/'pyproject.toml').is_file():self.status.set('Instale a CLI poe2 ou configure uv e a pasta do PoE2Brain');return
                prefix=[uv,'run','--no-sync','poe2']
        else:prefix=[pob]
        if game=='PoE 1' and not pob:self.status.set('Instale e inicialize pob4agents; reinicie o overlay para atualizar PATH.');return
        if (game=='PoE 1' and action in ('spirit','runes')) or (game=='PoE 2' and action=='regex'):self.status.set('Ação não disponível para o jogo selecionado');return
        if self.job:return
        if action!='status' and not self.raw_pob:self.status.set('Reimporte o XML ou código PoB antes de usar o motor.');return
        slot=self.slot.get(); item=self.get(self.new)
        if (action=='eval' or (action=='weights' and game=='PoE 2')) and not slot:self.status.set('Selecione um slot na aba Itens.');return
        if action=='eval' and (not item.strip() or len(item)>12000):self.status.set('Cole um item candidato válido (até 12 mil caracteres).');return
        if not messagebox.askyesno('Motor externo','Executar a CLI do projeto selecionado? Use apenas uma instalação confiável. O motor pode acessar rede e criar arquivos próprios.'):return
        try:self.workers.require()
        except ValueError as e:self.status.set(str(e));return
        self.job=True;self.brain_cancel=False;self.engine_receipt=None;
        if action=='stats':self.engine_metrics_record=None;self.refresh_intel()
        self.put(self.brainout,'Verificando contrato da CLI externa…');self.save(); raw=self.raw_pob; profile=self.current; brain_cwd=p if game=='PoE 2' and self.brainpath.get() and p.is_dir() else None
        def worker():
            try:
                with tempfile.TemporaryDirectory(prefix='wraeclast-') as td:
                    key='wraeclast_'+hashlib.sha256(profile.encode()).hexdigest()[:20]
                    path=Path(td)/'build.xml'; itemfile=Path(td)/'candidate.txt'
                    if action!='status':path.write_text(pob_xml(raw),encoding='utf-8')
                    if action=='eval':itemfile.write_text(item,encoding='utf-8')
                    commands=bi.cli_commands(game,action,path,key,slot,itemfile)
                    env=os.environ.copy()
                    for secret in ('POESESSID','POE_COOKIE','POE_CN_SESSID','POE_CN_COOKIE','POB2_POESESSID','POB2_CN_POESESSID'):
                        env.pop(secret,None)
                    env['POB_LANG']='en'; env['POB_OFFLINE']='1'
                    def run(args,limit=180):
                        with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
                            with self.proc_lock:
                                if self.brain_cancel or self.stop.is_set():raise RuntimeError('Cancelado')
                                self.brainproc=subprocess.Popen(prefix+args,cwd=brain_cwd or td,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                            proc=self.brainproc; deadline=time.monotonic()+limit
                            try:
                                while proc.poll() is None:
                                    if self.brain_cancel or self.stop.is_set():raise RuntimeError('Cancelado')
                                    if time.monotonic()>=deadline:raise RuntimeError('Tempo limite da CLI')
                                    if max(os.fstat(stdout.fileno()).st_size,os.fstat(stderr.fileno()).st_size)>2*1024*1024:raise RuntimeError('Saída da CLI excedeu 2 MiB')
                                    time.sleep(.05)
                                if self.brain_cancel or self.stop.is_set():raise RuntimeError('Cancelado')
                                if max(os.fstat(stdout.fileno()).st_size,os.fstat(stderr.fileno()).st_size)>2*1024*1024:raise RuntimeError('Saída da CLI excedeu 2 MiB')
                                if proc.returncode:raise RuntimeError(f'CLI retornou exit {proc.returncode}; confira a instalação em terminal local.')
                                stdout.seek(0);return stdout.read().decode('utf-8',errors='strict')
                            finally:
                                if proc.poll() is None:proc.kill();proc.wait()
                    checked=engine_contract.preflight(game,commands,lambda args:run(args,20))
                    try:run(['--version'],20);version_ok=True
                    except (RuntimeError,OSError,UnicodeError):version_ok=False
                    output=[];json_outputs=[]
                    for index,args in enumerate(commands):
                        out=run(args)
                        if '--json' in args:
                            engine_contract.decode(out);json_outputs.append(out)
                        output.append(f'Etapa {index+1} • exit 0\n'+out[-50000:])
                    if self.brain_cancel or self.stop.is_set():raise RuntimeError('Cancelado')
                    receipt=engine_contract.receipt(game,action,version_ok,checked,json_outputs) if json_outputs else None
                    metric_record=engine_metrics.record(profile,raw,engine_contract.decode(json_outputs[-1])) if action=='stats' and len(json_outputs)>=2 else None
                    self.hotq.put(('brain_result',(profile,raw,'\n'.join(output),receipt,metric_record)))
            except Exception as e:self.hotq.put(('brain',str(e)))
            finally:
                with self.proc_lock:self.brainproc=None
        try:self.workers.start('CLI',worker)
        except Exception as e:self.job=False;self.status.set(str(e))
    def make_market(self):
        f=self.tabs['market'];self.label(f,'Economia: sincronização opcional pelo Data Hub/backend; importação manual continua disponível. Sem API privada de builds.');self.marketcat=tk.StringVar(value='Currency');self.marketbox=ttk.Combobox(f,textvariable=self.marketcat,state='readonly');self.marketbox.pack(anchor='w');self.marketbox.bind('<<ComboboxSelected>>',lambda e:(self.clear_market(False),self.hcategory_changed()));self.buttons(f,[('Abrir ligas JSON',self.market_leagues_url),('Importar ligas',self.market_leagues_import),('Abrir preços JSON',self.market_url),('Importar preços',self.market_import),('Histórico / favoritos',lambda:open_history(self)),('Atualizar preços',lambda:self.hstart(True))]);self.market_filter=tk.StringVar();ttk.Entry(f,textvariable=self.market_filter).pack(fill='x');self.market_filter.trace_add('write',lambda *_:self.render_market());self.marketout=self.text(f,12);self.marketmsg=tk.StringVar(value='Sem dados importados');ttk.Label(f,textvariable=self.marketmsg,wraplength=750).pack(anchor='w')
    def clear_market(self,reset=True):
        self.market_rows=[];self.market_scope=None;self.marketmsg.set('Sem dados importados');self.put(self.marketout,'')
        if reset:
            g=json.loads(self.current)[0];self.marketbox['values']=economy.CATEGORIES[g];self.marketcat.set('Currency');self.leaguebox['values']=list(dict.fromkeys(['Standard','Hardcore','SSF Standard','SSF Hardcore']+list(self.league_ids.get(g,{}))))
    def market_leagues_url(self):self.open(economy.url(json.loads(self.current)[0]))
    def read_json_file(self):
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json'),('Todos','*.*')]);
        if not p:return None
        path=Path(p)
        if path.stat().st_size>16*1024*1024:raise ValueError('JSON acima de 16 MiB')
        return json.loads(path.read_text(encoding='utf-8-sig'))
    def market_leagues_import(self):
        try:
            obj=self.read_json_file()
            if obj is None:return
            g=json.loads(self.current)[0]
            if not messagebox.askyesno('Confirmar origem','O JSON de ligas foi baixado para '+g+'?'):return
            self.league_ids[g]=economy.leagues(obj);self.clear_market();self.status.set('Ligas disponíveis no seletor; clique Aplicar perfil.')
        except Exception as e:self.status.set(str(e))
    def market_url(self):
        g,l,_=json.loads(self.current);ident=self.league_ids.get(g,{}).get(l,l);self.open(economy.url(g,ident,self.marketcat.get()))
    def market_import(self):
        try:
            obj=self.read_json_file()
            if obj is None:return
            g,l,_=json.loads(self.current);cat=self.marketcat.get()
            if not messagebox.askyesno('Confirmar origem',f'O JSON corresponde a {g} / {l} / {cat}? O arquivo pode não informar a liga.'):return
            unit,rows=economy.prices(obj);self.market_rows=rows;self.market_scope=(g,l,cat,unit);self.marketmsg.set(f'{g} / {l} / {cat} • unidade: {unit} • importado {time.strftime("%d/%m %H:%M")} (data da cotação não confirmada)');self.render_market()
        except Exception as e:self.status.set(str(e))
    def render_market(self):
        if not self.market_scope:return
        q=self.market_filter.get().casefold();rows=[(n,p,v) for n,p,v in self.market_rows if q in str(n).casefold()];self.put(self.marketout,'Nome | Preço (moeda de referência) | Volume\n'+'\n'.join(f'{n} | {p:.5g} | {v if v is not None else "—"}' for n,p,v in rows[:500]))
    def make_diag(self):
        f=self.tabs['diag'];self.label(f,'Ferramentas de recuperação. Não apaga arquivos do jogo nem altera o Windows.');self.buttons(f,[('Diagnóstico',self.show_diag),('Medir recursos',lambda:action('resource_monitor_ui','open_monitor')(self,DATA)),('Backup manual',self.export_backup),('Abrir pasta de dados',self.open_data),('Recuperar perfis',self.recover_db)]);self.buttons(f,[('Frametime CSV',lambda:action('frametime_ui','open_analyzer')(self)),('GPU / VRAM',lambda:action('gpu_monitor_ui','open_gpu')(self))]);self.diagout=self.text(f,12)
    def show_diag(self):self.put(self.diagout,f'Python: {sys.version}\nTk: {tk.TkVersion}\nSistema: {sys.platform} / {platform_support.desktop_info()["session"]}\nDados: {DATA}\nPerfis: {len(self.db["profiles"])}\nuv: {shutil.which("uv") or "não instalado"}\nAtalho de mostrar: {getattr(self,"hotok",False)}\nArmazenamento: {self.storage_warning or "normal"}\nLog: {DATA / "overlay.log"}\nModo: {self.preferences["mode"]} | Gaming: {self.gaming.get()} | Janela segura: {self.safe_window}\nWorkers: {self.workers.snapshot()}\nConsultas da fila: {self._poll_count} | próximo intervalo: {self._poll_delay} ms | ciclos ociosos: {self.queue_adaptive.idle_cycles}\nClient.txt: {"ativo" if self.logwatch else "pausado"} | leituras periódicas: {self._lv_reads}\nGravações nesta sessão: {self.writer.writes if self.writer else 0}\nGravações evitadas: {self.writer.skips if self.writer else 0}\nSubstituições de texto: {self._text_updates}')
    def open_data(self):
        try:
            if not platform_support.open_folder(DATA):self.status.set('Não foi possível abrir a pasta; confira o caminho no diagnóstico.')
        except (OSError,ValueError) as e:self.status.set(str(e))
    def export_backup(self):
        self.save();p=filedialog.asksaveasfilename(defaultextension='.json',initialfile='wraeclast-backup.json')
        if p:
            dest=Path(p)
            if dest.resolve() in (CONFIG.resolve(),CONFIG.with_suffix('.bak').resolve()):raise ValueError('Escolha outro arquivo')
            storage.save(dest,self.db,backup=False);self.status.set('Backup exportado.')
    def recover_db(self):
        if not self.storage_warning:self.status.set('Não há recuperação pendente.');return
        if messagebox.askyesno('Recuperação','Salvar o estado carregado? O arquivo principal anterior será arquivado sem alteração.'):
            storage.recover(CONFIG,self.db);self.storage_warning='';self.writer=storage.ProfileWriter(CONFIG,self.db,storage.file_signature(CONFIG));self.save();self.show_diag()
    def callback_error(self,typ,value,tb):
        logging.error('Erro de interface: %s', ''.join(traceback.format_exception(typ,value,tb)));self.status.set('Erro: '+str(value)+' | veja Diagnóstico')
    def autosave(self):
        self._autosave_id=None;self.save();self.schedule_autosave()
    def toggle(self):
        if self.r.state() in ('withdrawn','iconic'):self.r.deiconify();self.r.lift()
        elif os.name=='nt' and getattr(self,'hotok',False):self.r.withdraw()
        else:self.r.iconify()
    def hotkeys(self):
        import ctypes as C
        from ctypes import wintypes as W
        u=C.windll.user32; regs=[]
        for i,vk in enumerate([0x78,0x79,0x7A,0x7B,0x77,0x76],1):
            if u.RegisterHotKey(None,i,0x4003,vk):regs.append(i)
        self.hotq.put(('hotstatus',regs)); msg=W.MSG()
        try:
            while not self.stop.is_set():
                while u.PeekMessageW(C.byref(msg),None,0x0312,0x0312,1):self.hotq.put(('hot',int(msg.wParam)))
                # QS_HOTKEY; wait for an actual message instead of 33 polling wakeups/s.
                # A bounded timeout observes the stop Event even with no messages.
                result=u.MsgWaitForMultipleObjects(0,None,False,500,0x0080)
                if result==-1 or result==0xFFFFFFFF:self.stop.wait(.1)
        finally:
            for i in regs:u.UnregisterHotKey(None,i)
    def poll(self):
        self._poll_id=None;self._poll_count+=1;handled=False;was_active=self.queue_active()
        try:
            for _ in range(64):
                k,v=self.hotq.get_nowait();handled=True
                if k=='hot':{1:self.toggle,2:lambda:hot_item(self),3:lambda:self.go('campaign'),4:lambda:self.go('craft'),5:self.qhot,6:self.open_wheel}[v]()
                elif k=='brain':self.job=False;self.engine_receipt=None;self.put(self.brainout,v[:60000]);self.status.set('CLI interrompida ou incompatível; confira a saída')
                elif k=='brain_result':
                    self.job=False
                    if v[0]==self.current and v[1]==self.raw_pob:
                        self.engine_receipt=v[3];self.put(self.brainout,v[2][:60000]);self.status.set('CLI finalizada; contrato/JSON não comprovam exatidão das métricas')
                        if v[4] is not None:self.engine_metrics_record=v[4];self.refresh_intel()
                    else:self.engine_receipt=None;self.status.set('Build mudou durante execução; resultado descartado')
                elif k=='hub':self.hdone(v)
                elif k=='hubsearch':
                    if v[0]==self.current and v[1]==self.hgeneration and v[2]==self.hkind.get() and v[3]==self.hquery.get().strip():self.put(self.hout,v[4])
                elif k=='account':self.account_done(v)
                elif k=='hotstatus':self.hotok=1 in v;self.status.set(f'Atalhos registrados: {len(v)}/6. Se houver conflito, use os botões.')
        except queue.Empty:pass
        finally:
            if not self.stop.is_set():
                self.queue_adaptive.observe(gaming=self.gaming.get(),active=was_active or self.queue_active(),handled=handled);self.schedule_poll()
    def close(self):
        if self.splits.rows and not messagebox.askyesno('Splits','Os splits em memória serão descartados. Exporte antes se necessário. Fechar?'):return
        if self.job and not messagebox.askyesno('Motor externo','Cancelar operação e fechar?'):return
        if not self.save() and not messagebox.askyesno('Salvar','Os dados não foram salvos. Fechar mesmo assim?'):return
        if self.job:self.cancel_brain()
        close_web(self);self.stop.set();self.r.destroy()
if __name__=='__main__':
    try: root=tk.Tk()
    except Exception:logging.exception('Falha ao iniciar Tk');raise
    try: lock=storage.Instance(DATA/'instance.lock')
    except RuntimeError as e:messagebox.showerror('Wraeclast Overlay',str(e));root.destroy();sys.exit(1)
    app=None
    try:
        app=App(root,safe_window="--safe-window" in sys.argv)
        if "--overlay-web" in sys.argv:open_web(app)
        elif "--overlay" in sys.argv:open_compact(app)
        root.mainloop()
    except Exception:logging.exception('Falha de inicialização');raise
    finally:
        if app is not None:close_web(app)
        lock.close()
