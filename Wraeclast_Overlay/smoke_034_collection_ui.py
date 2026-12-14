"""Explicit authorized fixture import -> clipboard -> ready price -> stash/craft reuse."""
import os,tempfile,time,tkinter as tk,logging,json
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
from test_leveling_loadout import XML
from test_craft_target import TargetTests
from test_market_comparables import RAW,fixture
from test_valuation_recipe import BASE
from test_stash_review import doc,item
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from smart_loot_ui import open_review
    from stash_review_ui import open_stash
    from craft_target_ui import open_target
    import datahub as dh
    root=tk.Tk();app=App(root);root.update();app.import_raw(XML);root.update();game,league=app.qscope();stamp=time.time()-10
    sample=fixture();sample.update(game=game,league=league,observed_at=stamp,unit='Chaos')
    for row in sample['offers']:row['unit']='Chaos'
    sample['offers'] += [dict(id='b'+str(i),item_text=BASE,unit='Chaos',price=1,quantity=1,available=True) for i in range(5)]
    path=Path(d)/'offers.json';path.write_text(json.dumps(sample))
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    def wait(w,msg):
        end=time.monotonic()+12
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if msg in app.get(texts(w)[-1]):return
        raise AssertionError(app.get(texts(w)[-1]))
    app.put(app.lootraw,RAW);review=open_review(app);root.update()
    with patch('smart_loot_ui.filedialog.askopenfilename',return_value=str(path)),patch('smart_loot_ui.messagebox.askyesno',return_value=True):click(review,'Importar coleta de ofertas')
    assert 'mediana 3 Chaos' in app.get(texts(review)[-1]),app.get(texts(review)[-1])
    review.destroy();root.clipboard_clear();root.clipboard_append(BASE);app.qclip();root.update();assert 'mediana 1 Chaos' in app.get(app.lootout),app.get(app.lootout)
    inventory=Path(d)/'stash.json';data=doc(item('a',RAW),item('b',RAW.replace('+100','+101')),league=league);data['game']=game;inventory.write_text(json.dumps(data))
    sw=open_stash(app);root.update()
    with patch('stash_review_ui.filedialog.askopenfilename',return_value=str(inventory)):click(sw,'Importar JSON')
    next(c for c in children(sw) if isinstance(c,ttk.Checkbutton)).invoke();click(sw,'Analisar stash');wait(sw,'Equipamentos: soma de medianas de anúncios 3 Chaos');sw.destroy()
    f=TargetTests();f.setUp()
    for k,v in [('bases',f.b),('mods',f.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    w=open_target(app);root.update();ts=texts(w);ts[1].insert('1.0','x;1\ny;1');ts[2].insert('1.0','B;70;a;2')
    entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    def setentry(i,v):entries[i].delete(0,'end');entries[i].insert(0,v)
    idx=6 if game=='PoE 2' else 5;setentry(3,'1');setentry(idx,'8');setentry(idx+1,'Chaos');setentry(idx+2,'2')
    root.clipboard_clear();root.clipboard_append(RAW)
    with patch('craft_target_ui.messagebox.askyesno',return_value=True):click(w,'Preço pronto do item copiado')
    assert entries[idx+3].get()=='3',entries[idx+3].get()
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();click(w,'Planejar craft');wait(w,'Compra pronta informada: 3');assert 'mediana de 5 anúncios exatos' in app.get(ts[-1])
    assert app.raw_pob==XML
    app.stop.set();root.destroy();logging.shutdown()
print('Shared offers UI OK: explicit import, clipboard, stash, ready-price craft comparison')
