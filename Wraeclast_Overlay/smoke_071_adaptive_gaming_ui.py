import os,tempfile,tkinter as tk,logging,json
from pathlib import Path
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,CONFIG
    import performance as perf,storage
    root=tk.Tk();app=App(root);root.update()
    assert app._lv_id is None and not app.logwatch
    app.gaming.set(True);app.set_gaming();root.withdraw();root.update()
    # Drive the actual callback deterministically, without waiting for timers.
    for _ in range(8):
        root.after_cancel(app._poll_id);app.poll()
    assert app._poll_delay==(1000 if os.name=='nt' else 2000),app._poll_delay
    app.hotq.put(('hotstatus',[]));root.after_cancel(app._poll_id);app.poll()
    assert app.queue_adaptive.idle_cycles==0 and app._poll_delay==750
    root.deiconify();root.update()
    assert app.queue_adaptive.idle_cycles==0
    p=Path(d)/'Client.txt';p.write_text('',encoding='utf-8');app.set_client_log(p)
    with patch('progress_ui.messagebox.askyesno',return_value=True):app.lvtoggle()
    assert app.logwatch and app._lv_id is not None
    app.apply_preferences({'mode':'Responsivo','palette':'Grafite'})
    assert app.policy==perf.GAMING_POLICY and app._lv_id is not None
    app.gaming.set(False);app.set_gaming();assert app._poll_delay==100 and app.policy==perf.POLICIES['Responsivo']
    assert storage.read_db(CONFIG)['appearance']['mode']=='Responsivo'
    app.lvtoggle();assert app._lv_id is None and not app.logwatch
    with patch('progress_ui.messagebox.askyesno',return_value=True):app.lvtoggle()
    app.set_client_log(p);assert app._lv_id is None and not app.logwatch
    app.show_diag();assert 'ciclos ociosos:' in app.get(app.diagout)
    app.stop.set();root.destroy();logging.shutdown()
print('Adaptive queue, bounded recovery, active-only Client.txt, persisted preferences passed')
