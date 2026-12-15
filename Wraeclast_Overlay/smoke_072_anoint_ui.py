import json, logging, os, tempfile, time, tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import anoint_planner_ui as ui
    from anoint_planner import CATEGORIES
    from market_quotes import configured_source
    r=tk.Tk();app=App(r);r.update()
    game,league,_=json.loads(app.current);cat=CATEGORIES[game];now=time.time()-1
    app.market_history.record(game,league,'fixture-league',configured_source(app) or 'fixture-source',[
        {'category':cat,'name':'A','unit':'Chaos','price':2,'fetched':now},
        {'category':cat,'name':'B','unit':'Chaos','price':4,'fetched':now}])
    p=Path(d)/'recipe.json';p.write_text(json.dumps({'schema':1,'game':game,'patch':'fixture','source':'synthetic','recipes':[{'notable':'Example','ingredients':['A','B','A']}]}),encoding='utf-8')
    def widgets(w,kind):
        return [x for child in w.winfo_children() for x in ([child] if isinstance(child,kind) else [])+widgets(child,kind)]
    w=ui.open_anoint(app);r.update();entries=widgets(w,ttk.Entry);patch_entry=next(x for x in entries if not isinstance(x,ttk.Combobox));patch_entry.insert(0,'fixture')
    widgets(w,ttk.Checkbutton)[0].invoke()
    buttons={b.cget('text'):b for b in widgets(w,ttk.Button)}
    with patch.object(ui.filedialog,'askopenfilename',return_value=str(p)):buttons['Importar receitas'].invoke()
    buttons['Calcular custo'].invoke();out=widgets(w,tk.Text)[0];s=out.get('1.0','end');assert 'Total estimado: 8 Chaos' in s,s
    patch_entry.delete(0,'end');patch_entry.insert(0,'other');buttons['Calcular custo'].invoke();assert 'Importe catálogo primeiro' in out.get('1.0','end')
    w.destroy();app.stop.set();r.destroy();logging.shutdown()
print('Anoint UI + real SQLite history fixture passed')
