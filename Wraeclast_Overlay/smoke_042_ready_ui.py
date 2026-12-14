"""Authorized static offers -> ready-item proposal -> explicit price -> solver."""
import os,tempfile,time,tkinter as tk,logging,json
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
from test_craft_candidate_import import CandidateImport
from test_leveling_loadout import XML
from offer_session import session
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from craft_target_ui import open_target
    import datahub as dh
    root=tk.Tk();app=App(root);root.update();app.import_raw(XML);root.update();game,league=app.qscope();f=CandidateImport();f.setUp();stamp=time.time()-1
    for k,v in [('bases',f.b),('mods',f.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    f.doc.update(game=game,league=league,observed_at=stamp);p=Path(d)/'offers.json';p.write_text(json.dumps(f.doc));session(app).import_snapshot(app.current,game,league,p,True)
    w=open_target(app);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    texts=[c for c in children(w) if isinstance(c,tk.Text)];texts[1].insert('1.0','life;1')
    entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    def setentry(i,v):entries[i].delete(0,'end');entries[i].insert(0,v)
    setentry(1,'Ring');setentry(3,'1');setentry(6,'5');setentry(7,'Divine');setentry(8,'1')
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();root.update()
    def wait(s):
        end=time.monotonic()+10
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if s in app.get(texts[-1]):return
        raise AssertionError(app.get(texts[-1]))
    click('Propor candidatos');wait('B;70;a,b;1')
    with patch('craft_target_ui.messagebox.askyesno',return_value=True):click('Aplicar candidatos')
    click('Buscar compra pronta');wait('COMPRA PRONTA — candidatos')
    assert '1 candidatos' in app.get(texts[-1])
    with patch('craft_target_ui.messagebox.askyesno',return_value=True):click('Aplicar menor anúncio')
    click('Planejar craft');wait('anúncio individual confirmado');assert 'Chance 100.000%' in app.get(texts[-1]);assert app.raw_pob==XML
    session(app).clear_import(app.current,game,league);click('Planejar craft');assert any('Coleta' in c.cget('text') or 'coleta' in c.cget('text') for c in children(w) if isinstance(c,ttk.Label))
    app.stop.set();root.destroy();logging.shutdown()
print('Ready offer UI: search, apply, comparison and expiration guard OK')
