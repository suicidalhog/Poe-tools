"""Fixture blueprint -> experimental XML -> roulette without changing active PoB."""
import os,tempfile,tkinter as tk,json,logging,time,zipfile
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from test_craft_item_generation import reference
from test_craft_target import TargetTests
from test_craft_goal_import import rule
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import datahub as dh
    root=tk.Tk();app=App(root);root.update();raw=reference();app.import_raw(raw);app.save();scope=app.current;game,league,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    t=TargetTests();t.setUp();stamp=time.time()-1
    for k,v in [('bases',t.b),('mods',t.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    rules=Path(d)/'translations.json';rules.write_text(json.dumps([rule(['x'],'{0} increased x'),rule(['y'],'{0} y',['+#'])]),encoding='utf-8')
    click(app.tabs['intel'],'Craft por objetivo PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Craft por objetivo'))
    texts=[c for c in children(w) if isinstance(c,tk.Text)];texts[1].insert('1.0','x;1\ny;1');texts[2].insert('1.0','B;70;a;2');before=app.get(texts[2]);entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    def setentry(i,v):entries[i].delete(0,'end');entries[i].insert(0,v)
    setentry(0,'B');setentry(2,'70');next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke()
    with patch('craft_target_ui.filedialog.askopenfilename',return_value=str(rules)),patch('craft_target_ui.messagebox.askyesno',return_value=True):click(w,'Gerar itens PoB…')
    end=time.monotonic()+10
    while time.monotonic()<end:
        root.update();time.sleep(.04)
        if '2 itens distintos' in app.get(texts[-1]):break
    else:raise AssertionError(app.get(texts[-1]))
    dest=Path(d)/'variants.zip'
    with patch('craft_target_ui.filedialog.asksaveasfilename',return_value=str(dest)):click(w,'Exportar itens em lote XML')
    with zipfile.ZipFile(dest) as z:
        assert len(json.loads(z.read('manifest.json'))['candidates'])==3;assert b'Wraeclast Experimental' in z.read('candidate_02.xml')
    with patch('craft_target_ui.messagebox.askyesno',return_value=True):click(w,'Salvar itens na roleta')
    assert len([p for p in app.db['profiles'].values() if p.get('experimental_origin')])==2
    assert app.raw_pob==raw and app.current==scope and app.get(texts[2])==before
    click(w,'Avaliar lote de itens');vw=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Build Engineering'));vo=next(c for c in children(vw) if isinstance(c,tk.Text));assert app.get(vo).count('DPS/EHP desconhecidos')==3;vw.destroy()
    setentry(2,'71');new=Path(d)/'stale.zip'
    with patch('craft_target_ui.filedialog.asksaveasfilename',return_value=str(new)):click(w,'Exportar itens em lote XML')
    assert not new.exists()
    app.stop.set();root.destroy();logging.shutdown()
print('Generated minimum-roll PoB items, ZIP export, roulette and stale-context rejection OK')
