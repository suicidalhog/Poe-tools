import os,tempfile,tkinter as tk,json,time
from tkinter import ttk
from test_experimental_builds import doc,feed
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update();app.league.set('A');app.switch();root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Build Lab / feed');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Build Lab' in c.title());root.update()
    fields=[c for c in children(w) if isinstance(c,ttk.Entry)];fields[0].insert(0,'0_5');raw,out=[c for c in children(w) if isinstance(c,tk.Text)];app.put(raw,json.dumps(doc()));click(w,'Gerar hipóteses');assert 'EXPERIMENTAL_UNVALIDATED' in app.get(out),app.get(out)
    d=feed();d['fetched']=time.time()-1;app.put(raw,json.dumps(d));next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Validar feed local');assert 'métricas salvas' in app.get(out),app.get(out);click(w,'Salvar biblioteca');assert '1 perfis novos' in app.get(out),app.get(out);w.destroy()
    click(app.tabs['atlas'],'Mechanics Lab');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Mechanics Lab' in c.title());raw,out=[c for c in children(w) if isinstance(c,tk.Text)];app.put(raw,'A | x | 2 | 1 | 10\nB | x | 2 | 0 | 5');next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Planejar');assert '"net": 9.0' in app.get(out),app.get(out);assert len(app.tabs)==18
    app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: Build Lab, feed e Mechanics Lab OK')
