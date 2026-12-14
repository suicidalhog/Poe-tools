import tkinter as tk, os, sys, time, tempfile
from pathlib import Path
from tkinter import ttk
# Use an isolated temp profile; never touch live configuration.
temp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=temp.name;os.environ['WRAECLAST_OFFLINE']='1'
from overlay import App
from craft_pool_ui import open_pool
from test_craft_intelligence import RAW
from test_craft_pool import mod
import datahub as dh
root=tk.Tk();app=App(root);root.update()
assert len(app.tabs)==18
b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
m={'a':mod('prefix','life',100),'b':mod('suffix','res',200),'c':mod('prefix','mana',300,level=50),'d':mod('suffix','speed',100,level=5)}
for k,v in [('bases',b),('mods',m)]:
    url=dh.catalog(app.qscope()[0])[k]; app.hcache.write(url,{'url':url,'kind':k,'checked':time.time(),'fetched':time.time(),'data':v})
app.put(app.lootraw,RAW);open_pool(app);root.update()
w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))
def allwidgets(w):
    for c in w.winfo_children():yield c;yield from allwidgets(c)
def click(name):
    next(x for x in allwidgets(w) if isinstance(x,ttk.Button) and x.cget('text')==name).invoke();root.update()
click('Reconhecer afixos')
entries=[x for x in allwidgets(w) if isinstance(x,ttk.Entry) and not isinstance(x,ttk.Combobox)]
assert any(x.get()=='a;b' for x in entries)
next(x for x in allwidgets(w) if isinstance(x,ttk.Checkbutton) and 'Confirmei item comum' in x.cget('text')).invoke()
click('Calcular pool');tree=next(x for x in allwidgets(w) if isinstance(x,ttk.Treeview));assert set(tree.get_children())=={'c','d'}
tree.selection_set('c');click('Chance dos selecionados')
labels=[x.cget('text') for x in allwidgets(w) if isinstance(x,ttk.Label)]
assert any('75.0000%' in x for x in labels),labels
print('UI: 18 abas; reconhecimento de 2 afixos, cálculo e seleção de alvo: OK (fixture simulada)')
# Exercise the actual sequence UI and its asynchronous completion.
click('Solver de sequência')
seq=next(x for x in w.winfo_children() if isinstance(x,tk.Toplevel) and 'Craft Solver' in x.title())
entries=[x for x in allwidgets(seq) if isinstance(x,ttk.Entry) and not isinstance(x,ttk.Combobox)]
for entry,value in zip(entries,['1','Exalted Orb','2','5']):entry.delete(0,'end');entry.insert(0,value)
next(x for x in allwidgets(seq) if isinstance(x,ttk.Checkbutton) and 'Confirmei que' in x.cget('text')).invoke()
next(x for x in allwidgets(seq) if isinstance(x,ttk.Button) and x.cget('text')=='Calcular sequência').invoke()
out=next(x for x in allwidgets(seq) if isinstance(x,tk.Text))
deadline=time.monotonic()+10
while 'Chance acumulada:' not in out.get('1.0','end') and time.monotonic()<deadline:
    root.update();time.sleep(.02)
assert 'Chance acumulada: 100.0000%' in out.get('1.0','end'),out.get('1.0','end')
assert 'Gasto incremental médio: 1.25 Exalted Orb' in out.get('1.0','end'),out.get('1.0','end')
print('UI: solver assíncrono, orçamento, chance acumulada e gasto médio: OK (fixture simulada)')
# Same underlying synthetic scenario: 75% hit after 1 action, 25% after 2.
for entry,value in zip(entries[4:],['10','15','5']):entry.delete(0,'end');entry.insert(0,value)
next(x for x in allwidgets(seq) if isinstance(x,ttk.Checkbutton) and 'Comparar horizontes' in x.cget('text')).invoke()
next(x for x in allwidgets(seq) if isinstance(x,ttk.Button) and x.cget('text')=='Calcular sequência').invoke()
deadline=time.monotonic()+12
while 'Comparação de horizontes' not in out.get('1.0','end') and time.monotonic()<deadline:
    root.update();time.sleep(.02)
text=out.get('1.0','end');assert 'Lucro incremental esperado: 3.75 Exalted Orb' in text,text
assert '1 adição(ões): lucro médio 1.5 Exalted Orb' in text,text
assert '2 adição(ões): lucro médio 3.75 Exalted Orb' in text,text
assert 'Chance de prejuízo: 0.0000%' in text,text
entries[-1].delete(0,'end');root.update();assert not out.get('1.0','end').strip()
print('UI: scanner de lucro, comparação de horizontes e invalidação de resultado: OK (fixture simulada)')
app.stop.set();root.destroy()
import logging;logging.shutdown()

temp.cleanup()
