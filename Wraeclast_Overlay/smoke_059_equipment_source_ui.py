"""Versioned pair selection -> Data Hub + craft objectives, with patch/context guards."""
import os,tempfile,tkinter as tk,json,logging,time
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from test_craft_item_generation import reference
from test_craft_target import TargetTests
import equipment_source as es, build_variants as bv
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();raw=reference();app.import_raw(raw);root.update();game,league,_=json.loads(app.current)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def wait(fn):
        end=time.monotonic()+8
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if fn():return
        raise AssertionError('Timed out')
    t=TargetTests();t.setUp();data={'bases':t.b,'mods':t.m};p=Path(d)/'pair.zip';wrong=Path(d)/'wrong.zip';es.create(p,game,bv.inspect(raw)['patch'],'a'*40,data,'local-declared',True);es.create(wrong,game,'99_99','b'*40,data,'local-declared',True)
    def select(p):
        with patch('progress_ui.filedialog.askopenfilename',return_value=str(p)),patch('progress_ui.messagebox.askyesno',return_value=True):click(app.tabs['datahub'],'Selecionar bases/mods versionados…')
    select(p);assert 'Par ativo' in app.hmessage.get()
    app.hkind.set('bases');app.hquery.set('B');app.hsearch();wait(lambda:'Patch declarado' in app.get(app.hout))
    def open_target():
        from craft_target_ui import open_target
        w=open_target(app);root.update();texts=[c for c in children(w) if isinstance(c,tk.Text)];texts[1].insert('1.0','x;1\ny;1');return w,texts
    w,texts=open_target();click(w,'Buscar bases compatíveis');wait(lambda:'Patch declarado' in app.get(texts[-1]) and 'ilvl >=' in app.get(texts[-1]))
    select(wrong);wait(lambda:not app.get(texts[-1]).strip());w.destroy()
    w,texts=open_target();click(w,'Buscar bases compatíveis');wait(lambda:'Patch da build não corresponde' in app.get(texts[-1]));w.destroy()
    with patch('progress_ui.messagebox.askyesno',return_value=True):click(app.tabs['datahub'],'Voltar ao cache móvel')
    assert es.selected(app.hcache,game) is None and app.raw_pob==raw
    app.stop.set();root.destroy();logging.shutdown()
print('Versioned equipment source, Data Hub search, craft patch and selection guards passed')
