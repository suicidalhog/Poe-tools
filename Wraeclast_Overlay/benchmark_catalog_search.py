"""Compare repeated ordinary catalog search, synthetic local data only."""
import json, tempfile, time, statistics, tracemalloc, gc
import datahub as dh

def bench():
    url='https://example.test/mods'; data={str(i):{'name':f'Equipment {i}','stats':[f'property {i*j}' for j in range(24)]} for i in range(12000)}
    query='equipment 11999';results={}
    with tempfile.TemporaryDirectory() as d:
        c=dh.Cache(d);c.write(url,{'url':url,'kind':'mods','checked':1,'fetched':1,'data':data});del data
        expected=tuple(dh.search_records('mods',c.read(url)['data'],query));assert len(expected)==1
        def old():return (1,tuple(dh.search_records('mods',c.read(url)['data'],query)))
        def new():return c.search_local(url,'mods',query)
        for label,fn in [('cold_new',new),('legacy_repeat',old),('memo_repeat',new)]:
            repeats=1 if label=='cold_new' else 7;times=[];peaks=[]
            for _ in range(repeats):
                gc.collect();t=time.perf_counter();assert fn()==(1,expected);times.append((time.perf_counter()-t)*1000)
                # Separate allocation measurement; avoid timing tracemalloc overhead.
                
                if label=='cold_new':c.search_memo.invalidate(url)
                gc.collect();tracemalloc.start();assert fn()==(1,expected);_,peak=tracemalloc.get_traced_memory();tracemalloc.stop();peaks.append(peak)
            results[label]={'median_ms':round(statistics.median(times),4),'median_peak_python_bytes':statistics.median(peaks),'repeats':repeats}
        results['retained_estimated_bytes']=c.search_memo.bytes
        results['gzip_bytes']=c.path(url).stat().st_size
    return {'scope':'synthetic offline; repeated identical query, not arbitrary new search; Python allocations, not process RSS or physical I/O','records':12000,'results':results}
if __name__=='__main__':print(json.dumps(bench(),indent=2))
