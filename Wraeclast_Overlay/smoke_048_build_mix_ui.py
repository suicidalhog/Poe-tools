"""Test fine mix -> local price scenario -> fake CLI -> roulette (no real engine)."""
import os,tempfile,tkinter as tk,json,logging,time,xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
from test_build_mix import fixture
from test_market_comparables import RAW,fixture as offers
from test_batch_engine import Batch
from offer_session import session
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();tree=ET.fromstring(fixture());tree.find('./Items/Item[@id="4"]').text=RAW;raw=ET.tostring(tree,encoding='unicode');app.import_raw(raw);app.save();scope=app.current;g,l,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    click(app.tabs['intel'],'Variantes PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Build Engineering'));out=next(c for c in children(w) if isinstance(c,tk.Text));click(w,'Combinar slots e gemas');dialog=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));box=next(c for c in children(dialog) if isinstance(c,tk.Listbox));assert box.size()==3;box.selection_set(0,'end');next(c for c in children(dialog) if isinstance(c,ttk.Checkbutton)).invoke();click(dialog,'Gerar combinações finas');assert app.get(out).count('DPS/EHP desconhecidos')==8,app.get(out)
    doc=offers();doc.update(game=g,league=l,observed_at=time.time()-1);p=Path(d)/'offers.json';p.write_text(json.dumps(doc));session(app).import_snapshot(scope,g,l,p,True)
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Custo dos equipamentos')
    assert '3 Divine' in app.get(out) and 'total desconhecido' in app.get(out),app.get(out)
    checks=[c for c in children(w) if isinstance(c,ttk.Checkbutton)];checks[1].invoke();fake,_=Batch().fake()
    with patch('build_variants_ui.brain_bridge.discover',return_value='/fake/poe2'),patch('build_variants_ui.shutil.which',return_value='/fake/pob'),patch('build_variants_ui.batch_engine.runner',return_value=fake),patch('build_variants_ui.messagebox.askyesno',return_value=True):
        click(w,'Avaliar lote CLI');deadline=time.monotonic()+8
        while app.job and time.monotonic()<deadline:root.update();time.sleep(.04)
    assert 'Pendentes: 0' in app.get(out) and app.get(out).count('vs referência')==7,app.get(out)
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '7 variantes' in app.get(out) and len(app.db['profiles'])==8,app.get(out);assert app.current==scope and app.raw_pob==raw
    app.stop.set();root.destroy();logging.shutdown()
print('Fine build mix UI: 8 candidates, price scope, fake CLI deltas and 7 roulette variants OK')
