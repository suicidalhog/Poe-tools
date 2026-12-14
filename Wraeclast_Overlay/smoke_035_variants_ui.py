"""Exercise generation, library persistence, export, compare, roulette activation."""
import os,tempfile,tkinter as tk,json,logging
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
from test_build_variants import fixture,returned,generate
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,CONFIG
    import build_roulette as br,build_roulette_ui as ru,intelligence as bi,storage
    root=tk.Tk();app=App(root);root.update();app.import_raw(fixture());app.save();scope=app.current;g,l,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    click(app.tabs['intel'],'Variantes PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Build Engineering'))
    boxes=[c for c in children(w) if isinstance(c,tk.Listbox)];checks=[c for c in children(w) if isinstance(c,ttk.Checkbutton)];out=next(c for c in children(w) if isinstance(c,tk.Text))
    for box in boxes:box.selection_set(0,1)
    checks[0].invoke();click(w,'Gerar variantes');assert app.get(out).count('DPS/EHP desconhecidos')==3,app.get(out)
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '3 variantes' in app.get(out),app.get(out);assert app.raw_pob==fixture();assert len(storage.read_db(CONFIG)['profiles'])==4
    p=Path(d)/'batch.zip'
    with patch('build_variants_ui.filedialog.asksaveasfilename',return_value=str(p)):click(w,'Exportar lote XML')
    assert p.is_file(),app.get(out)
    f=Path(d)/'return.xml';f.write_text(returned(generate()[0],200,300));checks[1].invoke()
    with patch('build_variants_ui.filedialog.askopenfilenames',return_value=(str(f),)):click(w,'Comparar retornos PoB')
    assert 'DPS 200' in app.get(out),app.get(out)
    choice=next(r for r in br.candidates(app.db['profiles'],g,l) if 'Experimental:' in r['name']);ru.activate(app,scope,choice);root.update();assert app.current!=scope and not bi.snapshot(app.raw_pob)['stats'];assert 'VARIANTE EXPERIMENTAL' in app.get(app.intelout)
    click(w,'Gerar variantes');assert 'Build ou perfil mudou' in app.get(out)
    app.stop.set();root.destroy();logging.shutdown()
print('Build variants UI OK: generate, export, return, library, activate, stale guard')
