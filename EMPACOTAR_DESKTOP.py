"""Manifest-only, offline-tested desktop development delivery. Does not certify 1.0."""
import argparse,hashlib,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def build(root,out):
    manifest=json.loads((root/'PUBLICATION_MANIFEST.json').read_text(encoding='utf-8'))
    if not isinstance(manifest,dict) or not manifest:raise ValueError('Manifesto vazio')
    out.mkdir(parents=True,exist_ok=False)
    dest=out/'Wraeclast_Desktop_0.73-dev.zip'
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name,digest in sorted(manifest.items()):
            p=PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name or '.git' in p.parts or name=='PUBLICATION_MANIFEST.json':raise ValueError('Caminho inválido no manifesto')
            file=root.joinpath(*p.parts)
            if any(root.joinpath(*p.parts[:i]).is_symlink() for i in range(1,len(p.parts)+1)) or not file.is_file():raise ValueError('Arquivo ausente ou link: '+name)
            raw=file.read_bytes()
            if sha(raw)!=digest:raise ValueError('Hash divergente: '+name)
            info=zipfile.ZipInfo(name);info.compress_type=zipfile.ZIP_DEFLATED;info.create_system=3
            info.external_attr=(0o100755 if name.endswith('.sh') else 0o100644)<<16
            z.writestr(info,raw)
        z.writestr('PUBLICATION_MANIFEST.json',(root/'PUBLICATION_MANIFEST.json').read_bytes())
    with tempfile.TemporaryDirectory(prefix='wr_release_') as tmp:
        extract=Path(tmp)/'code';profile=Path(tmp)/'profile'
        with zipfile.ZipFile(dest) as z:
            if z.testzip() is not None or set(z.namelist())!=set(manifest)|{'PUBLICATION_MANIFEST.json'}:raise ValueError('ZIP inválido')
            for name,digest in manifest.items():
                if sha(z.read(name))!=digest:raise ValueError('Hash do ZIP divergente')
            z.extractall(extract)
        env={**os.environ,'WRAECLAST_OFFLINE':'1','WRAECLAST_DIAGNOSTIC':'1','WRAECLAST_DATA_DIR':str(profile),'LOCALAPPDATA':str(profile)}
        app=extract/'Wraeclast_Overlay'
        subprocess.run([sys.executable,'-B','-m','unittest','discover','-q'],cwd=app,env=env,check=True,timeout=300)
        subprocess.run([sys.executable,'-B','smoke_backend_013.py'],cwd=app,env=env,check=True,timeout=90)
        sys.path.insert(0,str(app))
        try:
            from check_release_gates import blockers
            pending=blockers(json.loads((app/'RELEASE_GATES.json').read_text(encoding='utf-8')))
        finally:sys.path.pop(0)
    result={'version':'0.73-dev','platform':sys.platform,'python':sys.version.split()[0],'files':len(manifest)+1,'bytes':dest.stat().st_size,'sha256':sha(dest.read_bytes()),'extracted_unit_suite':'passed','extracted_backend_fixture':'passed','open_release_gates':pending,'stable_release_certified':False}
    (out/'BUILD_REPORT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args();build(ROOT,a.out)
