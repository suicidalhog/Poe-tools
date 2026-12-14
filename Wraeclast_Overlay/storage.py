"""Atomic profile storage and single-instance guard."""
import json, os, shutil, tempfile, time, math
from pathlib import Path
from lootcraft import validate_qol
from companion import validate_presets

LIMIT=64*1024*1024

def read_db(path):
    if path.stat().st_size>LIMIT: raise ValueError('Arquivo de perfis excede 64 MiB')
    obj=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(obj,dict) or not isinstance(obj.get('profiles'),dict): raise ValueError('Estrutura de perfis inválida')
    if obj.get('game','PoE 2') not in ('PoE 1','PoE 2') or any(not isinstance(obj.get(k,'default'),str) or not obj.get(k,'default').strip() for k in ('league','char')): raise ValueError('Seleção de perfil inválida')
    for k,p in obj['profiles'].items():
        g,l,c=json.loads(k)
        if g not in ('PoE 1','PoE 2') or not all(isinstance(x,str) and x for x in (l,c)) or not isinstance(p,dict): raise ValueError('Perfil inválido')
        validate_qol(p)
        validate_presets(p)
        for key,kind in [('notes',str),('tasks',list),('trades',list),('craftlog',list),('build',dict),('brain',str),('logpath',str),('raw_pob',str),('craft_settings',dict)]:
            if key in p and not isinstance(p[key],kind): raise ValueError('Campo inválido: '+key)
        if any(not isinstance(t,list) or len(t)!=2 or not isinstance(t[0],str) or not isinstance(t[1],bool) for t in p.get('tasks',[])): raise ValueError('Checklist inválido')
        if any(not isinstance(t,str) for t in p.get('trades',[])): raise ValueError('Registro trade inválido')
        for r in p.get('craftlog',[]):
            if not isinstance(r,dict) or not isinstance(r.get('target'),str) or not isinstance(r.get('success'),bool) or not isinstance(r.get('cost'),(int,float)) or not math.isfinite(r['cost']) or r['cost']<0: raise ValueError('Registro craft inválido')
        for key in ('upgrade_unit','farm_unit'):
            if key in p and (not isinstance(p[key],str) or not p[key].strip()): raise ValueError('Moeda inválida')
        for key,limit in [('upgrades',100),('farm',2000)]:
            if not isinstance(p.get(key,[]),list) or len(p.get(key,[]))>limit: raise ValueError('Lista inválida: '+key)
        for e in p.get('upgrades',[]):
            if not isinstance(e,dict) or not all(isinstance(e.get(k),str) for k in ('name','baseline','date')) or not isinstance(e.get('confirmed'),bool) or not isinstance(e.get('cost'),(float,int)) or not math.isfinite(e['cost']) or e['cost']<=0: raise ValueError('Upgrade inválido')
            snap=e.get('snapshot'); stats=snap.get('stats') if isinstance(snap,dict) else None
            if not isinstance(stats,dict) or any(not isinstance(v,(float,int)) or not math.isfinite(v) for v in stats.values()) or not all(isinstance(snap.get(k),str) for k in ('hash','class','asc','level','patch')): raise ValueError('Snapshot inválido')
        for e in p.get('farm',[]):
            if not isinstance(e,dict) or not all(isinstance(e.get(k),str) for k in ('name','date')) or any(not isinstance(e.get(k),(float,int)) or not math.isfinite(e[k]) or e[k]<0 for k in ('minutes','loot','cost')) or e['minutes']<=0: raise ValueError('Sessão farm inválida')
        elapsed=p.get('elapsed',0)
        if not isinstance(elapsed,(int,float)) or not math.isfinite(elapsed) or elapsed<0: raise ValueError('Cronômetro inválido')
        b=p.get('build',{})
        if not isinstance(b.get('slots',{}),dict) or any(not isinstance(v,str) for v in b.get('slots',{}).values()) or not isinstance(b.get('groups',[]),list) or any(not isinstance(v,str) for v in b.get('groups',[])) or not isinstance(b.get('trees',[]),list) or any(not isinstance(t,dict) or any(not isinstance(t.get(k),str) for k in ('title','version','nodes','url')) for t in b.get('trees',[])): raise ValueError('Build armazenada inválida')
    return obj

