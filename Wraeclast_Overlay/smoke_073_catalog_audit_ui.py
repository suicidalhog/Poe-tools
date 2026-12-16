"""Native smoke: actual cached fixture, strict block and separate asynchronous audit."""
import logging,os,tempfile,time,tkinter as tk
from tkinter import ttk

with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from craft_pool_ui import open_pool
    from test_craft_pool import mod
    from test_craft_intelligence import RAW
    import datahub as dh,json
    root=tk.Tk();app=App(root);root.update()
    b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
    m={'a':mod('prefix','life',100),'b':mod('suffix','res',200),'c':mod('prefix','mana',300,level=50),'d':mod('suffix','speed',100)}
    del m['c']['is_essence_only']
    for k,v in [('bases',b),('mods',m)]:
        url=dh.catalog(app.qscope()[0])[k];app.hcache.write(url,{'url':url,'kind':k,'checked':time.time(),'fetched':time.time(),'data':v})
    app.put(app.lootraw,RAW);open_pool(app);root.update()
    w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))
    def ws(w):
        for child in w.winfo_children():yield child;yield from ws(child)
    def click(name):
        next(x for x in ws(w) if isinstance(x,ttk.Button) and x.cget('text')==name).invoke();root.update()
    entries=[x for x in ws(w) if isinstance(x,ttk.Entry) and not isinstance(x,ttk.Combobox)]
    entries[2].insert(0,'a;b')
    next(x for x in ws(w) if isinstance(x,ttk.Checkbutton) and 'Confirmei item comum' in x.cget('text')).invoke()
    click('Calcular pool')
    assert any('Flag essence ausente' in x.cget('text') for x in ws(w) if isinstance(x,ttk.Label))
    tree=next(x for x in ws(w) if isinstance(x,ttk.Treeview));assert not tree.get_children()
    click('Auditar catálogo')
    def popup():
        return next((x for x in ws(w) if isinstance(x,tk.Toplevel) and 'Auditoria do pool' in x.title()),None)
    deadline=time.monotonic()+10
    while popup() is None and time.monotonic()<deadline:
        root.update();time.sleep(.02)
    p=popup();assert p is not None,'Auditoria não exibida'
    report=json.loads(next(x for x in ws(p) if isinstance(x,tk.Text)).get('1.0','end'))
    assert report['status']=='blocked' and report['unknown_essence']==1 and report['known_eligible']==1,report
    assert report['unknown_samples'][0]['id']=='c' and not tree.get_children()
    p.destroy();w.destroy();app.stop.set();root.destroy();logging.shutdown()
print('Catalog audit UI: strict blocked pool and read-only asynchronous report passed')
