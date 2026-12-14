"""Fixture-only smoke: reuse offers in two panels without reading a JSON file."""
import os,tempfile,time,tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
from test_market_comparables import RAW,fixture
from test_valuation_recipe import BASE
from test_upgrade_market import build
import market_comparables as mc
from offer_session import session
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from valuation_recipe_ui import open_recipe
    from upgrade_market_ui import open_upgrade_market
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope();stamp=time.time()-10
    doc=fixture();doc.update(game=game,league=league,observed_at=stamp)
    s=mc.parse_snapshot(doc,game,league);session(app).put(app.current,game,league,RAW,s)
    doc['offers']=[dict(id=str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)]
    session(app).put(app.current,game,league,BASE,mc.parse_snapshot(doc,game,league))
    app.market_history.record(game,league,'fixture','fixture-source',[dict(name='Exalted Orb',category='Currency',unit='Divine',price=.2,fetched=stamp)])
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    def check(w,prefix):next(c for c in children(w) if isinstance(c,ttk.Checkbutton) and c.cget('text').startswith(prefix)).invoke();root.update()
    r=open_recipe(app,'',RAW,app.current,game,league);root.update();ts=texts(r);app.put(ts[0],BASE);app.put(ts[1],'Exalted Orb; 2');next(c for c in children(r) if isinstance(c,ttk.Entry)).insert(0,'2');root.update();check(r,'Conferi');click(r,'Calcular custo');assert 'UMA tentativa: 1.4 Divine' in app.get(ts[-1]),app.get(ts[-1]);r.destroy()
    app.import_raw(build());app.put(app.new,RAW);root.update();w=open_upgrade_market(app);root.update();q=Path(d)/'candidate.xml';q.write_text(build(130,220,RAW))
    with patch('upgrade_market_ui.filedialog.askopenfilename',return_value=str(q)):click(w,'XML candidato')
    check(w,'Usar consultas');check(w,'Confirmei');click(w,'Precificar e adicionar');assert 'mediana de 5' in app.get(texts(w)[-1]),app.get(texts(w)[-1]);click(w,'Ranking');assert 'DPS +30.00%' in app.get(texts(w)[-1]),app.get(texts(w)[-1]);app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: consultas em sessão, aquisição e ranking (fixtures) OK')
