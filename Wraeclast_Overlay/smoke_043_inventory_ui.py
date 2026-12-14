"""Offline GUI: active build -> directional omen / fracture / confirmed essence / cap comparison."""
import os,tempfile,time,tkinter as tk,logging,json
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
from test_leveling_loadout import XML
from test_craft_methods import MethodsTests
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import datahub as dh,build_roulette as br,build_roulette_ui as ru
    root=tk.Tk();app=App(root);root.update();app.import_raw(XML);app.save()
    old=app.current;game,league,_=json.loads(old);assert game=='PoE 2';ru.activate(app,old,br.candidates(app.db['profiles'],game,league)[0]);root.update()
    fixture=MethodsTests();fixture.setUp();stamp=time.time()-10
    for k,v in [('bases',fixture.b),('mods',fixture.m)]:
        url=dh.catalog(game)[k];app.hcache.write(url,dict(url=url,kind=k,checked=stamp,fetched=stamp,data=v))
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    click(app.tabs['intel'],'Craft por objetivo PoB');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Craft por objetivo'))
    texts=[c for c in children(w) if isinstance(c,tk.Text)];texts[1].insert('1.0','c;1');texts[2].insert('1.0','B;70;a,b;1;a\nB;70;a;1;magic;Greater Essence of Example;c;2.5')
    entries=[c for c in children(w) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)]
    def setentry(i,v):entries[i].delete(0,'end');entries[i].insert(0,v)
    setentry(3,'1');setentry(6,'8');setentry(7,'Chaos');setentry(8,'1');setentry(9,'5');setentry(10,'2')
    checks=[c for c in children(w) if isinstance(c,ttk.Checkbutton)];checks[0].invoke();checks[1].invoke()
    def wait(msg):
        end=time.monotonic()+12
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if msg in app.get(texts[-1]):return
        raise AssertionError(app.get(texts[-1]))
    click(w,'Planejar craft');wait('chance acumulada');result=app.get(texts[-1]);assert 'Omen of Sinistral Exaltation' in result;assert 'Fratura declarada: a' in result;assert 'Preparação Magic → Rare' in result
    inventory=Path(d)/'stash.json';inventory.write_text(json.dumps(dict(schema_version=1,game=game,league=league,source='Fixture',items=[dict(id='1',kind='exchange',name='Exalted Orb',quantity=2,category='Currency')])))
    with patch('craft_target_ui.filedialog.askopenfilename',return_value=str(inventory)),patch('craft_target_ui.messagebox.askyesno',return_value=True):click(w,'Conferir materiais no stash…')
    wait('CENÁRIO COM COMPRA PRONTA');result=app.get(texts[-1]);assert 'Greater Essence of Example: até 1 | estoque informado 0 | faltam até 1' in result;assert 'Exalted Orb: até 1 | estoque informado 2 | faltam até 0' in result;assert 'chance acumulada' in result;assert 'DESEMBOLSO ESTIMADO' in result;assert 'Desembolso médio' in result;assert 'custo econômico médio' in result;assert 'desembolso médio total' in result;assert 'estoque utilizado (valor médio)' in result;assert 'Primeira escolha: Alternativa' in result;assert 'sem ranking parcial' not in result;assert 'LISTA DE COMPRAS CONDICIONAL' in result;assert 'Chance inclui compra' in result
    setentry(6,'9');click(w,'Conferir materiais no stash…');assert 'COBERTURA DE MATERIAIS' not in app.get(texts[-1]);assert any('Calcule Planejar craft' in c.cget('text') for c in children(w) if isinstance(c,ttk.Label));assert app.raw_pob==XML
    app.stop.set();root.destroy();logging.shutdown()
print('Craft inventory coverage UI OK')
