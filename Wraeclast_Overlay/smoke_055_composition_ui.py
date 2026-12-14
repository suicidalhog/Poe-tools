"""Generated item + explicit supports + tree expansion -> full factorial batch."""
import os,tempfile,tkinter as tk,json,logging,zipfile
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from test_build_composition import reference,crafted
from test_gem_planner import rules as gr
from test_passive_expansion import rules as tr
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from build_variants_ui import open_variants
    root=tk.Tk();app=App(root);root.update();raw=reference();app.import_raw(raw);app.save();scope=app.current;game,league,_=json.loads(scope)
    w=open_variants(app,crafted(raw));root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def dialog():return next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel))
    def rules(doc):
        dlg=dialog();doc.update(game=game,league=league);editor=next(c for c in children(dlg) if isinstance(c,tk.Text));app.put(editor,json.dumps(doc));root.update();next(c for c in children(dlg) if isinstance(c,ttk.Checkbutton)).invoke();return dlg
    out=next(c for c in children(w) if isinstance(c,tk.Text))
    with patch('build_variants_ui.simpledialog.askinteger',return_value=1):click(w,'Planejar suportes…')
    click(rules(gr(raw)),'Gerar suportes');assert '3/3 variantes' in app.get(out)
    click(w,'Expandir árvore…');click(rules(tr(raw)),'Gerar expansões');assert '3 variantes' in app.get(out)
    click(w,'Compor build…');dlg=dialog();boxes=[b for b in children(dlg) if isinstance(b,tk.Listbox)];assert len(boxes)==3 and all(b.size()>1 for b in boxes)
    for box in boxes:box.selection_clear(0,'end');box.selection_set(1)
    next(c for c in children(dlg) if isinstance(c,ttk.Checkbutton)).invoke();click(dlg,'Gerar cenários conjuntos');assert '7 variantes + referência' in app.get(out),app.get(out)
    p=Path(d)/'composition.zip'
    with patch('build_variants_ui.filedialog.asksaveasfilename',return_value=str(p)):click(w,'Exportar lote XML')
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read('manifest.json'));assert len(m['candidates'])==8 and len(m['candidates'][-1]['composition_components'])==3;assert b'Wraeclast Experimental' in z.read('candidate_08.xml')
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '7 variantes' in app.get(out);assert app.raw_pob==raw and app.current==scope
    app.stop.set();root.destroy();logging.shutdown()
print('Crafted item + support + tree composition, 8 scenarios, export and roulette passed')
