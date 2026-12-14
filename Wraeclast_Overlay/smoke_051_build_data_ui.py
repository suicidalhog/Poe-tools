"""Versioned gem requirements and CLI attributes, joint ranking with synthetic inputs."""
import os,tempfile,tkinter as tk,json,logging
from tkinter import ttk
from unittest.mock import patch
from pathlib import Path
import test_build_data as td
import test_build_upgrade as ft
import engine_metrics as em
import build_data as bd
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from build_requirements_ui import open_requirements
    from build_upgrade_ui import open_upgrades
    f=td.Data();f.setUp();root=tk.Tk();app=App(root);root.update();raw=f.raw;app.import_raw(raw);root.update();game,league,_=json.loads(app.current)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    def check(w):[c for c in children(w) if isinstance(c,ttk.Checkbutton)][-1].invoke();root.update()
    cat=f.cat;cat['game']=game;path=Path(d)/'catalog.json';path.write_text(json.dumps(cat));app.engine_metrics_record=em.record(app.current,raw,{'FullDPS':100,'TotalEHP':100,'Str':50,'Dex':100,'Int':100})
    w=open_requirements(app);root.update()
    with patch('build_requirements_ui.filedialog.askopenfilename',return_value=str(path)),patch('build_requirements_ui.messagebox.askyesno',return_value=True):click(w,'Importar requisitos JSON')
    assert json.loads(app.get(texts(w)[1]))['requirements']['gem:1:1']['Int']==15
    with patch('build_requirements_ui.messagebox.askyesno',return_value=True):click(w,'Atributos da CLI')
    assert json.loads(app.get(texts(w)[1]))['attributes']['Str']==50;assert '3 atributos' in app.get(texts(w)[-1]);w.destroy()
    b=f.batch();b['game']=game;u=open_upgrades(app,raw,f.rows,b);root.update()
    with patch('build_upgrade_ui.filedialog.askopenfilename',return_value=str(path)),patch('build_upgrade_ui.messagebox.askyesno',return_value=True):click(u,'Importar catálogo no lote')
    assert json.loads(app.get(texts(u)[1]))['baseline']['requirements']['gem:1:1']['Int']==15
    with patch('build_upgrade_ui.messagebox.askyesno',return_value=True):click(u,'Atributos CLI do lote')
    assert '6 atributos' in app.get(texts(u)[-1]);doc=json.loads(app.get(texts(u)[1]));doc['baseline']=ft.filled(raw,strength=50);doc['baseline'].update(game=game,league=league)
    for r in f.rows[1:]:doc['candidates'][r['fingerprint']]=ft.filled(r['raw_pob'],strength=50);doc['candidates'][r['fingerprint']].update(game=game,league=league)
    app.put(texts(u)[1],json.dumps(doc));root.update();check(u)
    with patch('build_upgrade_ui.simpledialog.askstring',side_effect=['10','1','2']),patch('build_upgrade_ui.messagebox.askyesno',return_value=True):click(u,'Ranking conjunto')
    assert 'RANKING CONJUNTO' in app.get(texts(u)[-1]),app.get(texts(u)[-1]);assert 'Pareto' in app.get(texts(u)[-1]);assert 'Dominada' in app.get(texts(u)[-1]);assert app.raw_pob==raw
    app.stop.set();root.destroy();logging.shutdown()
print('Versioned gem requirements, CLI attributes, cohort ranking, unchanged PoB OK')
