"""Offline unified report, with scoped session, materials, build and map fixtures."""
import os,tempfile,time,tkinter as tk
from tkinter import ttk
from test_market_comparables import RAW,fixture
from test_valuation_recipe import BASE
from test_intelligence import xml
import market_comparables as mc
from offer_session import session
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope();stamp=time.time()-10
    doc=fixture();doc.update(game=game,league=league,observed_at=stamp)
    session(app).put(app.current,game,league,RAW,mc.parse_snapshot(doc,game,league))
    doc['offers']=[dict(id=str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)]
    session(app).put(app.current,game,league,BASE,mc.parse_snapshot(doc,game,league))
    app.market_history.record(game,league,'fixture','fixture-source',[dict(name='Exalted Orb',category='Currency',unit='Divine',price=.2,fetched=stamp)])
    app.import_raw(xml(extra='<PlayerStat stat="FireResist" value="60"/>'));app.put(app.new,RAW);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['home'],'Advisor unificado');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Advisor unificado' in c.title());root.update()
    texts=[c for c in children(w) if isinstance(c,tk.Text)];assert len(texts)==4
    app.put(texts[1],BASE);app.put(texts[2],'Exalted Orb; 2');root.update()
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();root.update();click(w,'Analisar tudo');out=app.get(texts[-1]);assert '15 abaixo' in out and 'Mediana de anúncios: 3 Divine' in out and 'UMA tentativa: 1.4 Divine' in out,out
    app.put(texts[0],RAW.replace('+100','+101'));root.update();click(w,'Analisar tudo');assert 'Confirme o texto completo' in app.get(texts[-1]),app.get(texts[-1]);assert len(app.tabs)==18
    app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: Advisor unificado, escopo, cotações e confirmação (fixtures) OK')
