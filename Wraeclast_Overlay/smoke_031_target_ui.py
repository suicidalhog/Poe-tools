"""Offline target craft from a roulette-selected PoB; static bases and adaptive policy."""
import os,tempfile,time,tkinter as tk,logging,json
from tkinter import ttk
from test_leveling_loadout import XML
from test_craft_target import TargetTests
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import datahub as dh,build_roulette as br,build_roulette_ui as ru
    root=tk.Tk();app=App(root);root.update();app.import_raw(XML);app.save()
    old=app.current;game,league,_=json.loads(old);ru.activate(app,old,br.candidates(app.db['profiles'],game,league)[0]);root.update()
    fixture=TargetTests();fixture.setUp();stamp=time.time()-10
    for k,v in [('bases',fixture.b),('mods',fixture.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Craft por objetivo PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Craft por objetivo'))
    texts=[c for c in children(w) if isinstance(c,tk.Text)];assert 'Endgame Wand' in app.get(texts[0]);texts[1].insert('1.0','x;1\ny;1');texts[2].insert('1.0','B;70;a;2\nB;40;a;1')
    def wait(msg):
        end=time.monotonic()+6
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if msg in app.get(texts[-1]):return
        raise AssertionError(app.get(texts[-1]))
    click(w,'Buscar bases compatíveis');wait('ilvl >= 1')
    entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    # Search, class, ilvl, add, remove, [replace], budget, unit, horizon, trade
    def setentry(i,value):entries[i].delete(0,'end');entries[i].insert(0,value)
    setentry(3,'1');idx=6 if game=='PoE 2' else 5;setentry(idx,'4');setentry(idx+1,'Chaos');setentry(idx+2,'2');setentry(idx+3,'20')
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke()
    click(w,'Planejar craft');wait('Compra pronta informada');assert 'Pareto' in app.get(texts[-1]);assert app.raw_pob==XML
    app.raw_pob='';deadline=time.monotonic()+1.5
    while app.get(texts[-1]).strip() and time.monotonic()<deadline:
        root.update();time.sleep(.02)
    assert not app.get(texts[-1]).strip();app.raw_pob=XML
    app.stop.set();root.destroy();logging.shutdown()
print('Goal craft UI OK: roulette, static discovery, policy, trade comparison, stale build guard')
