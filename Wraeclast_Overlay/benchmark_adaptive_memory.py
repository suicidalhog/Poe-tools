"""Synthetic solver load; not a real catalog or game benchmark."""
import json,time,tracemalloc,hashlib
from craft_adaptive import solve

def measure():
    def mod(side,key):return dict(name=key,domain='item',generation_type=side,required_level=1,groups=[key],is_essence_only=False,spawn_weights=[{'tag':'ring','weight':100}],generation_weights=[],adds_tags=[],stats=[{'id':key,'min':1,'max':1}])
    mods={f'm{i}':mod('prefix' if i%2==0 else 'suffix',f'm{i}') for i in range(12)}
    bases={'B':dict(name='Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
    args=dict(bases=bases,mods=mods,base='B',ilvl=70,existing=['m0','m1'],required=['m10','m11'],forbidden=[],protected=['m0'],actions=['add','remove','replace'],costs={'add':1,'remove':1,'replace':1},budget=3,game='PoE 2',confirmed=True,horizon=3,max_states=5000,max_edges=100000,timeout=30)
    start=time.perf_counter();plain=solve(**args);elapsed=time.perf_counter()-start
    tracemalloc.start();start=time.perf_counter();traced=solve(**args);trace_seconds=time.perf_counter()-start;_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    assert plain==traced
    return {'mods':len(mods),'horizon':3,'states':plain.recipe.states,'edges':plain.transitions,'chance':str(plain.recipe.probability),'result_sha256':hashlib.sha256(repr(plain).encode()).hexdigest(),'seconds':round(elapsed,4),'traced_seconds':round(trace_seconds,4),'peak_traced_bytes':peak}
if __name__=='__main__':print(json.dumps(measure()))
