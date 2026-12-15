"""External compact companion; uses the existing App, never controls gameplay."""
import importlib.util,json,subprocess,sys,threading,time,logging
import window_safety
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
import web_profile
import overlay_item
import engine_metrics
from offer_session import session
from deferred_ui import action
open_target=action("craft_target_ui","open_target")
open_loadout=action("leveling_loadout_ui","open_loadout")
from build_roulette_ui import open_roulette
from overlay_web_host import encode_snapshot

HOME=Path(__file__).resolve().parent

def context(app):
    return app.current,app.raw_pob,app.lv.get()

def snapshot(app):
    if not app.raw_pob:return None
    game,league,_=json.loads(app.current)
    return web_profile.summary(app.raw_pob,game,league,int(app.lv.get()))

def summary_text(doc):
    if doc is None:return 'Nenhum PoB ativo. Importe sua build ou gire a roleta.'
    lines=[f"{doc['game']} / {doc['league']}",f"{doc['class']} / {doc['asc']} · nível informado {doc['level']}",f"Patch da árvore: {doc['patch'] or 'desconhecido'}",'Métricas salvas (não recalculadas):']
    lines.extend(f'{k}: {v:,.2f}' for k,v in doc['saved_stats'].items())
    for key,label in [('next_gear','Próximos equipamentos'),('next_gems','Próximas gemas')]:
        lines+=['',label];values=doc[key]
        lines.extend(['Não informado no PoB'] if values is None else [f"{v['slot']}: {v['label']}" if isinstance(v,dict) else v for v in values] or ['Nenhuma entrada'])
    return '\n'.join(lines)

def close_web(app):
    p=getattr(app,'compact_web_proc',None)
    app.compact_web_proc=None
    if p is not None and p.poll() is None:
        try:p.terminate()
        except OSError:pass
        def reap():
            try:p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:p.kill();p.wait(timeout=3)
                except (OSError,subprocess.TimeoutExpired):pass
        threading.Thread(target=reap,daemon=True).start()

def open_web(app):
    if getattr(app,'safe_window',False):
        app.status.set('Janela segura: renderizador Web desativado nesta sessão.');return open_compact(app)
    if importlib.util.find_spec('webview') is None:
        app.status.set('WebView opcional ausente; usando overlay nativo. Consulte a documentação.')
        return open_compact(app)
    try:
        key=context(app);data=encode_snapshot(snapshot(app))
        if getattr(app,'compact_web_proc',None) is not None and app.compact_web_proc.poll() is None:
            app.status.set('Overlay Web já aberto. Feche a janela antes de abrir novamente.');return
        p=subprocess.Popen([sys.executable,'-B',str(HOME/'overlay_web_host.py')],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**({'creationflags':subprocess.CREATE_NO_WINDOW} if sys.platform=='win32' else {}))
        app.compact_web_proc=p
        def send():
            try:p.stdin.write(data);p.stdin.close()
            except (OSError,ValueError):pass
        threading.Thread(target=send,daemon=True).start()
        def poll():
            if getattr(app,'compact_web_proc',None) is not p:return
            if app.stop.is_set() or context(app)!=key:
                close_web(app);app.status.set('Overlay Web encerrado: contexto mudou. Abra novamente.');return
            code=p.poll()
            if code is not None:
                app.compact_web_proc=None
                if code:app.status.set('Renderizador Web indisponível; use overlay nativo ou revise GTK/WebView2.');open_compact(app)
                return
            app.r.after(1000,poll)
        app.r.after(1000,poll)
        app.status.set('Overlay Web: resumo somente leitura, sem servidor ou integração com o processo do jogo.')
    except (OSError,ValueError,RuntimeError) as e:app.status.set('Overlay Web: '+str(e));open_compact(app)

