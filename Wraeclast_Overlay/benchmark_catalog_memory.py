"""Synthetic cache write comparison, not real catalog or disk endurance measurement."""
import argparse,gc,json,tempfile,time,tracemalloc
import datahub

def measure(records):
    doc={'url':'https://example.test/catalog','checked':1,'data':{str(i):{'name':f'Item {i}', 'tags':['default','weapon'], 'stats':[{'id':'physical','min':i,'max':i+1}], 'description':'x'*350} for i in range(records)}}
    with tempfile.TemporaryDirectory() as d:
        c=datahub.Cache(d);u=doc['url'];gc.collect();tracemalloc.start();t=time.perf_counter();c.write(u,doc);trace_seconds=time.perf_counter()-t;_,peak=tracemalloc.get_traced_memory();tracemalloc.stop();gc.collect()
        t=time.perf_counter();c.write(u,doc);seconds=time.perf_counter()-t
        assert c.read(u)==doc
        return {'records':records,'json_bytes':len(json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()),'gzip_bytes':c.path(u).stat().st_size,'additional_peak_traced_bytes':peak,'write_seconds':round(seconds,4),'traced_write_seconds':round(trace_seconds,4),'scope':'synthetic cache write; tracemalloc additional Python allocations, not total RSS or physical SSD'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--records',type=int,default=20000);a=p.parse_args();assert 1<=a.records<=40000;print(json.dumps(measure(a.records)))
