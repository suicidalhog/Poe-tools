"""Synthetic offline GUI smoke for Endgame panels."""
import os,tempfile,tkinter as tk
from tkinter import ttk
from test_endgame_plan import entry,MAP
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    root=tk.Tk();app=App(root);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def window(title):return next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and title in c.title())
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    app.db['profiles'][app.current]['farm']=[entry('Mapas',20,1,3)]*3
    click(app.tabs['atlas'],'Planejar farming');w=window('planejamento por histórico');click(w,'Comparar planos');assert '3/3 sessões' in app.get(texts(w)[-1]);assert 'líquido +6' in app.get(texts(w)[-1]);w.destroy()
    click(app.tabs['mapinspect'],'Inspecionar lote');w=window('Map Inspector — lote');app.put(texts(w)[0],MAP+'\n=== MAPA ===\n'+MAP.replace('Monsters deal extra damage','No text recognized'));click(w,'Inspecionar lote');s=app.get(texts(w)[-1]);assert 'RISCO DETECTADO' in s and 'segurança não confirmada' in s;w.destroy()
    click(app.tabs['diag'],'Pendências 1.0');w=window('Central de validação');assert '7 de 7' in app.get(texts(w)[-1]);assert 'market_auto' in app.get(texts(w)[-1]);w.destroy()
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: replay, lote de mapas, sete bloqueios e 18 abas OK (fixtures)')
