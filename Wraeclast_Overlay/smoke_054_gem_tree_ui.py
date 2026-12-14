"""Explicit support compatibility and ordinary graph -> experimental PoB batches."""
import os,tempfile,tkinter as tk,json,logging
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from test_gem_planner import fixture,rules as gem_rules
from test_passive_expansion import rules as tree_rules
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();raw=fixture().replace('<Tree><Spec treeVersion="0_5" /></Tree>','<Tree activeSpec="1"><Spec treeVersion="0_5" classId="1" ascendClassId="2" nodes="10,11"/></Tree>');app.import_raw(raw);app.save();scope=app.current;game,league,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def dialog(w):return next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel))
    def set_rules(dlg,doc):
        doc.update(game=game,league=league);editor=next(c for c in children(dlg) if isinstance(c,tk.Text));app.put(editor,json.dumps(doc));root.update();next(c for c in children(dlg) if isinstance(c,ttk.Checkbutton)).invoke()
    click(app.tabs['intel'],'Variantes PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Build Engineering'));out=next(c for c in children(w) if isinstance(c,tk.Text))
    with patch('build_variants_ui.simpledialog.askinteger',return_value=1):click(w,'Planejar suportes…')
    dlg=dialog(w);set_rules(dlg,gem_rules(raw));click(dlg,'Gerar suportes');assert '3/3 variantes' in app.get(out),app.get(out)
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '3 variantes' in app.get(out);assert app.raw_pob==raw
    click(w,'Expandir árvore…');dlg=dialog(w);set_rules(dlg,tree_rules(raw));click(dlg,'Gerar expansões');assert '3 variantes' in app.get(out) and '16' in app.get(out),app.get(out)
    target=Path(d)/'variants.zip'
    with patch('build_variants_ui.filedialog.asksaveasfilename',return_value=str(target)):click(w,'Exportar lote XML')
    import zipfile
    with zipfile.ZipFile(target) as z:assert z.testzip() is None and len(json.loads(z.read('manifest.json'))['candidates'])==4
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '3 variantes' in app.get(out);assert app.raw_pob==raw and app.current==scope and len(app.db['profiles'])==7
    app.stop.set();root.destroy();logging.shutdown()
print('Support pair rules, passive expansion, XML export and roulette passed')
