import os,tempfile,tkinter as tk,logging
from tkinter import ttk
from test_intelligence import xml
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();app.import_raw(xml());root.update()
    def walk(w):
        for c in w.winfo_children():yield c;yield from walk(c)
    def click(w,name):next(c for c in walk(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Mana / Spirit / Sockets');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Builder'))
    click(w,'Calcular');out=[c for c in walk(w) if isinstance(c,tk.Text)][-1];assert '"feasible": true' in app.get(out)
    raw=app.raw_pob;app.raw_pob='';click(w,'Calcular');assert 'mudou' in app.get(out);app.raw_pob=raw
    assert len(app.tabs)==18;app.stop.set();root.destroy();logging.shutdown()
print('Builder utilities UI OK')
