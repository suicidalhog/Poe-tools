"""Synthetic build chosen by roulette, per-profile leveling report and clipboard."""
import os,tempfile,tkinter as tk,json
from tkinter import ttk,messagebox
from test_leveling_loadout import XML
from test_intelligence import xml
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,CONFIG
    import build_roulette as br,build_roulette_ui as ui,storage
    root=tk.Tk();app=App(root);root.update();old=app.current
    app.import_raw(XML);app.lv.set('15');app.lvreport();app.save()
    g,l,_=json.loads(old);selected=br.candidates(app.db['profiles'],g,l)[0]
    key=ui.activate(app,old,selected);assert key!=old and app.raw_pob==XML
    app.go('leveling');app.lv.set('15');app.lvreport();root.update()
    text=app.get(app.lvout);assert 'Starter Wand' in text and 'Upgrade Wand' in text and 'Endgame gem' not in text
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    next(c for c in children(app.tabs['leveling']) if isinstance(c,ttk.Button) and c.cget('text')=='Copiar roteiro').invoke();root.update();assert 'Starter Wand' in root.clipboard_get()
    w=app.lvloadouts();root.update();tree=next(c for c in children(w) if isinstance(c,ttk.Treeview));tree.selection_set('0');root.update()
    next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')=='Copiar próximo item PoB').invoke();root.update();assert 'Upgrade Wand' in root.clipboard_get()
    messagebox.askyesno=lambda *a,**kw:True
    next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')=='Comparar referências').invoke();root.update();assert 'Starter Wand' in app.get(app.old) and 'Upgrade Wand' in app.get(app.new);assert app.raw_pob==XML
    app.lv.set('20');app.lvreport();assert 'Starter Wand' not in app.get(app.lvout)
    assert storage.read_db(CONFIG)['profiles'][old]['leveling_level']=='15'
    assert storage.read_db(CONFIG)['profiles'][key]['leveling_level']=='20'
    assert len(app.tabs)==18;app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: roleta, relatório por estágio, clipboard e isolamento de perfis OK')
