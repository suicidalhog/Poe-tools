"""Offline fixtures for independent market sync, materials and Low Resource Mode."""
import os,tempfile,time,tkinter as tk,json
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ['LOCALAPPDATA']=d;os.environ['WRAECLAST_OFFLINE']='1'
    from overlay import App
    root=tk.Tk();app=App(root);root.update();game,league,_=json.loads(app.current)
    category='Essences' if game=='PoE 2' else 'Essence';stamp=time.time()-5;calls=[]
    app.db['datahub']={'auto':False,'auto_market':False,'market_minutes':60,'backend':'https://example.test'}
    app.hbackend.set('https://example.test');app.hcategory.set(category)
    def fake(url,kind,ttl,headers=None):
        calls.append(url);assert '/api/economy/' in url,url
        if kind=='leagues':data=[{'id':'fixture','name':league}]
        else:
            name,price=('Fixture Essence',5) if 'type='+category in url else ('Exalted Orb',2)
            data={'core':{'primary':'Chaos','items':[{'id':'item','name':name}]},'lines':[{'id':'item','primaryValue':price}]}
        return {'data':data,'fetched':stamp},'fixture'
    app.hcache.get=fake
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    os.environ.pop('WRAECLAST_OFFLINE');click(app.tabs['market'],'Atualizar preços')
    deadline=time.monotonic()+5
    while app.hbusy and time.monotonic()<deadline:root.update();time.sleep(.02)
    assert not app.hbusy and len(calls)==3 and 'Histórico: 2 novos registros' in app.get(app.hsummary)
    click(app.tabs['market'],'Custo de currencies');w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'custo de currencies' in c.title());texts=[c for c in children(w) if isinstance(c,tk.Text)];app.put(texts[0],f'Exalted Orb; 2\n{category}; Fixture Essence; 3');click(w,'Calcular');assert 'Total estimado: 19 Chaos' in app.get(texts[1]),app.get(texts[1]);w.destroy()
    # Verify auto market-only route without real requests, and Low Resource Mode disables both.
    app.hmarketauto.set(True);app.hlast=0;app.htick_once();deadline=time.monotonic()+5
    while app.hbusy and time.monotonic()<deadline:root.update();time.sleep(.02)
    assert len(calls)==6 and not app.hbusy
    click(app.tabs['companion'],'Modo leve');assert not app.hmarketauto.get() and not app.henabled.get() and not app.db['datahub']['auto_market']
    os.environ['WRAECLAST_OFFLINE']='1';assert len(app.tabs)==18;app.stop.set();root.destroy()
    import logging;logging.shutdown()
print('UI: preços independentes, cesta de materiais, auto e modo leve OK (fixtures)')
