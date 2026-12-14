"""Fixture-only mixed recipe UI: price lookup, async calculation, stale inputs."""
import os,tempfile,time,tkinter as tk
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    from craft_pool_ui import open_pool
    from test_craft_intelligence import RAW
    from test_craft_pool import mod
    import datahub as dh
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope();stamp=time.time()-10
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
    m={'a':mod('prefix','life',100),'b':mod('suffix','res',100),'c':mod('prefix','mana',100,level=50),'d':mod('suffix','speed',100,level=5)}
    for k,v in [('bases',b),('mods',m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    app.market_history.record(game,league,'fixture','fixture-source',[dict(name=n,category='Currency',unit='Chaos',price=p,fetched=stamp) for n,p in [('Exalted Orb',3),('Orb of Annulment',2),('Chaos Orb',4)]])
    app.put(app.lootraw,RAW);open_pool(app);root.update()
    w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))
    click(w,'Reconhecer afixos');next(c for c in children(w) if isinstance(c,ttk.Checkbutton) and 'Confirmei item comum' in c.cget('text')).invoke();click(w,'Calcular pool')
    tree=next(c for c in children(w) if isinstance(c,ttk.Treeview));tree.selection_set('c');click(w,'Receitas mistas')
    r=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel) and 'Receitas condicionais' in c.title());entries=[c for c in children(r) if isinstance(c,ttk.Entry)]
    assert entries[0].get()=='c';entries[1].insert(0,'b');entries[2].insert(0,'a');entries[7].insert(0,'5');click(r,'Preencher preços recentes');assert entries[3].get()=='3.0';assert entries[6].get()=='Chaos'
    next(c for c in children(r) if isinstance(c,ttk.Checkbutton) and 'Confirmo remoção' in c.cget('text')).invoke();click(r,'Comparar receitas');out=[c for c in children(r) if isinstance(c,tk.Text)][-1]
    deadline=time.monotonic()+12
    while 'Chance condicional:' not in out.get('1.0','end') and time.monotonic()<deadline:root.update();time.sleep(.02)
    text=out.get('1.0','end');assert 'Chance condicional: 16.6667%' in text,text;assert 'Risco de perder protegido: 50.0000%' in text,text;assert 'Cotações do histórico: fixture-source' in text,text
    next(c for c in children(r) if isinstance(c,ttk.Checkbutton) and 'Busca adaptativa' in c.cget('text')).invoke();entries[7].delete(0,'end');entries[7].insert(0,'8');click(r,'Comparar receitas')
    deadline=time.monotonic()+12
    while 'Próxima ação:' not in out.get('1.0','end') and time.monotonic()<deadline:root.update();time.sleep(.02)
    text=out.get('1.0','end');assert 'Próxima ação: Exalted Orb' in text,text;assert 'Chance condicional: 29.1667%' in text,text;assert 'Política condicional:' in text,text
    entries[7].delete(0,'end');root.update();assert not out.get('1.0','end').strip()
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: receitas fixas/adaptativas, preços, orçamento e invalidação OK (fixtures)')