def load(path):
    if not path.exists(): return {'profiles':{}},''
    try: return read_db(path),''
    except Exception as e:
        backup=path.with_suffix('.bak')
        try:
            db=read_db(backup)
            return db, f'Perfil principal inválido ({e}). Backup carregado; salvamento bloqueado até recuperação explícita.'
        except Exception:
            return {'profiles':{}},f'Perfil principal inválido ({e}). Salvamento bloqueado; arquivo original preservado.'

def atomic_bytes(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)

def atomic_copy(source,destination,expected=None):
    """Copy an existing validated file with bounded buffers and atomic replacement.

    The optional signature guards against ordinary concurrent modifications;
    it is not a filesystem transaction across the two files.
    """
    if expected is not None and file_signature(source)!=expected:raise ValueError('Arquivo de perfis mudou durante o salvamento')
    destination.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=destination.name+'.',suffix='.tmp',dir=destination.parent)
    try:
        with os.fdopen(fd,'wb') as f, source.open('rb') as prior:
            total=0
            while True:
                block=prior.read(65536)
                if not block:break
                total+=len(block)
                if total>LIMIT:raise ValueError('Perfis excedem limite de 64 MiB')
                f.write(block)
            f.flush();os.fsync(f.fileno())
        if expected is not None and file_signature(source)!=expected:raise ValueError('Arquivo de perfis mudou durante o salvamento')
        os.replace(name,destination)
    finally:
        if os.path.exists(name):os.unlink(name)

def save(path,db,backup=True):
    data=json.dumps(db,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')
    if len(data)>LIMIT: raise ValueError('Perfis excedem limite de 64 MiB')
    if path.exists() and backup:
        signature=file_signature(path);read_db(path)
        atomic_copy(path,path.with_suffix('.bak'),signature)
        if file_signature(path)!=signature:raise ValueError('Arquivo de perfis mudou durante o salvamento')
    atomic_bytes(path,data)

def recover(path,db):
    if path.exists():
        archive=path.with_name(f'{path.stem}.corrupt-{time.time_ns()}.json')
        shutil.copy2(path,archive)
    save(path,db,backup=False)

class Instance:
    def __init__(self,path):
        self.f=open(path,'a+b'); self.f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                if not self.f.read(1): self.f.write(b'0'); self.f.flush()
                self.f.seek(0); msvcrt.locking(self.f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.f.close(); raise RuntimeError('Já existe uma instância aberta (ou o arquivo de trava está inacessível).')
    def close(self): self.f.close()


def file_signature(path):
    try:
        st=path.stat()
        return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    except FileNotFoundError:return None

class ProfileWriter:
    """Avoid reparsing unchanged on-disk profiles on every save.

    Keep a structural snapshot (immutable strings/bytes shared, not duplicated).
    Unchanged saves require neither JSON encoding nor disk reads. Changed writes
    retain the atomic backup path.
    External changes are rejected rather than silently overwriting them. This is
    a best-effort stat guard, not a cross-process transactional filesystem lock.
    """
    def __init__(self,path,db,signature):
        import copy
        self.path=Path(path);self.signature=signature
        self.saved=copy.deepcopy(db) if signature is not None else None
        if signature is not None:self.encode(db)
        self.writes=0;self.skips=0
    @staticmethod
    def encode(db):
        # Compact encoding avoids retaining pretty-print intermediates and reduces disk use.
        data=json.dumps(db,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
        if len(data)>LIMIT:raise ValueError('Perfis excedem limite de 64 MiB')
        return data
    def save(self,db):
        import copy
        if file_signature(self.path)!=self.signature:raise ValueError('Arquivo de perfis alterado externamente; reinicie após revisar backup.')
        if self.signature is not None and self.saved==db:
            self.skips+=1;return False
        data=self.encode(db);snapshot=copy.deepcopy(db)
        if self.signature is not None:
            # Prior state was loaded/validated, or written atomically by this writer.
            # Revalidate before any replacement to retain the original recovery guarantees.
            read_db(self.path)
            atomic_copy(self.path,self.path.with_suffix('.bak'),self.signature)
        if file_signature(self.path)!=self.signature:raise ValueError('Arquivo de perfis mudou durante o salvamento')
        atomic_bytes(self.path,data)
        self.signature=file_signature(self.path);self.saved=snapshot;self.writes+=1
        return True