def open_compact(app):
    old=getattr(app,'compact_window',None)
    if old is not None and old.winfo_exists():old.deiconify();old.lift();return old
    w=tk.Toplevel(app.r);app.compact_window=w;w.title('Wraeclast | Overlay de consulta');w.geometry('460x555');w.minsize(350,360);safe=getattr(app,'safe_window',False);w.attributes('-topmost',window_safety.effective_pin(True,safe));w.window_trace=window_safety.attach(w,'compact')
    head=ttk.Frame(w,padding=6);head.pack(fill='x');ttk.Label(head,text='WRAECLAST / OVERLAY').pack(side='left')
    pin=tk.BooleanVar(master=w,value=not safe)
    def set_pin():
        requested=window_safety.effective_pin(pin.get(),safe);w.attributes('-topmost',requested);logging.info('Janela compact: fixação solicitada=%s',requested)
    ttk.Checkbutton(head,text='Fixar',variable=pin,command=set_pin,state='disabled' if safe else 'normal').pack(side='right')
    ttk.Label(w,text='Janela externa • atualiza o perfil ativo • sem comandos ao jogo',wraplength=400,padding=6).pack(fill='x')
    nb=ttk.Notebook(w);nb.pack(fill='both',expand=True,padx=6)
    def pane(title):
        frame=ttk.Frame(nb,padding=4);nb.add(frame,text=title)
        body=tk.Text(frame,wrap='word',bg='#20252d',fg='#e6e0d6',height=10,relief='flat');bar=ttk.Scrollbar(frame,command=body.yview);body.configure(yscrollcommand=bar.set,state='disabled');bar.pack(side='right',fill='y');body.pack(fill='both',expand=True)
        return frame,body
    buildtab,body=pane('Build / Leveling');itemtab,itembody=pane('Preço / Item')
    w.summary_widget=body;w.item_widget=itembody
    def write(widget,text):
        widget.configure(state='normal');widget.delete('1.0','end');widget.insert('1.0',text);widget.configure(state='disabled')
    last=[None];last_scope=[app.current];check=[None];price_state=[None];metric_key=[None]
    def reset_item(text='Copie um item no jogo manualmente e clique em Ler item copiado. Sem leitura automática do clipboard.'):
        check[0]=None;price_state[0]=None;write(itembody,text)
    reset_item()
    def current_item():
        r=check[0]
        if r is None or r.profile!=app.current:raise ValueError('Sem item deste perfil. Leia o clipboard novamente.')
        return r
    def inspect_raw(raw):
        reset_item();last_scope[0]=app.current
        try:
            game,league=app.qscope();ss=session(app);r=overlay_item.inspect(ss,app.current,game,league,raw)
            check[0]=r;price_state[0]=overlay_item.price_valid(r,ss,app.current,game,league)
            write(itembody,overlay_item.report(r,price_state[0]))
        except (ValueError,TypeError,tk.TclError) as exc:reset_item('Item indisponível: '+str(exc))
        nb.select(itemtab)
    def read_item():
        try:raw=w.clipboard_get()
        except tk.TclError:reset_item('Clipboard vazio ou indisponível.');nb.select(itemtab);return
        inspect_raw(raw)
    w.read_item=read_item
    def recheck():
        try:inspect_raw(current_item().raw)
        except ValueError as exc:reset_item(str(exc));nb.select(itemtab)
    def loot():
        try:
            r=current_item();prior=app.get(app.lootraw).strip()
            if prior and prior!=r.raw.strip() and not messagebox.askyesno('Loot Inspector','Substituir somente o texto temporário do Loot Inspector?',parent=w):return
            if r.profile!=app.current:raise ValueError('Perfil mudou. Leia novamente.')
            app.put(app.lootraw,r.raw);app.go('qol');app.qnb.select(app.qtabs['loot']);app.qinspect()
        except ValueError as exc:reset_item(str(exc));nb.select(itemtab)
    def refresh(force=False):
        key=context(app)
        # Metrics are checked only when their record or validity changes, not by reparsing XML each tick.
        record=getattr(app,'engine_metrics_record',None)
        age=time.time()-record['at'] if record else -1
        mk=(id(record),0<=age<=3600) if record else None
        if force or key!=last[0] or mk!=metric_key[0]:
            try:
                text=summary_text(snapshot(app))
                values=engine_metrics.current(record,app.current,app.raw_pob) if mk and mk[1] else None
                if values:text+='\n\nMétricas CLI desta sessão (não certificadas):\n'+'\n'.join(f'{k}: {v:,.2f}' for k,v in values.items())
                if app.raw_pob and app.db['profiles'].get(app.current,{}).get('experimental_origin'):text+='\n\nOrigem experimental: requer validação.'
            except Exception:text='Resumo indisponível. Confira o PoB e o nível informado.'
            write(body,text);last[0]=key;metric_key[0]=mk
        if app.current!=last_scope[0]:reset_item('Perfil mudou. Leia novamente o item copiado.');last_scope[0]=app.current
        r=check[0]
        if r is not None:
            game,league=app.qscope();valid=overlay_item.price_valid(r,session(app),app.current,game,league)
            if valid!=price_state[0]:price_state[0]=valid;write(itembody,overlay_item.report(r,valid))
    timer=[None]
    def tick():
        timer[0]=None
        if not w.winfo_exists() or app.stop.is_set():return
        if w.state()=='normal':refresh()
        timer[0]=w.after(1000 if w.state()=='normal' else app.policy.idle_tick,tick)
    def cleanup(event):
        if event.widget is w and timer[0] is not None:
            w.after_cancel(timer[0]);timer[0]=None
    w.bind('<Destroy>',cleanup,add='+')
    w.bind('<Map>',lambda e:refresh(True) if e.widget is w else None,add='+')
    app.buttons(w,[('Roleta',lambda:open_roulette(app)),('Build',lambda:app.go('intel')),('Leveling',lambda:app.go('leveling')),('Equip. por nível',lambda:open_loadout(app))])
    app.buttons(w,[('Ler item copiado',read_item),('Reavaliar',recheck),('Loot Inspector',loot)])
    app.buttons(w,[('Craft por objetivo',lambda:open_target(app)),('Craft',lambda:app.go('craft')),('Mercado',lambda:app.go('market'))])
    open_mechanics_market=action("mechanics_market_ui","open_mechanics_market")
    open_unified=action("unified_advisor_ui","open_unified")
    open_batch_maps=action("endgame_ui","open_batch_maps")
    app.buttons(w,[('Recompensas',lambda:open_mechanics_market(app)),('Advisor',lambda:open_unified(app)),('Mapas em lote',lambda:open_batch_maps(app))])
    app.buttons(w,[('Web HTML',lambda:open_web(app)),('Atualizar',lambda:refresh(True)),('Fechar',w.destroy)])
    w.bind('<Escape>',lambda e:w.destroy());w.bind('<Control-Shift-F10>',lambda e:(read_item(),'break')[1]);refresh(True);timer[0]=w.after(1000,tick)
    return w

def hot_item(app):
    """Reuse an existing explicit clipboard shortcut; no additional global registration."""
    w=getattr(app,'compact_window',None)
    if w is not None and w.winfo_exists() and w.state()=='normal':return w.read_item()
    return app.clip_item()

def add_compact(app):
    for tab in ('home','companion'):
        app.buttons(app.tabs[tab],[('Overlay compacto',lambda:open_compact(app)),('Overlay Web',lambda:open_web(app))])
    app.r.bind('<Control-Shift-F6>',lambda e:(open_compact(app),'break')[1])
