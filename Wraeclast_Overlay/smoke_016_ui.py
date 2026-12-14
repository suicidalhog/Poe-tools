"""Fixture-only audited upgrade workflow."""
import os,tempfile,time,json,tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from test_upgrade_market import build
    from test_market_comparables import fixture,RAW
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope()
    app.import_raw(build());app.put(app.new,RAW);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Upgrade + mercado');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Upgrade Advisor' in c.title())
    out=[c for c in children(w) if isinstance(c,tk.Text)][-1]
    data=fixture();data.update(game=game,league=league,observed_at=time.time()-10);p=Path(d)/'offers.json';p.write_text(json.dumps(data));q=Path(d)/'candidate.xml';q.write_text(build(130,220,RAW))
    with patch('upgrade_market_ui.filedialog.askopenfilename',return_value=str(p)):click(w,'Ofertas JSON')
    with patch('upgrade_market_ui.filedialog.askopenfilename',return_value=str(q)):click(w,'XML candidato')
    assert 'Auditoria estrutural passou' in out.get('1.0','end'),out.get('1.0','end')
    click(w,'Precificar e adicionar');assert 'Confirme' in out.get('1.0','end'),out.get('1.0','end')
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Precificar e adicionar');assert 'mediana de 5' in out.get('1.0','end'),out.get('1.0','end')
    click(w,'Ranking');assert 'DPS +30.00%' in out.get('1.0','end'),out.get('1.0','end')
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: auditoria de slot, confirmação, mediana e ranking OK (fixtures)')
