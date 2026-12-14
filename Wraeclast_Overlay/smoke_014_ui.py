"""Fixture-only UI: item handoff, roll similarity, budget and materials scenario."""
import os,tempfile,time,json,tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    from test_market_comparables import RAW
    from test_item_valuation import mixed
    from test_valuation_recipe import BASE
    root=tk.Tk();app=App(root);root.update();game,league=app.qscope();stamp=time.time()-10
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def window(title):return next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and title in c.title())
    def texts(w):return [c for c in children(w) if isinstance(c,tk.Text)]
    def confirm(w):next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();root.update()
    app.put(app.lootraw,RAW.replace('Doom Spiral','Old Name'));click(app.qtabs['loot'],'Smart Loot + preços');w=window('Smart Loot');app.put(texts(w)[0],RAW);root.update();click(w,'Comparáveis JSON');v=window('Comparáveis —');assert app.get(texts(v)[0])==RAW
    data=mixed([90,95,101,105,110]);data.update(game=game,league=league,observed_at=stamp);data['offers'] += [dict(id='base'+str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)]
    p=Path(d)/'offer.json';p.write_text(json.dumps(data))
    with patch('comparable_ui.filedialog.askopenfilename',return_value=str(p)):click(v,'Selecionar JSON')
    confirm(v);click(v,'Rolls próximos');assert 'Mediana descritiva dos próximos: 12 Divine' in app.get(texts(v)[-1]),app.get(texts(v)[-1]);click(v,'Salvar revisão');assert len(app.qprofile()['qol_queue'])==1
    entries=[c for c in children(v) if isinstance(c,ttk.Entry) and not isinstance(c,ttk.Combobox)];entries[-2].insert(0,'2');entries[-1].insert(0,'4');click(v,'Comparar orçamento');assert 'mediana exata fora' in app.get(texts(v)[-1])
    app.market_history.record(game,league,'fixture','fixture-source',[dict(name='Exalted Orb',category='Currency',unit='Divine',price=.2,fetched=stamp)])
    click(v,'Custo de aquisição + materiais');r=window('Custo de aquisição + materiais');ts=texts(r);app.put(ts[0],BASE);app.put(ts[1],'Exalted Orb; 2');next(c for c in children(r) if isinstance(c,ttk.Entry)).insert(0,'2');root.update();confirm(r);click(r,'Calcular custo');assert 'UMA tentativa: 1.4 Divine' in app.get(ts[-1]),app.get(ts[-1]);click(r,'Salvar cenário');assert len(app.qprofile()['qol_queue'])==2
    assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: item correto, rolls próximos, orçamento, materiais e fila OK (fixtures)')
