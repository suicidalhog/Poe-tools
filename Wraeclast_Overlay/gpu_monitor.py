"""Explicit, device-wide GPU snapshot. Missing driver counters are never zero-filled."""
import csv
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

MAX_DEVICES = 32
MAX_OUTPUT = 64 * 1024


def number(value, maximum):
    if not re.fullmatch(r'[0-9]{1,20}', value.strip()):
        return None
    n = int(value)
    return n if n <= maximum else None


def read_small(path):
    try:
        with path.open('r', encoding='ascii') as f:
            return f.read(128).strip()
    except (OSError, UnicodeError):
        return ''


def row(name, source, utilization, used, total):
    # Separate driver counters may be sampled at different times.
    if used is not None and total is not None and used > total:
        used = None
    return dict(name=name, source=source, utilization=utilization,
                used_bytes=used, total_bytes=total)


def linux_amd(root=Path('/sys/class/drm')):
    devices = []
    try:
        cards = sorted(p for p in root.iterdir() if re.fullmatch(r'card[0-9]+', p.name))
    except OSError:
        return devices
    for card in cards[:MAX_DEVICES]:
        dev = card / 'device'
        if read_small(dev / 'vendor').lower() != '0x1002':
            continue
        try:
            if (dev / 'driver').resolve(strict=True).name != 'amdgpu':
                continue
        except OSError:
            continue
        devices.append(row(card.name, 'Linux amdgpu sysfs',
                           number(read_small(dev / 'gpu_busy_percent'), 100),
                           number(read_small(dev / 'mem_info_vram_used'), 2**63-1),
                           number(read_small(dev / 'mem_info_vram_total'), 2**63-1)))
    return devices


def parse_nvidia(text):
    if len(text) > MAX_OUTPUT:
        raise ValueError('Resposta NVIDIA acima do limite.')
    devices = []
    for fields in csv.reader(io.StringIO(text), strict=True, skipinitialspace=True):
        if not fields:
            continue
        if len(fields) != 5 or len(devices) >= MAX_DEVICES:
            raise ValueError('Formato ou quantidade de GPUs NVIDIA inválidos.')
        index, name, usage, used, total = (f.strip() for f in fields)
        if number(index, 65535) is None or not name or len(name) > 160 or not name.isprintable():
            raise ValueError('Identificação NVIDIA inválida.')
        def mib(v):
            n = number(v, (2**63-1)//1048576)
            return None if n is None else n*1048576
        devices.append(row(f'{index}: {name}', 'NVIDIA nvidia-smi', number(usage, 100), mib(used), mib(total)))
    return devices


def nvidia():
    # Only an explicit user action invokes this optional installed tool.
    # Ignore relative PATH entries (including current directory).
    dirs = [p for p in os.get_exec_path() if os.path.isabs(p)]
    search = os.pathsep.join(dirs)
    binary = shutil.which('nvidia-smi', path=search) if search else None
    if binary and os.path.normcase(os.path.abspath(os.path.dirname(binary))) not in {os.path.normcase(os.path.abspath(p)) for p in dirs}:
        binary = None
    if not binary or not os.path.isabs(binary) or (sys.platform == 'win32' and Path(binary).suffix.lower() != '.exe'):
        return [], 'nvidia-smi não encontrado no PATH absoluto.'
    # No shell, no persistent process, no writes or driver configuration commands.
    try:
        p = subprocess.run([binary, '--query-gpu=index,name,utilization.gpu,memory.used,memory.total',
                            '--format=csv,noheader,nounits'], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if p.returncode != 0 or len(p.stdout) > MAX_OUTPUT:
            return [], 'Consulta NVIDIA falhou ou excedeu o limite.'
        return parse_nvidia(p.stdout.decode('utf-8', errors='strict')), ''
    except (OSError, subprocess.TimeoutExpired, ValueError, csv.Error):
        return [], 'Consulta NVIDIA indisponível (driver, formato ou timeout).'


def snapshot(include_nvidia=False):
    devices = linux_amd() if sys.platform.startswith('linux') else []
    notes = []
    if include_nvidia:
        extra, note = nvidia()
        devices.extend(extra)
        if note:
            notes.append(note)
    if sys.platform == 'win32':
        notes.append('Windows: somente NVIDIA opcional nesta versão; AMD/Intel ainda sem provedor.')
    else:
        notes.append('Linux: amdgpu sysfs e NVIDIA opcional; Intel/outros sem provedor.')
    return {'devices': devices, 'notes': notes}


def report(result):
    def mib(n):
        return 'indisponível' if n is None else f'{n/1048576:.1f} MiB'
    lines = ['GPU • amostra sob demanda (dispositivo inteiro, não por processo)']
    if not result['devices']:
        lines.append('Nenhum contador de GPU suportado encontrado. Não significa GPU ociosa.')
    for d in result['devices']:
        usage = 'indisponível' if d['utilization'] is None else f"{d['utilization']}%"
        lines.extend(['', f"{d['name']} | {d['source']}", f'Utilização: {usage}',
                      f"VRAM informada: {mib(d['used_bytes'])} / {mib(d['total_bytes'])}"])
    lines.extend(['', *result['notes'], 'VRAM não equivale à RAM compartilhada total; não mede FPS, jogo isolado ou impacto do overlay. Sem monitoramento contínuo.'])
    return '\n'.join(lines)
