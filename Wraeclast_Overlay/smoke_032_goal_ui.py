"""Offline roulette -> PoB -> proposed stats -> confirmed solver."""
import os,tempfile,time,tkinter as tk,logging,json
from pathlib import Path
from tkinter import ttk
from test_leveling_loadout import XML
from test_craft_target import TargetTests
from test_craft_goal_import import rule
import craft_target_ui as ui
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import datahub as dh,build_roulette as br,build_roulette_ui as ru
    xml=XML.replace('Endgame Wand\nWand','Example Bow\nB\nImplicits: 1\n99 increased x\n1 increased x\n+1 y')
    root=tk.Tk();app=App(root);root.update();app.import_raw(xml);app.save()
    old=app.current;game,league,_=json.loads(old);ru.activate(app,old,br.candidates(app.db['profiles'],game,league)[0]);root.update()
    fixture=TargetTests();fixture.setUp();stamp=time.time()-10
    for k,v in [('bases',fixture.b),('mods',fixture.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    rules=Path(d)/'stat_translations.json';rules.write_text(json.dumps([rule(['x'],'{0} increased x'),rule(['y'],'{0} y',['+#'])]))
    ui.filedialog.askopenfilename=lambda **kw:str(rules);ui.messagebox.askyesno=lambda *a,**kw:True
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Craft por objetivo PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Craft por objetivo'))
    texts=[c for c in children(w) if isinstance(c,tk.Text)]
    def wait(msg):
        end=time.monotonic()+8
        while time.monotonic()<end:
            root.update();time.sleep(.03)
            if msg in app.get(texts[-1]):return
        raise AssertionError(app.get(texts[-1]))
    click(w,'Traduzir item PoB…');wait('Proposta parcial de metas');assert not app.get(texts[1]).strip()
    click(w,'Aplicar metas propostas');assert app.get(texts[1]).strip()=='x;1\ny;1'
    click(w,'Buscar bases compatíveis');wait('ilvl >= 1')
    texts[2].insert('1.0','B;70;a;2')
    entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    def setentry(i,v):entries[i].delete(0,'end');entries[i].insert(0,v)
    setentry(3,'1');idx=6 if game=='PoE 2' else 5;setentry(idx,'8');setentry(idx+1,'Chaos');setentry(idx+2,'2')
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke()
    from offer_session import session
    from test_market_comparables import fixture as market_fixture,RAW
    doc=market_fixture();doc.update(game=game,league=league,unit='Chaos',observed_at=time.time()-1)
    for offer in doc['offers']:offer.update(item_text=RAW.replace('Iron Ring','B'),unit='Chaos')
    market_path=Path(d)/'offers.json';market_path.write_text(json.dumps(doc));session(app).import_snapshot(app.current,game,league,market_path,True)
    click(w,'Bases em ofertas');wait('1 textos distintos elegíveis');assert '1 Chaos' in app.get(texts[-1]);click(w,'Planejar craft');wait('chance acumulada');assert app.raw_pob==xml
    app.stop.set();root.destroy();logging.shutdown()
print('Goal import UI OK: roulette, translated preview, explicit confirmation, finite-budget retry')
