"""Test sequential candidate CLI workflow with fake runner, resource UI and Web export."""
import json,os,tempfile,time,tkinter as tk,logging
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
from test_tree_budget_037 import tree_fixture as fixture
from test_batch_engine import Batch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();app.import_raw(fixture());app.save();scope=app.current
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    click(app.tabs['intel'],'Variantes PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Build Engineering'))
    for box in [c for c in children(w) if isinstance(c,tk.Listbox)]:box.selection_set(0,1)
    checks=[c for c in children(w) if isinstance(c,ttk.Checkbutton)];checks[0].invoke();checks[1].invoke();click(w,'Gerar variantes')
    fake,_=Batch().fake()
    with patch('build_variants_ui.brain_bridge.discover',return_value='/fake/poe2'),patch('build_variants_ui.shutil.which',return_value='/fake/pob'),patch('build_variants_ui.batch_engine.runner',return_value=fake),patch('build_variants_ui.messagebox.askyesno',return_value=True):
        click(w,'Avaliar lote CLI');deadline=time.monotonic()+8
        while app.job and time.monotonic()<deadline:root.update();time.sleep(.05)
    out=next(c for c in children(w) if isinstance(c,tk.Text));assert 'Pendentes: 0' in app.get(out),app.get(out);assert 'Pareto' in app.get(out);assert app.raw_pob==fixture() and app.current==scope and not app.job
    with patch('build_variants_ui.simpledialog.askstring',side_effect=['Divine','5',*(['2']*7)]),patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Otimizar orçamento')
    assert 'Dentro do orçamento: 7/7' in app.get(out),app.get(out)
    click(app.tabs['atlas'],'Planejar recursos');r=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Planejador de recursos'));next(c for c in children(r) if isinstance(c,ttk.Checkbutton)).invoke();click(r,'Otimizar recursos');text=[c for c in children(r) if isinstance(c,tk.Text)][1];assert '"net_now": 8.0' in app.get(text),app.get(text)
    p=Path(d)/'summary.json'
    with patch('web_profile_ui.messagebox.askyesno',return_value=True),patch('web_profile_ui.filedialog.asksaveasfilename',return_value=str(p)):click(app.tabs['intel'],'Exportar resumo Web')
    assert json.loads(p.read_text())['kind']=='wraeclast_build_summary',app.status.get()
    app.stop.set();root.destroy();logging.shutdown()
print('Integrated UI: batch fake, resources, Web summary passed')
