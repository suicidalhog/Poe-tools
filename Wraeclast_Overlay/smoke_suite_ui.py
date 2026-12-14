"""Offline UI exercise, synthetic build, no personal data."""
import os,tempfile,tkinter as tk
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    from test_intelligence import xml
    from test_suite_tools import TREE
    import datahub as dh
    import time
    root=tk.Tk();app=App(root);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def window(title):return next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and title in c.title())
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    def text(w):return texts(w)[-1].get('1.0','end')
    app.import_raw(xml(extra='<PlayerStat stat="FireResist" value="60"/>'));root.update()
    click(app.tabs['home'],'Advisor local');w=window('Build Doctor');assert '15 abaixo' in text(w),text(w);w.destroy()
    click(app.tabs['home'],'Roleta local');w=window('Roleta /');click(w,'Listar');assert 'Witch' in text(w),text(w);click(w,'Sortear');assert 'Witch' in text(w);w.destroy()
    click(app.tabs['home'],'Loot Filter');w=window('Loot Filter');texts(w)[0].insert('1.0','Iron Ring');click(w,'Gerar prévia');assert 'BaseType == "Iron Ring"' in text(w);w.destroy()
    click(app.tabs['home'],'Recompensas');w=window('Comparador');texts(w)[0].insert('1.0','A;2;10;50');click(w,'Comparar');assert '+3' in text(w);w.destroy()
    app.import_raw(TREE);root.update();url=dh.catalog(app.qscope()[0])['tree'];now=time.time();app.hcache.write(url,{'url':url,'kind':'tree','schema_version':1,'checked':now,'fetched':now,'data':{'nodes':{'1':{'name':'A','out':['2']},'2':{'name':'B','out':['3']},'3':{'name':'C'}}}})
    click(app.tabs['leveling'],'Grafo de estágios');w=window('Árvore —');next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Desenhar');cv=next(c for c in children(w) if isinstance(c,tk.Canvas));assert len(cv.find_all())==8,cv.find_all();w.destroy()
    g,l=app.qscope();now=time.time()-10
    app.market_history.record(g,l,'fixture','fixture',[dict(name='Exalted Orb',category='Currency',price=2,unit='Chaos',fetched=now),dict(name='Divine Orb',category='Currency',price=100,unit='Chaos',fetched=now)])
    click(app.tabs['market'],'Custo de currencies');w=window('Economia —');texts(w)[0].insert('1.0','Exalted Orb; 3\nDivine Orb; 2');click(w,'Calcular');assert '206 Chaos' in text(w),text(w);w.destroy()
    click(app.tabs['companion'],'Modo leve');assert not app.henabled.get() and not app.logwatch and not app.db['datahub']['auto']
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: seis painéis, modo leve, grafo com ligações da fixture, 18 abas OK (dados sintéticos)')
