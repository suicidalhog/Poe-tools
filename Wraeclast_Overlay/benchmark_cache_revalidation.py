"""Compare old full-write 304 and metadata-only path; local synthetic data."""
import argparse,hashlib,json,random,tempfile,time,tracemalloc,statistics
from pathlib import Path
from urllib.error import HTTPError
import datahub as dh,storage

def bench(repeats=5):
    rng=random.Random(64);url='https://example.test/catalog'
    data={str(i):{'name':'Equipment '+str(i),'stats':[rng.getrandbits(64) for _ in range(30)]} for i in range(12000)}
    orig={'schema_version':1,'kind':'mods','url':url,'checked':1,'fetched':1,'etag':'fixture','data':data}
    report={}
    with tempfile.TemporaryDirectory() as tmp:
        for mode in ('legacy_full_write','metadata_only'):
            cache=dh.Cache(Path(tmp)/mode,lambda u,h:(_ for _ in ()).throw(HTTPError(u,304,'not modified',{},None)))
            cache.write(url,orig);p=cache.path(url);original_hash=hashlib.sha256(p.read_bytes()).hexdigest();timings=[];written=[]
            for _ in range(repeats):
                t=time.perf_counter()
                if mode=='legacy_full_write':
                    row=cache.read(url);row['checked']=time.time();cache.write(url,row);n=p.stat().st_size
                else:
                    row,status=cache.get(url,'mods',0);assert status=='revalidado (304)';n=cache._sidecar(p).stat().st_size
                timings.append((time.perf_counter()-t)*1000);written.append(n);assert row['data']==data and row['fetched']==1
            report[mode]={'median_ms':round(statistics.median(timings),3),'median_payload_bytes_written':statistics.median(written),'payload_sha_unchanged':hashlib.sha256(p.read_bytes()).hexdigest()==original_hash}
        # Isolate backup-copy allocation, not total profile save or OS disk traffic.
        source=Path(tmp)/'profile';source.write_bytes(b'x'*(12*1024*1024));dest=Path(tmp)/'backup'
        for mode,copy in [('legacy_backup',lambda:storage.atomic_bytes(dest,source.read_bytes())),('stream_backup',lambda:storage.atomic_copy(source,dest,storage.file_signature(source)))]:
            tracemalloc.start();t=time.perf_counter();copy();elapsed=time.perf_counter()-t;_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
            assert dest.stat().st_size==source.stat().st_size
            report[mode]={'peak_python_bytes':peak,'ms':round(elapsed*1000,3),'file_bytes':dest.stat().st_size}
    return {'scope':'synthetic offline; logical file bytes, not physical SSD writes; isolated backup copy, not whole-app memory','records':len(data),'repeats':repeats,'results':report}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repeats',type=int,default=5);a=p.parse_args();print(json.dumps(bench(a.repeats),indent=2))
