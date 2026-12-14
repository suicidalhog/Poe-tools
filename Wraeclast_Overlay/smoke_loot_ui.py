"""Synthetic GUI smoke, isolated from user data and network."""
import os,tempfile,time,tkinter as tk
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope();now=time.time()-10
    app.market_history.record(game,league,'fixture','fixture',[dict(name='Test Unique',base='Iron Ring',variant='A',corrupted=False,category='UniqueAccessories',price=7,unit='Divine',fetched=now)])
    raw='Rarity: Unique\nTest Unique\nIron Ring\n--------\nItem Level: 80';app.put(app.lootraw,raw);app.put(app.tradequotes,'3\n5\n7')
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.qtabs['loot'],'Smart Loot + preços');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Smart Loot' in c.title());texts=[c for c in children(w) if isinstance(c,tk.Text)];out=texts[-1]
    click(w,'Analisar');assert 'Confirme' in out.get('1.0','end')
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Analisar');report=out.get('1.0','end');assert '7 Divine/un.' in report and 'mediana 5' in report,report
    click(w,'Salvar revisão');assert len(app.qprofile()['qol_queue'])==1
    click(w,'Enviar ao Smart Trade');assert app.qval('tradebase')=='Iron Ring' and app.get(app.tradequotes)=='3\n5\n7'
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: 18 abas, referência histórica, confirmação de equivalência, fila e transferência OK (dados sintéticos)')
