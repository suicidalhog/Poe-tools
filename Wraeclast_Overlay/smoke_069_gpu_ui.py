import logging,os,tempfile,time,tkinter as tk
from tkinter import ttk
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import gpu_monitor_ui as ui
    r=tk.Tk();app=App(r);r.update()
    def find(w,cls,text=None):
        for x in w.winfo_children():
            if isinstance(x,cls) and (text is None or x.cget('text')==text):return x
            y=find(x,cls,text)
            if y is not None:return y
    w=ui.open_gpu(app);assert ui.open_gpu(app) is w
    out=find(w,tk.Text);assert 'Nenhuma coleta' in out.get('1.0','end')
    with patch.object(ui.gm,'snapshot',return_value={'devices':[ui.gm.row('fixture','driver',42,None,1048576)],'notes':[]}) as snap:
        find(w,ttk.Button,'Medir GPU').invoke();end=time.monotonic()+5
        while '42%' not in out.get('1.0','end') and time.monotonic()<end:r.update();time.sleep(.02)
        assert '42%' in out.get('1.0','end');snap.assert_called_once_with(False)
    w.destroy();r.update();assert app.gpu_window is None and app.workers.available()
    app.stop.set();r.destroy();logging.shutdown()
print('GPU snapshot native dialog passed')
