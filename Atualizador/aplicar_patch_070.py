"""Consolidated 0.7.3 through 0.70-dev updater. No profile or cache changes."""
import argparse, datetime, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path


def digest(b):return hashlib.sha256(b).hexdigest()
def normalized(b):return digest(b.replace(b'\r\n',b'\n')) if b is not None else None

def atomic(path,b):
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)

def tests(dest):subprocess.run([sys.executable,'-B','-m','unittest','discover','-q'],cwd=dest,check=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('project',type=Path);p.add_argument('--apply',action='store_true');a=p.parse_args()
    src=Path(__file__).resolve().parent;dest=a.project.resolve();manifest=json.loads((src/'manifest.json').read_text(encoding='utf-8'))
    for n in ('craft_pool.py','qol_ui.py','test_craft_pool.py','overlay.py','datahub.py'):
        if not (dest/n).is_file():raise SystemExit('Projeto incompleto: '+n)
    old={};new={}
    for n,row in manifest.items():
        if Path(n).name!=n or '/' in n or '\\' in n:raise SystemExit('Nome inválido no manifesto')
        path=dest/n;v=(src.parent/'Wraeclast_Overlay'/n).read_bytes()
        if digest(v)!=row['after']:raise SystemExit('Payload corrompido: '+n)
        if path.is_symlink() or (path.exists() and not path.is_file()):raise SystemExit('Destino não é arquivo regular: '+n)
        prior=path.read_bytes() if path.is_file() else None
        if normalized(prior)==normalized(v):continue
        if normalized(prior) not in row['before']:raise SystemExit('Arquivo divergente: '+n+'; nada alterado. Não force a instalação.')
        old[n]=prior;new[n]=v
    print(f'Compatibilidade confirmada. {len(new)} arquivos a atualizar. Nenhum arquivo alterado.',flush=True)
    if not a.apply:return
    tests(dest)
    if not new:print('Patch já aplicado; testes aprovados.');return
    for n,v in old.items():
        path=dest/n;actual=path.read_bytes() if path.is_file() else None
        if actual!=v:raise SystemExit('Arquivo alterado durante a verificação: '+n+'; feche Codex/overlay e tente novamente.')
    backup=dest.parent/('Wraeclast_backup_068_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'));backup.mkdir()
    for n,v in old.items():
        if v is not None:(backup/n).write_bytes(v)
    (backup/'manifest.json').write_text(json.dumps({n:digest(v) if v is not None else None for n,v in old.items()},indent=2),encoding='utf-8')
    print('Backup:',backup,flush=True)
    changed=[]
    try:
        for n,v in new.items():atomic(dest/n,v);changed.append(n)
        tests(dest)
    except BaseException:
        for n in reversed(changed):
            v=old[n]
            if v is None:(dest/n).unlink(missing_ok=True)
            else:atomic(dest/n,v)
        print('Rollback realizado.',flush=True);raise
    print('Patch consolidado 0.70-dev instalado e testes aprovados.',flush=True)

if __name__=='__main__':main()
