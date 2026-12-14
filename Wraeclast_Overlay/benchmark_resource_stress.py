"""Synthetic workload, isolated profile, same procedure on legacy/current versions.
No gameplay, GPU or physical SSD measurement; RSS is sampled working set.
"""
import argparse,json,os,time,tempfile,sys,logging
from pathlib import Path
from unittest.mock import patch
from benchmark_overlay import rss_bytes

def measure(mode=None,seconds=5):
    with tempfile.TemporaryDirectory(prefix='wr_stress_') as d:
        os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
        if mode:
            (Path(d)/'profiles.json').write_text(json.dumps({'profiles':{},'appearance':{'mode':mode}},ensure_ascii=False),encoding='utf-8')
        start=time.perf_counter();import tkinter as tk
        from overlay import App,CONFIG
        counts={}
        def track(name,fn):
            def wrapper(self,*args,**kw):
                counts[name]=counts.get(name,0)+1;return fn(self,*args,**kw)
            return wrapper
        for name in ('poll','tick','lvtick','companion_tick','htick','htick_once'):
            setattr(App,name,track(name,getattr(App,name)))
        root=tk.Tk();app=App(root);root.update();startup=time.perf_counter()-start;initial=rss_bytes();counts.clear()
        wall=time.perf_counter();cpu=time.process_time();root.after(seconds*1000,root.quit);root.mainloop()
        elapsed=time.perf_counter()-wall;used=time.process_time()-cpu;idle=dict(counts)
        # Reports differ, and are replaced through the production UI helper.
        report=''.join(f'Row {i:04d} '+('a'*115)+'\n' for i in range(1024));before=rss_bytes();t=time.perf_counter()
        for i in range(48):app.put(app.itemout,f'{i:03d}\n'+report)
        root.update_idletasks();report_seconds=time.perf_counter()-t;after=rss_bytes();undo=bool(int(root.tk.call(app.itemout._w,'edit','canundo')))
        # Build a ~2 MiB database of synthetic notes and measure unchanged saves.
        for i in range(32):app.db['profiles'][json.dumps(['PoE 2','Standard',f'Test {i}'])]={'notes':('0123456789abcdef'*4096)}
        assert app.save();size=CONFIG.stat().st_size;stat=CONFIG.stat().st_mtime_ns
        reads=[0];original=Path.read_text
        def read(path,*args,**kwargs):
            if path==CONFIG:reads[0]+=1
            return original(path,*args,**kwargs)
        t=time.perf_counter()
        with patch.object(Path,'read_text',read):
            for _ in range(8):assert app.save()
        save_seconds=time.perf_counter()-t
        assert CONFIG.stat().st_mtime_ns==stat
        app.stop.set();root.destroy();logging.shutdown()
        return {'scope':'synthetic isolated Linux/Windows native UI; no game, GPU, external engines or real user data','mode':mode or 'default','platform':sys.platform,'startup_seconds':round(startup,4),'initial_rss_bytes':initial,'idle_seconds':round(elapsed,4),'idle_cpu_percent_one_core':round(used/elapsed*100,4),'idle_callbacks':idle,'report_replacements':48,'report_bytes':len(report.encode()),'report_seconds':round(report_seconds,4),'report_rss_before':before,'report_rss_after':after,'report_undo_retained':undo,'profile_bytes':size,'unchanged_saves':8,'unchanged_save_seconds':round(save_seconds,4),'profile_read_text_calls':reads[0],'profile_mtime_unchanged':True}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['Econômico','Equilibrado','Responsivo']);p.add_argument('--seconds',type=int,default=5);a=p.parse_args()
    if not 1<=a.seconds<=30:p.error('Intervalo 1–30')
    print(json.dumps(measure(a.mode,a.seconds),ensure_ascii=True))
