import os,tempfile,time,json,tkinter as tk
from pathlib import Path
from tkinter import ttk,filedialog
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_DATA_DIR']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope()
    app.market_history.record(game,league,'fixture','fixture',[dict(name='Divine Orb',category='Currency',price=5,unit='Chaos',fetched=time.time()-2)])
    raw='Rarity: Rare\nTest Ring\nIron Ring\n--------\nItem Level: 80';path=Path(d)/'stash.json';path.write_text(json.dumps(dict(schema_version=1,game=game,league=league,source='fixture',items=[dict(id='a',kind='exchange',quantity=3,category='Currency',name='Divine Orb'),dict(id='b',kind='item',quantity=1,item_text=raw)])))
    filedialog.askopenfilename=lambda **kw:str(path)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.qtabs['loot'],'Stash Analyzer');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Stash Analyzer' in c.title())
    click(w,'Importar JSON');click(w,'Analisar stash');assert any('Confirme' in c.cget('text') for c in children(w) if isinstance(c,ttk.Label))
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Analisar stash');tree=next(c for c in children(w) if isinstance(c,ttk.Treeview));deadline=time.monotonic()+5
    while not tree.get_children() and time.monotonic()<deadline:root.update();time.sleep(.03)
    assert len(tree.get_children())==2;assert tree.item('0')['values'][3]=='15 Chaos';assert tree.item('1')['values'][3]=='N/D'
    tree.selection_set('1');root.update();click(w,'Enviar item ao Loot Inspector');assert app.get(app.lootraw)==raw;assert len(app.tabs)==18
    app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI stash: consentimento, análise assíncrona, subtotal parcial, item desconhecido e envio ao Loot OK')
