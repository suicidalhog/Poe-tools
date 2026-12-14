import os,tempfile,threading,time,tkinter as tk,logging
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,CONFIG
    import performance as perf,storage
    root=tk.Tk();app=App(root);root.update()
    assert app.apply_preferences({'mode':'Responsivo','palette':'Grafite'})
    app.henabled.set(True);app.hmarketauto.set(True);app.gaming.set(True);app.set_gaming()
    assert app.policy==perf.GAMING_POLICY and app.henabled.get() and app.hmarketauto.get()
    assert app.apply_preferences({'mode':'Econômico','palette':'Grafite'}) and app.policy==perf.GAMING_POLICY
    assert storage.read_db(CONFIG)['appearance']['mode']=='Econômico'
    with patch.dict(os.environ,{'WRAECLAST_OFFLINE':'0'}),patch.object(app,'hstart') as sync:
        app.htick_once();sync.assert_not_called()
        app.gaming.set(False);app.set_gaming();assert app.policy==perf.POLICIES['Econômico'];app.htick_once();sync.assert_called_once()
    hold=threading.Event();t=app.workers.start('fixture',lambda:hold.wait(3))
    app.hquery.set('test');app.hsearch();assert 'andamento' in app.hmessage.get()
    hold.set();t.join(3);assert app.workers.available()
    app.show_diag();assert 'Workers:' in app.get(app.diagout)
    app.stop.set();root.destroy();logging.shutdown()
print('Gaming session override, sync suspension, admission, recovery and diagnostic passed')
