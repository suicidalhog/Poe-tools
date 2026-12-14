"""Fixture only: shortlist, cost snapshot, Pareto and progression audit."""
import os,tempfile,tkinter as tk
from tkinter import ttk
from test_intelligence import xml
from test_progression_plan import RAW
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();app.import_raw(xml());root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Build Planner');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Build Planner' in c.title());root.update()
    fields=[c for c in children(w) if isinstance(c,ttk.Entry)];assert len(fields)==7
    out=next(c for c in children(w) if isinstance(c,tk.Text));fields[-1].insert(0,'2');click(w,'Vincular custo');assert 'vinculado' in app.get(out)
    click(w,'Listar candidatos');assert 'DPS 100' in app.get(out),app.get(out)
    click(w,'Fronteira custo/DPS/EHP');assert 'Confirme' in app.get(out)
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Fronteira custo/DPS/EHP');assert 'Fronteira:' in app.get(out)
    app.import_raw(xml(150));click(w,'Listar candidatos');assert 'não vinculado' in app.get(out)
    app.import_raw(RAW);click(w,'Auditar leveling atual');assert 'Level 10 → Level 20: +3 / -0' in app.get(out),app.get(out)
    assert len(app.tabs)==18;app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: Build Planner, custo vinculado, fronteira e auditoria OK')
