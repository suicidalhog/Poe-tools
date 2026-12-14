"""Candidate ranking, Advisor, craft handoff and separate leveling checklist."""
import os,tempfile,tkinter as tk,json,logging
from tkinter import ttk
from unittest.mock import patch
from pathlib import Path
import build_mix as bm
import test_build_upgrade as ft
import test_market_comparables as fm
from offer_session import session
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from build_upgrade_ui import open_upgrades
    from build_requirements_ui import open_requirements
    from unified_advisor_ui import open_unified
    root=tk.Tk();app=App(root);root.update();raw=ft.Stages().raw();app.import_raw(raw);app.save();scope=app.current;game,league,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def window(prefix):return next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith(prefix))
    def check(w,n=-1):[c for c in children(w) if isinstance(c,ttk.Checkbutton)][n].invoke();root.update()
    r=open_requirements(app);root.update();editor=[c for c in children(r) if isinstance(c,tk.Text)][1];doc=ft.filled(raw);doc.update(game=game,league=league);app.put(editor,json.dumps(doc));root.update();check(r);click(r,'Enviar ao Advisor');assert 'déficit de pelo menos 20' in app.get([c for c in children(r) if isinstance(c,tk.Text)][-1]);click(r,'Preparar craft de atributos');dialog=next(c for c in r.winfo_children() if isinstance(c,tk.Toplevel));e=next(c for c in children(dialog) if isinstance(c,tk.Text));app.put(e,json.dumps({'Str':{'stat_id':'fixture_global_strength','old_contribution':5}}));root.update();check(dialog);click(dialog,'Abrir Craft por objetivo');craft=window('Craft por objetivo');assert any('fixture_global_strength;25' in app.get(c) for c in children(craft) if isinstance(c,tk.Text));craft.destroy();r.destroy();root.update()
    click(app.tabs['intel'],'Variantes PoB');w=window('Build Engineering');click(w,'Combinar slots e gemas');dialog=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));box=next(c for c in children(dialog) if isinstance(c,tk.Listbox));box.selection_set(0);check(dialog);click(dialog,'Gerar combinações finas');click(w,'Upgrades por déficits');u=window('Upgrades por déficits');eds=[c for c in children(u) if isinstance(c,tk.Text)];doc=json.loads(app.get(eds[1]));assert doc['baseline']['attributes']['Str']==30;opts=bm.inspect(raw);rows=bm.generate(raw,[opts[0]['id']],True);candidate=rows[1];cd=ft.filled(candidate['raw_pob'],strength=50);cd.update(game=game,league=league);doc['candidates'][candidate['fingerprint']]=cd;app.put(eds[1],json.dumps(doc));root.update();check(u);click(u,'Enviar comparação ao Advisor');assert 'Str 20→0' in app.get(eds[-1]),app.get(eds[-1]);assert 'Sem ranking' in app.get(eds[-1]);advisor=open_unified(app);root.update();click(advisor,'Analisar tudo');assert 'Str 20→0' in app.get([c for c in children(advisor) if isinstance(c,tk.Text)][-1]);
    app.lv.set('15');app.lvreport();root.update();load=app.lvloadouts();root.update()
    with patch('leveling_loadout_ui.simpledialog.askinteger',return_value=15):click(load,'Requisitos por estágio')
    stage=window('Requisitos e recursos');assert not any(c.cget('text')=='Enviar ao Advisor' for c in children(stage) if isinstance(c,ttk.Button));assert json.loads(app.get([c for c in children(stage) if isinstance(c,tk.Text)][1]))['attributes']['Level']==15;assert app.raw_pob==raw and app.current==scope
    app.stop.set();root.destroy();logging.shutdown()
print('Upgrade scenarios, Advisor, confirmed craft handoff and isolated leveling checklist OK')
