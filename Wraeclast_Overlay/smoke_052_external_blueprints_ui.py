"""Offline donor PoB -> variant batch -> roulette, and theoretical goal bundle -> solver."""
import os,tempfile,tkinter as tk,json,logging,time
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from test_build_mix import fixture
from test_build_external import donor
from test_craft_target import TargetTests
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import datahub as dh
    root=tk.Tk();app=App(root);root.update();raw=fixture();app.import_raw(raw);app.save();scope=app.current;game,league,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    path=Path(d)/'donor.xml';path.write_text(donor(raw),encoding='utf-8')
    click(app.tabs['intel'],'Variantes PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Build Engineering'));out=next(c for c in children(w) if isinstance(c,tk.Text))
    with patch('build_variants_ui.filedialog.askopenfilename',return_value=str(path)):click(w,'PoB externo…')
    dlg=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));box=next(c for c in children(dlg) if isinstance(c,tk.Listbox));assert box.size()==3;box.selection_set(0,'end');next(c for c in children(dlg) if isinstance(c,ttk.Checkbutton)).invoke();click(dlg,'Gerar lote externo');assert app.get(out).count('DPS/EHP desconhecidos')==8,app.get(out)
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '7 variantes' in app.get(out);assert app.raw_pob==raw;w.destroy()
    t=TargetTests();t.setUp();stamp=time.time()-1
    for k,v in [('bases',t.b),('mods',t.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    click(app.tabs['intel'],'Craft por objetivo PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Craft por objetivo'))
    texts=[c for c in children(w) if isinstance(c,tk.Text)];texts[1].insert('1.0','x;1\ny;1');texts[2].insert('1.0','B;70;a;2');before=app.get(texts[2]);entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    def setentry(i,v):entries[i].delete(0,'end');entries[i].insert(0,v)
    setentry(0,'B');setentry(2,'70');next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke()
    def wait(s):
        end=time.monotonic()+8
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if s in app.get(texts[-1]):return
        raise AssertionError(app.get(texts[-1]))
    click(w,'Projetar afixos (ID na busca)');wait('2 combinações mínimas');assert app.get(texts[2])==before
    setentry(3,'1');i=6 if game=='PoE 2' else 5;setentry(i,'4');setentry(i+1,'Chaos');setentry(i+2,'2');click(w,'Planejar craft');wait('Chance');assert app.raw_pob==raw and app.current==scope
    app.stop.set();root.destroy();logging.shutdown()
print('External PoB variants, roulette provenance, goal blueprints and unchanged starting state OK')
