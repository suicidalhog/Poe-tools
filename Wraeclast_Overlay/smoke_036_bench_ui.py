"""PoE1 terminal bench goal panel, offline synthetic recipe."""
import os,tempfile,time,tkinter as tk,logging
from tkinter import ttk
from test_craft_bench import Bench
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import datahub as dh
    from craft_target_ui import open_target
    root=tk.Tk();app=App(root);root.update();app.game.set('PoE 1');app.switch();root.update()
    fixture=Bench();fixture.setUp();stamp=time.time()-10
    for k,v in [('bases',fixture.b),('mods',fixture.m)]:
        url=dh.catalog('PoE 1')[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    open_target(app);root.update();w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Craft por objetivo'))
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    texts=[c for c in children(w) if isinstance(c,tk.Text)]
    texts[1].insert('1.0','target;10');texts[2].insert('1.0','B;70;a;1;bench;bench;2')
    entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    for i,v in [(5,'5'),(6,'Chaos'),(7,'1')]:entries[i].delete(0,'end');entries[i].insert(0,v)
    for c in children(w):
        if isinstance(c,ttk.Checkbutton):c.invoke()
    next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')=='Planejar craft').invoke()
    end=time.monotonic()+10
    while time.monotonic()<end:
        root.update();time.sleep(.03)
        if 'Chance 100.000%' in app.get(texts[-1]):break
    assert 'Chance 100.000%' in app.get(texts[-1]),app.get(texts[-1])
    assert 'Bancada' in app.get(texts[-1]),app.get(texts[-1])
    app.stop.set();root.destroy();logging.shutdown()
print('PoE1 terminal bench goal UI OK')
