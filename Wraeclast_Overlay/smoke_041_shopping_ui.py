import os,tempfile,time,json,tkinter as tk,logging
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
from test_leveling_shopping import Shopping
from test_market_comparables import fixture,RAW
from offer_session import session
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from leveling_loadout_ui import open_loadout
    from unified_advisor_ui import open_unified
    root=tk.Tk();app=App(root);root.update();app.import_raw(Shopping().setup_xml());app.lv.set('15');app.lvreport();app.save();root.update()
    game,league=app.qscope();doc=fixture();doc.update(game=game,league=league,observed_at=time.time()-1);p=Path(d)/'offers.json';p.write_text(json.dumps(doc));session(app).import_snapshot(app.current,game,league,p,True)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    w=open_loadout(app);root.update()
    with patch('leveling_loadout_ui.simpledialog.askstring',return_value='5'):click(w,'Cesta do próximo estágio')
    text=next(c for c in children(w) if isinstance(c,tk.Text));assert 'Subtotal de referências conhecidas: 3 Divine' in app.get(text),app.get(text)
    w2=open_unified(app);root.update();next(c for c in children(w2) if isinstance(c,ttk.Checkbutton)).invoke();root.update();click(w2,'Analisar tudo');out=[c for c in children(w2) if isinstance(c,tk.Text)][-1];assert 'CESTA DE EQUIPAMENTOS' in app.get(out),app.get(out)
    session(app).clear_import(app.current,game,league)
    with patch('leveling_loadout_ui.simpledialog.askstring',return_value='5'):click(w,'Cesta do próximo estágio')
    assert 'Cesta indisponível' in app.get(text),app.get(text)
    app.stop.set();root.destroy();logging.shutdown()
print('Leveling shopping: explicit scenario, advisor integration and expired/missing collection OK')
