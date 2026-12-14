"""Named templates, candidate audit, active audit publication, Advisor and roulette."""
import os,tempfile,tkinter as tk,json,logging
from tkinter import ttk
from unittest.mock import patch
from test_build_mix import fixture
from build_requirements import draft,catalog_draft,components
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from unified_advisor_ui import open_unified
    root=tk.Tk();app=App(root);root.update();raw=fixture();app.import_raw(raw);app.save();scope=app.current;game,league,_=json.loads(scope)
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    def window(prefix):return next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith(prefix))
    def check(w):next(c for c in children(w) if isinstance(c,ttk.Checkbutton)).invoke();root.update()
    click(app.tabs['intel'],'Variantes PoB');w=window('Build Engineering');out=next(c for c in children(w) if isinstance(c,tk.Text));click(w,'Templates de build');dialog=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));editor=[c for c in children(dialog) if isinstance(c,tk.Text)][1];doc=json.loads(app.get(editor));doc['recipes']=[dict(name='DPS Candidate',options=['001','003'],tree=None),dict(name='Ring Candidate',options=['002'],tree=None)];app.put(editor,json.dumps(doc));root.update();check(dialog);click(dialog,'Gerar receitas');assert app.get(out).count('DPS/EHP desconhecidos')==3,app.get(out)
    with patch('build_variants_ui.simpledialog.askinteger',return_value=2):click(w,'Requisitos / recursos')
    r=window('Requisitos e recursos');assert not any(c.cget('text')=='Enviar ao Advisor' for c in children(r) if isinstance(c,ttk.Button));check(r);click(r,'Verificar cenário');assert 'desconhecidas' in app.get([c for c in children(r) if isinstance(c,tk.Text)][-1]);r.destroy();root.update()
    advisor=open_unified(app);root.update();click(advisor,'Requisitos / recursos');r=window('Requisitos e recursos');editor=[c for c in children(r) if isinstance(c,tk.Text)][1];doc=json.loads(app.get(editor));doc['attributes']['Level']=10;app.put(editor,json.dumps(doc));root.update();cat=catalog_draft(raw,game);cat['source']='Synthetic fixture';cat['records'][components(raw)[0]['item:Weapon 1']['identity']]['requirements']['Level']=50;p=Path(d)/'requirements.json';p.write_text(json.dumps(cat));
    with patch('build_requirements_ui.filedialog.askopenfilename',return_value=str(p)),patch('build_requirements_ui.messagebox.askyesno',return_value=True):click(r,'Importar requisitos JSON')
    assert json.loads(app.get(editor))['requirements']['item:Weapon 1']['Level']==50;root.update();check(r);click(r,'Enviar ao Advisor');assert 'falta 40' in app.get([c for c in children(r) if isinstance(c,tk.Text)][-1]);click(advisor,'Analisar tudo');assert 'falta 40' in app.get([c for c in children(advisor) if isinstance(c,tk.Text)][-1]);assert app.current==scope and app.raw_pob==raw
    with patch('build_variants_ui.messagebox.askyesno',return_value=True):click(w,'Salvar na roleta')
    assert '2 variantes' in app.get(out),app.get(out);assert len(app.db['profiles'])==3
    app.stop.set();root.destroy();logging.shutdown()
print('Templates, candidate audit, Advisor scope and roulette OK')
