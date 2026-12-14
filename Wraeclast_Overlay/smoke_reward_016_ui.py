"""Fixture-only reward market comparison."""
import os,tempfile,time,tkinter as tk
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope();stamp=time.time()-10
    app.market_history.record(game,league,'id','fixture',[dict(name=n,category='Currency',price=p,unit='Chaos',fetched=stamp) for n,p in [('Exalted Orb',2),('Divine Orb',100)]])
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['atlas'],'Recompensas + mercado');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Recompensas —' in c.title());raw,out=[c for c in children(w) if isinstance(c,tk.Text)]
    app.put(raw,'A | 1200 | 0 | Exalted Orb=3\nB | 2000 | 0 | Divine Orb=1');next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Comparar recompensas')
    assert '1. B: bruto 100 Chaos' in app.get(out),app.get(out)
    checks=[c for c in children(w) if isinstance(c,ttk.Checkbutton)];checks[1].invoke();app.put(raw,'A | 1000 | 0 | Exalted Orb=3\nB | 2000 | 0 | Divine Orb=1');click(w,'Combinar opções');assert 'Líquido de referência 106 Chaos' in app.get(out),app.get(out)
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: valor de recompensas, orçamento em pontos e ranking OK (fixtures)')
