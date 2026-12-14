"""Synthetic UI test in isolated profile; no live market request."""
import os,tempfile,time,json,tkinter as tk
from tkinter import ttk
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    from market_history_ui import open_history
    root=tk.Tk();app=App(root);root.update();g,l,_=json.loads(app.current);now=time.time()-10
    rows=[dict(name=n,price=p,unit='chaos',category='Currency',fetched=now) for n,p in [('Chaos Orb',1),('Divine Orb',200)]]
    # Exercise existing Data Hub pipeline, using a fake backend (no network).
    import datahub as dh
    backend='https://example.test';app.db['datahub']={'auto':False,'backend':backend};app.hbackend.set(backend)
    def fake_get(url,kind,ttl,headers=None):
        if kind=='leagues':data=[{'id':'fixture','name':l}]
        elif kind=='prices':data={'core':{'primary':'chaos'},'items':[{'id':'c','name':'Chaos Orb'},{'id':'d','name':'Divine Orb'}],'lines':[{'id':'c','primaryValue':1},{'id':'d','primaryValue':200}]}
        else:return None,'fixture sem catálogo'
        return {'data':data,'fetched':now},'fixture'
    app.hcache.get=fake_get
    os.environ.pop('WRAECLAST_OFFLINE');app.hstart()
    deadline=time.monotonic()+5
    while app.hbusy and time.monotonic()<deadline:root.update();time.sleep(.02)
    os.environ['WRAECLAST_OFFLINE']='1'
    assert not app.hbusy and len(app.market_history.latest(g,l))==2
    assert 'Histórico: 2 novos registros' in app.get(app.hsummary),app.get(app.hsummary)
    def widgets(w):
        for c in w.winfo_children():yield c;yield from widgets(c)
    next(x for x in widgets(app.tabs['market']) if isinstance(x,ttk.Button) and x.cget('text')=='Histórico / favoritos').invoke();root.update()
    w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel) and 'Smart Economy' in x.title());tree=next(x for x in widgets(w) if isinstance(x,ttk.Treeview));out=next(x for x in widgets(w) if isinstance(x,tk.Text));ids=tree.get_children();assert len(ids)==2
    def click(n):next(x for x in widgets(w) if isinstance(x,ttk.Button) and x.cget('text')==n).invoke();root.update()
    tree.selection_set(ids);click('Converter 2 linhas');assert '200 Chaos Orb' in out.get('1.0','end'),out.get('1.0','end')
    tree.selection_set(ids[0]);click('Histórico');assert 'Chaos Orb' in out.get('1.0','end');click('Salvar alerta/favorito');assert len(app.market_history.latest(g,l,watch_only=True))==1
    tree.selection_set(ids[0]);click('Remover');assert not app.market_history.latest(g,l,watch_only=True)
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: 18 abas, histórico, conversão e favoritos OK (dados sintéticos)')
