"""Isolated offline UI benchmark. Measures this process, not gameplay or system-wide use."""
import argparse,json,os,sys,time,tempfile
from pathlib import Path


def rss_bytes():
    if sys.platform=='win32':
        import ctypes as c
        from ctypes import wintypes as w
        class Counters(c.Structure):
            _fields_=[('cb',w.DWORD),('PageFaultCount',w.DWORD)]+[(n,c.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
        kernel=c.WinDLL('kernel32',use_last_error=True);api=c.WinDLL('psapi',use_last_error=True)
        kernel.GetCurrentProcess.restype=w.HANDLE;api.GetProcessMemoryInfo.argtypes=(w.HANDLE,c.POINTER(Counters),w.DWORD);api.GetProcessMemoryInfo.restype=w.BOOL
        row=Counters();row.cb=c.sizeof(row)
        return int(row.WorkingSetSize) if api.GetProcessMemoryInfo(kernel.GetCurrentProcess(),c.byref(row),row.cb) else None
    if sys.platform.startswith('linux'):
        try:
            with open('/proc/self/statm',encoding='ascii') as f:return int(f.read().split()[1])*os.sysconf('SC_PAGE_SIZE')
        except (OSError,ValueError,IndexError):pass
    return None


def measure(seconds=5):
    if not 1<=seconds<=30:raise ValueError('Duração inválida')
    with tempfile.TemporaryDirectory(prefix='wr_benchmark_') as d:
        os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=str(Path(d)/'WraeclastOverlay'),WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
        start=time.perf_counter()
        import tkinter as tk
        from overlay import App
        root=tk.Tk();app=App(root);root.update()
        startup=time.perf_counter()-start;initial=rss_bytes();samples=[];wall=time.perf_counter();cpu=time.process_time()
        def sample():
            value=rss_bytes()
            if value is not None:samples.append(value)
            if time.perf_counter()-wall>=seconds:root.quit()
            else:root.after(250,sample)
        root.after(0,sample)
        try:root.mainloop();elapsed=time.perf_counter()-wall;used=time.process_time()-cpu
        finally:app.stop.set();root.destroy()
        import logging;logging.shutdown()
        return dict(scope='isolated fresh profile; offline; no game or external engines; hotkeys disabled',platform=sys.platform,initialization_seconds=round(startup,4),sample_seconds=round(elapsed,4),cpu_percent_one_logical_core=round(100*used/elapsed,4),initial_rss_bytes=initial,peak_sampled_rss_bytes=max(samples) if samples else None,final_rss_bytes=samples[-1] if samples else None,tabs=len(app.tabs))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seconds',type=int,default=5);a=p.parse_args();print(json.dumps(measure(a.seconds),ensure_ascii=True))
