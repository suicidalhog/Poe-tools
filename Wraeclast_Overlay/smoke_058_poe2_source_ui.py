"""PoB PoE2 generated-file fixture -> requirements import and candidate comparison."""
import os,tempfile,tkinter as tk,json,logging
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from test_poe2_gem_source import raw,cat
import build_mix as bm
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from build_requirements_ui import open_requirements
    from build_upgrade_ui import open_upgrades
    root=tk.Tk();app=App(root);root.update();app.game.set('PoE 2');app.switch();root.update()
    build=raw().replace('Old Wand</Item>','Old Wand\nRequirements:\nLevel: 40\nInt: 90\n--------\n</Item>');app.import_raw(build);root.update();assert app.raw_pob==build
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    catalog=cat();path=Path(d)/'catalog.json';path.write_text(json.dumps(catalog))
    w=open_requirements(app);root.update()
    with patch('build_requirements_ui.filedialog.askopenfilename',return_value=str(path)),patch('build_requirements_ui.messagebox.askyesno',return_value=True):click(w,'Importar requisitos JSON');click(w,'Requisitos do texto dos itens')
    doc=json.loads(app.get(texts(w)[1]));assert doc['requirements']['gem:1:1']['Int']==22 and doc['requirements']['item:Weapon 1']['Level']==40 and doc['requirements']['item:Weapon 1']['Str'] is None;w.destroy()
    rows=bm.generate(build,[bm.inspect(build)[0]['id']],True);u=open_upgrades(app,build,rows);root.update()
    with patch('build_upgrade_ui.filedialog.askopenfilename',return_value=str(path)),patch('build_upgrade_ui.messagebox.askyesno',return_value=True):click(u,'Importar catálogo no lote')
    doc=json.loads(app.get(texts(u)[1]));assert doc['baseline']['requirements']['gem:1:1']['Int']==22;assert next(iter(doc['candidates'].values()))['requirements']['gem:1:1']['Int']==22;assert app.raw_pob==build
    app.stop.set();root.destroy();logging.shutdown()
print('PoE2-format active gem requirements, item hints, cohort import, unchanged PoB passed')
