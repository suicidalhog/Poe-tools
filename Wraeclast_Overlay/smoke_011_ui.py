"""Synthetic UI flow; no network, profiles or real game data."""
import os,tempfile,time,json,tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    from test_market_comparables import fixture,RAW
    from test_progression_plan import RAW as TREE,cat
    import datahub as dh
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def window(title):return next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and title in c.title())
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    app.put(app.lootraw,RAW);click(app.qtabs['loot'],'Smart Loot + preços');w=window('Smart Loot');click(w,'Comparáveis JSON');v=window('Comparáveis —');root.update()
    data=fixture();data.update(game=game,league=league,observed_at=time.time()-10);p=Path(d)/'offer.json';p.write_text(json.dumps(data))
    with patch('comparable_ui.filedialog.askopenfilename',return_value=str(p)):click(v,'Selecionar JSON')
    click(v,'Avaliar comparáveis');assert 'Confirme' in texts(v)[-1].get('1.0','end')
    next(c for c in children(v) if isinstance(c,ttk.Checkbutton)).invoke();click(v,'Avaliar comparáveis');assert 'Mediana 3' in texts(v)[-1].get('1.0','end'),texts(v)[-1].get('1.0','end');v.destroy();w.destroy()
    app.import_raw(TREE);root.update();url=dh.catalog(game)['tree'];now=time.time();app.hcache.write(url,{'url':url,'kind':'tree','schema_version':1,'checked':now,'fetched':now,'data':cat()})
    click(app.tabs['leveling'],'Planejar progressão');w=window('Progressão topológica');next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Planejar');assert 'Bloco 1: 3 3' in texts(w)[-1].get('1.0','end'),texts(w)[-1].get('1.0','end');w.destroy()
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: importação de ofertas, confirmação, mediana, progressão e 18 abas OK (fixtures)')
