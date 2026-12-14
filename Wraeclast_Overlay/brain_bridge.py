"""Optional external PoE2Brain CLI; no install, shell, or GPL code copied."""
import json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path

LIMIT=2*1024*1024


def discover(root=None):
    root=Path(root or Path(__file__).resolve().parent.parent/'PoE2Brain')
    for p in ((root/'.venv'/'Scripts'/'poe2.exe',) if os.name=='nt' else (root/'.venv'/'bin'/'poe2',)):
        if p.is_file() and os.access(p,os.X_OK):return str(p.resolve())
    exe=shutil.which('poe2')
    if exe and (os.name!='nt' or Path(exe).suffix.lower()=='.exe'):return str(Path(exe).resolve())
    raise ValueError('CLI poe2 não encontrada. Clone não equivale a instalação; configure o PoE2Brain separadamente.')


def invoke(exe,args,timeout=30,cancel=None):
    path=Path(exe)
    if not path.is_absolute() or not path.is_file() or (os.name=='nt' and path.suffix.lower()!='.exe'):raise ValueError('Executável CLI inválido')
    if not 0<timeout<=120:raise ValueError('Timeout inválido')
    if cancel and cancel.is_set():raise ValueError('Operação cancelada')
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as err:
        p=subprocess.Popen([str(path),*args],stdin=subprocess.DEVNULL,stdout=output,stderr=err,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        deadline=time.monotonic()+timeout
        try:
            while p.poll() is None:
                if cancel and cancel.is_set():raise ValueError('Operação cancelada')
                if time.monotonic()>=deadline:raise ValueError('Timeout do PoE2Brain')
                if os.fstat(output.fileno()).st_size>LIMIT or os.fstat(err.fileno()).st_size>LIMIT:raise ValueError('Saída excedeu limite')
                time.sleep(.05)
            if p.returncode:raise ValueError(f'PoE2Brain retornou código {p.returncode}; confira sua instalação e configuração.')
            output.seek(0); raw=output.read(LIMIT+1)
            if len(raw)>LIMIT:raise ValueError('Saída excedeu limite')
            return raw.decode('utf-8',errors='strict')
        finally:
            if p.poll() is None:
                p.kill();p.wait()


def capabilities(exe,cancel=None):
    result={}
    for command in ('next','sweetspot','profit','omens'):
        try:result[command]=invoke(exe,['craft',command,'--help'],10,cancel)
        except (ValueError,OSError):result[command]=None
        if cancel and cancel.is_set():break
    return result


def next_action(exe,raw,targets,budget=None,cancel=None):
    if not isinstance(raw,str) or not raw.strip() or len(raw)>30000:raise ValueError('Item inválido')
    if not targets or len(targets)>6 or any(not isinstance(x,str) or not x.strip() or len(x)>200 or x.startswith('-') for x in targets):raise ValueError('Alvos inválidos')
    helptext=invoke(exe,['craft','next','--help'],10,cancel)
    if not all(re.search(r'(?<![\w-])'+re.escape(x)+r'(?![\w-])',helptext) for x in ('--file','--target','--json')):raise ValueError('Contrato craft next não confirmado na versão local')
    args=['craft','next']
    if budget not in (None,''):
        import lootcraft
        if '--max-budget' not in helptext:raise ValueError('CLI não aceita orçamento nesta versão')
        args+=['--max-budget',str(lootcraft.number(budget))]
    with tempfile.TemporaryDirectory(prefix='wraeclast_brain_') as d:
        item=Path(d)/'item.txt';item.write_text(raw,encoding='utf-8')
        args+=['--file',str(item)]
        for target in targets:args+=['--target',target]
        args+=['--json']
        text=invoke(exe,args,60,cancel)
    try: value=json.loads(text,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('JSON não finito')))
    except (ValueError,TypeError) as e:raise ValueError('Resposta JSON inválida do PoE2Brain') from e
    if not isinstance(value,dict) or not value or value.get('error'):raise ValueError('Resposta do motor vazia, inválida ou com erro')
    return value
