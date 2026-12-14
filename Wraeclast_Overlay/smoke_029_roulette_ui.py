"""Local fixture: entry points, draw, activation, shared build, persistence, cancelled switch."""
import os,tempfile,tkinter as tk,time,json
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk,messagebox
from test_intelligence import xml
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,CONFIG
    import build_roulette as br,build_roulette_ui as ui,intelligence as bi,storage
    root=tk.Tk();app=App(root);root.update();old=app.current;app.import_raw(xml());app.save();orig=app.raw_pob
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    click(app.tabs['items'],'Não sei: girar roleta');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Roleta de builds' in c.title())
    next(c for c in children(w) if isinstance(c,ttk.Checkbutton) and c.cget('text')=='Animação').invoke();click(w,'Comparar 3 opções');pick=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));next(c for c in children(pick) if isinstance(c,ttk.Button) and c.cget('text').startswith('Selecionar ')).invoke();root.update();click(w,'Histórico da sessão');h=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));assert next(c for c in children(h) if isinstance(c,tk.Text)).get('1.0','end').strip();h.destroy();click(w,'Girar roleta');end=time.monotonic()+1
    while time.monotonic()<end:root.update();time.sleep(.015)
    messagebox.askyesno=lambda *a,**kw:True
    click(w,'Usar build sorteada');assert app.current!=old and app.raw_pob==orig;assert app.nb.select()==str(app.tabs['intel']);assert 'Full DPS' in app.get(app.intelout);assert app.build==app.db['profiles'][app.current]['build'];assert app.db['profiles'][old]['raw_pob']==orig;assert storage.read_db(CONFIG)['profiles'][app.current]['raw_pob']==orig
    scope=app.current;g,l,_=json.loads(scope);s=br.candidates(app.db['profiles'],g,l)[0];before=set(app.db['profiles']);original=app.switch;app.switch=lambda:None
    try:ui.activate(app,scope,s);raise AssertionError('cancel should fail')
    except ValueError:pass
    assert set(app.db['profiles'])==before and app.current==scope;app.switch=original
    w=ui.open_roulette(app);a=Path(d)/'another.xml';a.write_text(xml(200));b=Path(d)/'duplicate.txt';b.write_text(xml(200));app.brainpath.set('trusted/local');app.save()
    with patch('build_roulette_ui.filedialog.askopenfilenames',return_value=(str(a),str(b))):click(w,'Importar vários PoBs')
    assert len(app.db['profiles'])==len(before)+1 and app.current==scope and app.raw_pob==orig
    assert len(br.candidates(app.db['profiles'],g,l))==2
    w.destroy()
    s=next(r for r in br.candidates(app.db['profiles'],g,l) if r['id']==bi.snapshot(xml(200))['hash'])
    ui.activate(app,scope,s);assert app.raw_pob==xml(200) and app.brainpath.get()=='trusted/local' and app.current!=scope and not app.logwatch
    assert len(app.tabs)==18;app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: shortlist, animação opcional, histórico e ativação da roleta OK')
