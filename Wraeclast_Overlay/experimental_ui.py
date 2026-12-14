import json, tkinter as tk, threading, queue, time
from tkinter import ttk, filedialog
import experimental_builds as eb
import mechanics_scenarios as ms
import datahub as dh


def open_experimental(app):
    w=tk.Toplevel(app.r);w.title('Build Lab / feed autorizado');w.geometry('820x650');f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    scope=app.current;game,league,_=json.loads(scope);app.label(f,f'{game} / {league} • propostas experimentais; sem DPS/EHP calculado ou garantia de compatibilidade. Fonte autorizada obrigatória.')
    patch=tk.StringVar();url=tk.StringVar();links=tk.StringVar(value='2');confirmed=tk.BooleanVar()
    for label,var in [('Patch exato',patch),('URL do feed autorizado (opcional)',url),('Número de suportes',links)]:
        app.label(f,label);ttk.Entry(f,textvariable=var).pack(fill='x')
    ttk.Checkbutton(f,text='Confirmei autorização e escopo da fonte',variable=confirmed).pack(anchor='w')
    raw=app.text(f,9);out=app.text(f,11);cache=getattr(app,'_build_feed_cache',None)
    if cache is None:cache=app._build_feed_cache=dh.Cache(app.hcache.folder.parent/'build-feed-cache')
    pending=[False];session=[]
    def guard():
        if app.current!=scope:raise ValueError('Perfil mudou; reabra')
    def load():
        p=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json')])
        if p:app.put(raw,json.dumps(eb.read_feed(p),ensure_ascii=False,indent=2))
    def gen():
        guard();return json.dumps(eb.generate(json.loads(app.get(raw)),game,league,patch.get(),int(links.get())),ensure_ascii=False,indent=2)
    def render(rows):
        return '\n'.join(f"{x['name']} | {x['snapshot']['class']}/{x['snapshot']['asc']} | {x['source']} | métricas salvas: {x['snapshot']['stats']}" for x in rows)
    def imported():
        guard()
        if not confirmed.get():raise ValueError('Confirme autorização')
        session.clear();session.extend(eb.import_feed(json.loads(app.get(raw)),game,league,patch.get()));return render(session)
    def safe(fn):
        try:app.put(out,fn())
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def sync():
        try:guard()
        except ValueError as e:app.put(out,str(e));return
        if pending[0]:return
        try:app.workers.require()
        except ValueError as e:app.put(out,str(e));return
        args=(url.get(),cache,game,league,patch.get(),confirmed.get());q=queue.Queue();pending[0]=True;session.clear()
        def worker():
            try:r,s=eb.sync_feed(*args);q.put((r,s+'\n'+render(r)))
            except Exception as e:q.put(([], 'Não concluído: '+str(e)))
        def poll():
            if not w.winfo_exists():return
            try:v=q.get_nowait()
            except queue.Empty:w.after(100,poll);return
            pending[0]=False
            if app.current==scope and patch.get()==args[4]:session.extend(v[0]);app.put(out,v[1])
        try:app.workers.start('Feed de builds',worker)
        except Exception as e:pending[0]=False;app.put(out,str(e));return
        w.after(100,poll)
    def store():
        guard()
        if not session or any(r['patch']!=patch.get() for r in session) or not confirmed.get():raise ValueError('Valide um feed autorizado neste patch primeiro')
        if any(time.time()-r['fetched']>86400 for r in session):raise ValueError('Feed expirado')
        profiles=app.db['profiles'];new=eb.library_additions(profiles,session,game,league);profiles.update(new)
        if not app.save():
            for k in new:profiles.pop(k,None)
            raise ValueError('Falha ao salvar; novas entradas revertidas')
        return f'{len(new)} perfis novos; custos ainda desconhecidos. Selecione pelo nome do perfil.'
    app.buttons(f,[('Abrir JSON',lambda:safe(lambda:(load() or 'Arquivo carregado'))),('Gerar hipóteses',lambda:safe(gen)),('Validar feed local',lambda:safe(imported)),('Sincronizar feed',sync),('Salvar biblioteca',lambda:safe(store))])
    return w


def open_mechanics(app):
    w=tk.Toplevel(app.r);w.title('Mechanics Lab — opções observadas');w.geometry('760x520');f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    app.label(f,'Opções imediatas: nome | grupo exclusivo (opcional) | pontos | taxa | valor bruto. Mesma moeda; não simula regras específicas, rerolls ou defer.')
    p=tk.StringVar(value='10');m=tk.StringVar(value='10');ok=tk.BooleanVar();r=ttk.Frame(f);r.pack(fill='x')
    for name,var in [('Pontos',p),('Currency',m)]:ttk.Label(r,text=name).pack(side='left');ttk.Entry(r,textvariable=var,width=10).pack(side='left')
    ttk.Checkbutton(f,text='Confirmei valores, disponibilidade e grupos de exclusão',variable=ok).pack(anchor='w');raw=app.text(f,8);out=app.text(f,8)
    def run():
        try:
            if not ok.get():raise ValueError('Confirme condições')
            rows=[dict(zip(('name','group','points','fee','value'),line.split('|'),strict=True)) for line in app.get(raw).splitlines() if line.strip()];app.put(out,json.dumps(ms.plan(rows,p.get(),m.get()),ensure_ascii=False,indent=2))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    app.buttons(f,[('Planejar',run)]);return w
