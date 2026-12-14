import os,tempfile,time,tkinter as tk,logging
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,DATA
    from resource_monitor_ui import open_monitor
    from demand_poll import DemandPoll
    r=tk.Tk();app=App(r);r.update()
    def find(w,cls,text=None):
        for x in w.winfo_children():
            if isinstance(x,cls) and (text is None or x.cget('text')==text):return x
            y=find(x,cls,text)
            if y is not None:return y
    w=open_monitor(app,DATA);assert open_monitor(app,DATA) is w
    button=find(w,ttk.Button,'Medir recursos (2 s)');out=find(w,tk.Text);assert 'Nenhuma amostra' in out.get('1.0','end')
    button.invoke();end=time.monotonic()+4
    while 'CPU do overlay' not in out.get('1.0','end') and time.monotonic()<end:r.update();time.sleep(.02)
    text=out.get('1.0','end');assert 'CPU do overlay' in text and 'GPU, frametime' in text and 'Volume da pasta' in text
    button.invoke();w.destroy();r.update();assert app.resource_window is None
    # real Tk demand poll: no job while idle, one job while active, cancels on destroy
    w=tk.Toplevel(r);active=[False];calls=[];p=DemandPoll(w,lambda:calls.append(1),lambda:active[0],20)
    p.start();assert p.pending is None;active[0]=True;p.start();assert p.pending is not None;w.destroy();assert p.pending is None and p.closed
    r.update();assert not calls
    app.stop.set();r.destroy();logging.shutdown()
print('Resources explicit sampling, single window, destroy cancellation and demand polling passed')
