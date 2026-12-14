"""Developer handoff helper. No automatic upload; raw console stays local."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid
import zipfile

ROOT = Path(__file__).resolve().parent
APP = ROOT / 'Wraeclast_Overlay'
BASELINE = '0.65-dev'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity():
    raw = (ROOT / 'Atualizador' / 'manifest.json').read_bytes()
    manifest = json.loads(raw)
    changed, missing = [], []
    for name, row in sorted(manifest.items()):
        if Path(name).name != name or '/' in name or '\\' in name:
            raise ValueError('Manifesto inválido')
        file = APP / name
        if not file.is_file() or file.is_symlink():
            missing.append(name)
        elif sha(file.read_bytes().replace(b'\r\n', b'\n')) != row['after'] and sha(file.read_bytes()) != row['after']:
            changed.append(name)
    return {'baseline': BASELINE, 'manifest_sha256': sha(raw),
            'tracked_files': len(manifest), 'modified_tracked_files': changed,
            'missing_tracked_files': missing,
            'release_gates_sha256': sha((APP/'RELEASE_GATES.json').read_bytes()) if (APP/'RELEASE_GATES.json').is_file() else None}


def run_local(args, log, env=None):
    # Console output may include local paths and sensitive material: never bundle it.
    try:
        with log.open('x', encoding='utf-8') as f:
            with subprocess.Popen([sys.executable, '-B', *args], cwd=APP,
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding='utf-8', errors='replace') as p:
                for line in p.stdout:
                    f.write(line); f.flush()
                    print(line, end='', flush=True)
                return p.wait()
    except OSError as e:
        print('Falha ao iniciar:', type(e).__name__)
        return 127


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--quick', action='store_true', help='Sem GUI/benchmark; não certifica o desktop')
    p.add_argument('--engines', action='store_true', help='Consultar CLI local confiável')
    p.add_argument('--web', action='store_true', help='Teste opcional Chromium/Playwright')
    p.add_argument('--sync', action='store_true', help='Sincronizar catálogos públicos explicitamente')
    p.add_argument('--include-catalogs', action='store_true', help='Incluir catálogos no ZIP final; confirme licença antes de enviar')
    p.add_argument('--output-root', type=Path, default=Path.home()/'Wraeclast_Retornos')
    p.add_argument('--reproduce', metavar='TESTE.py', help='Reexecutar um teste específico e salvar console privado, sem ZIP')
    a = p.parse_args()
    if sys.version_info < (3,11): p.error('Python 3.11+ necessário')
    if a.reproduce:
        name = a.reproduce
        if not re.fullmatch(r'(?:test_|smoke_)[A-Za-z0-9_]+\.py', name) or not (APP/name).is_file() or (APP/name).is_symlink():
            p.error('Informe o nome de um teste existente em Wraeclast_Overlay')
    stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]
    folder=a.output_root.expanduser().resolve()/('Retorno_'+stamp)
    folder.mkdir(parents=True, exist_ok=False)
    log=folder/'CONSOLE_PRIVADO_NAO_ENVIAR.txt'
    if a.reproduce:
        cmd=['-m','unittest',name[:-3]] if name.startswith('test_') else [name]
        with tempfile.TemporaryDirectory(prefix='wr_repro_') as d:
            env=os.environ.copy();env.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1',PYTHONUTF8='1')
            rc=run_local(cmd,log,env)
        print('Console local privado:',log,'\nRevise e anonimize apenas o trecho necessário antes de compartilhar.')
        return rc
    source=identity()
    data=folder/'coleta'
    cmd=['coletar_validacao.py','--out',str(data)]
    for flag, on in [('--no-gui',a.quick),('--engines',a.engines),('--web',a.web),('--sync',a.sync)]:
        if on: cmd.append(flag)
    env=os.environ.copy();env['PYTHONUTF8']='1'
    rc=run_local(cmd,log,env)
    allowed=['diagnostico.json','testes_e_desempenho.json']
    if a.include_catalogs: allowed+=['PoE1_catalogos.zip','PoE2_catalogos.zip']
    available=[n for n in allowed if (data/n).is_file() and not (data/n).is_symlink()]
    meta={'source':source,'utc':dt.datetime.now(dt.timezone.utc).isoformat(),
          'collector_exit_code':rc,'quick':a.quick,'engines_requested':a.engines,
          'web_requested':a.web,'sync_requested':a.sync,'catalogs_requested_for_share':a.include_catalogs,
          'reports_included':available,'missing_core_reports':[n for n in allowed[:2] if n not in available],
          'manual_gameplay_tested':False,'release_certified':False}
    write_json(folder/'IDENTIFICACAO.json',meta)
    template=(ROOT/'Documentacao'/'06_MODELO_RETORNO.md').read_text(encoding='utf-8')
    (folder/'PREENCHER_RETORNO.md').write_text(template,encoding='utf-8')
    dest=folder/'RETORNO_AUTOMATICO_REVISAR.zip'
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for n in available: z.write(data/n,n)
        for n in ['IDENTIFICACAO.json','PREENCHER_RETORNO.md']: z.write(folder/n,n)
    # The internal collector may have written a second ZIP with catalogs. Only
    # the explicitly named final return ZIP is intended for review/sharing.
    print('\nZIP para revisar e enviar:',dest)
    print('Preencha PREENCHER_RETORNO.md separadamente e envie também. Não envie o console privado, a pasta coleta ou perfis.')
    return rc if rc else int(bool(meta['missing_core_reports']))

if __name__=='__main__': raise SystemExit(main())
