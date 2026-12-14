"""Loopback provider fixture, not a live-market test."""
import os,tempfile,time,tkinter as tk
from tkinter import ttk
from test_offer_bridge import server
from test_market_comparables import RAW
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1';os.environ['WRAECLAST_DIAGNOSTIC']='1'
    from overlay import App
    from comparable_ui import open_comparables
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    v=open_comparables(app,RAW);root.update();click(v,'Provedor local de ofertas');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Provedor local de ofertas' in c.title());texts=[c for c in children(w) if isinstance(c,tk.Text)]
    click(w,'Consultar provedor local');assert 'Modo offline' in app.get(texts[-1])
    os.environ['WRAECLAST_OFFLINE']='0'
    with server() as (port,received):
        entry=next(c for c in children(w) if isinstance(c,ttk.Entry));entry.delete(0,'end');entry.insert(0,str(port));root.update()
        next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();root.update();click(w,'Consultar provedor local')
        deadline=time.monotonic()+5
        while 'Mediana de anúncios' not in app.get(texts[-1]) and time.monotonic()<deadline:root.update();time.sleep(.02)
        assert 'Mediana de anúncios: 3 Divine' in app.get(texts[-1]),app.get(texts[-1]);assert len(received)==1
        click(w,'Salvar avaliação');assert len(app.qprofile()['qol_queue'])==1
        app.put(texts[0],RAW.replace('+100','+101'));root.update();click(w,'Salvar avaliação');assert len(app.qprofile()['qol_queue'])==1
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: modo offline, consulta loopback, preço, fila e invalidação OK (fixture)')
