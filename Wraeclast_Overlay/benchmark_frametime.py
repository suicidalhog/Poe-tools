"""Reproducible synthetic memory and throughput measurement; no real capture."""
from pathlib import Path
import json,tempfile,time,tracemalloc
import frametime as ft

def run(n=100000):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'synthetic.csv'
        with p.open('w',encoding='utf-8',newline='\n') as f:
            f.write('Application,ProcessID,SwapChainAddress,MsBetweenPresents\n')
            for i in range(n):f.write(f'poe.exe,1,0x1,{50 if i%100==0 else 16.0}\n')
        start=time.perf_counter();result=ft.analyze(p);elapsed=time.perf_counter()-start
        tracemalloc.start()
        try:
            traced=ft.analyze(p);_,peak=tracemalloc.get_traced_memory()
        finally:tracemalloc.stop()
        assert traced==result
        return {'synthetic':True,'rows':n,'input_bytes':p.stat().st_size,'elapsed_seconds':elapsed,'peak_python_allocations_bytes':peak,'result':result}
if __name__=='__main__':print(json.dumps(run(),indent=2))
