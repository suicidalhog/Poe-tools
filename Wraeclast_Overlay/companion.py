"""Independent companion utilities inspired by documented public workflows."""
import math
from progress import stages

def tree_delta(raw, a, b):
    specs=stages(raw)
    if not 0<=a<len(specs) or not 0<=b<len(specs): raise ValueError('Selecione dois estágios')
    x,y=specs[a],specs[b]
    if not x['version'] or x['version']!=y['version']: raise ValueError('Versões de árvore diferentes ou desconhecidas; compare no PoB.')
    if not x['nodes'] or not y['nodes']: raise ValueError('O PoB não contém IDs explícitos em ambos os estágios.')
    s,t=set(x['nodes']),set(y['nodes'])
    return {k:sorted(v,key=int) for k,v in [('add',t-s),('keep',s&t),('remove',s-t)]}

class Splits:
    """Observed area transitions only; monotonic clock; no inferred quest completion."""
    def __init__(self):self.start=None;self.last=None;self.rows=[];self.area=None
    def begin(self,now):self.start=now;self.last=now;self.rows=[];self.area=None
    def enter(self,area,now):
        if self.start is None or not area or area==self.area or now<self.last:return
        self.rows.append((area,now-self.last,now-self.start));self.last=now;self.area=area
        if len(self.rows)>=2000:self.stop()
    def stop(self):self.start=None

def elapsed(seconds):
    n=max(0,int(seconds));return f'{n//3600:02d}:{n//60%60:02d}:{n%60:02d}'

def validate_presets(p):
    v=p.get('companion_presets',[])
    if not isinstance(v,list) or len(v)>50 or any(not isinstance(x,dict) or not isinstance(x.get('name'),str) or not 1<=len(x['name'])<=80 or not isinstance(x.get('query'),str) or not 1<=len(x['query'])<=1000 for x in v):raise ValueError('Presets inválidos')
