"""Publish a verified delivery to a NEW GitHub repository, only on request."""
import argparse, hashlib, json, re, shutil, subprocess, tempfile
from pathlib import Path, PurePosixPath
ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', help='Novo repositório proprietário/nome')
    parser.add_argument('--public', action='store_true', help='Publicação pública; padrão privado.')
    parser.add_argument('--publish', action='store_true', help='Sem esta opção apenas verifica o pacote.')
    args = parser.parse_args()
    if args.publish and not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', args.repo or ''):
        parser.error('--publish exige --repo proprietário/nome')
    manifest = json.loads((ROOT/'PUBLICATION_MANIFEST.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory(prefix='wraeclast-publish-') as tmp:
        dest = Path(tmp)
        for name, digest in sorted(manifest.items()):
            p = PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name or '.git' in p.parts:
                raise ValueError('Caminho inválido no manifesto.')
            src = ROOT.joinpath(*p.parts)
            if any(ROOT.joinpath(*p.parts[:i]).is_symlink() for i in range(1,len(p.parts)+1)) or not src.is_file():
                raise ValueError(f'Arquivo ausente ou link: {name}')
            raw = src.read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f'Arquivo alterado: {name}. Use uma extração limpa.')
            file = dest.joinpath(*p.parts); file.parent.mkdir(parents=True,exist_ok=True); file.write_bytes(raw)
        shutil.copyfile(ROOT/'PUBLICATION_MANIFEST.json',dest/'PUBLICATION_MANIFEST.json')
        print(f'{len(manifest)} arquivos verificados. Nenhum arquivo adicional será copiado.',flush=True)
        if not args.publish:return
        if not shutil.which('git') or not shutil.which('gh'):
            raise SystemExit('Instale Git e GitHub CLI (gh) e execute gh auth login.')
        subprocess.run(['gh','auth','status','--hostname','github.com'],check=True)
        subprocess.run(['git','init','-b','main'],cwd=dest,check=True)
        subprocess.run(['git','add','--all'],cwd=dest,check=True)
        subprocess.run(['git','commit','-m','Wraeclast v0.70-dev desktop handoff'],cwd=dest,check=True)
        subprocess.run(['gh','repo','create',args.repo,'--public' if args.public else '--private','--source',str(dest),'--remote','origin','--push'],cwd=dest,check=True)
        subprocess.run(['gh','repo','view',args.repo,'--json','url','--jq','.url'],check=True)
if __name__=='__main__':main()
