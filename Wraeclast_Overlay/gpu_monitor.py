"""Explicit, device-wide GPU snapshot. Missing driver counters are never zero-filled."""
import csv
import io
import json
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


# The adapter-wide WDDM memory class avoids summing per-process allocations,
# which can double-count shared resources. No claim of utilization or capacity.
WINDOWS_MEMORY_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$rows = @(Get-CimInstance -Namespace root/cimv2 -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory -Property Name,DedicatedUsage,SharedUsage | Select-Object -First 33 | ForEach-Object {
    @{name=[string]$_.Name; dedicated=[string]$_.DedicatedUsage; shared=[string]$_.SharedUsage}
})
ConvertTo-Json -InputObject $rows -Compress
"""


def parse_windows_memory(text):
    if len(text) > MAX_OUTPUT:
        raise ValueError('Resposta WDDM acima do limite.')
    rows = json.loads(text)
    if not isinstance(rows, list) or len(rows) > MAX_DEVICES:
        raise ValueError('Quantidade de adaptadores WDDM inválida.')
    devices, seen = [], set()
    for data in rows:
        if not isinstance(data, dict):
            raise ValueError('Formato WDDM inválido.')
        name = data.get('name')
        if name == '_Total':
            continue
        if not isinstance(name, str) or not re.fullmatch(r'luid_0x[0-9a-fA-F]{1,8}_0x[0-9a-fA-F]{1,8}_phys_[0-9]{1,5}', name):
            raise ValueError('Identificador WDDM inválido.')
        key = name.lower()
        if key in seen:
            raise ValueError('Adaptador WDDM duplicado.')
        seen.add(key)
        def counter(field):
            v = data.get(field)
            return number(v, 2**63-1) if isinstance(v, str) else None
        device = row(name, 'Windows WDDM / CIM', None, counter('dedicated'), None)
        device['shared_used_bytes'] = counter('shared')
        devices.append(device)
    return devices


def windows_memory():
    root = os.environ.get('SystemRoot', '')
    if not os.path.isabs(root):
        return [], 'Diretório do Windows indisponível.'
    binary = Path(root) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
    if not binary.is_file():
        return [], 'Windows PowerShell do sistema indisponível.'
    try:
        p = subprocess.run([str(binary), '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', WINDOWS_MEMORY_SCRIPT],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=8, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if p.returncode != 0 or len(p.stdout) > MAX_OUTPUT:
            return [], 'Contadores WDDM indisponíveis ou resposta acima do limite.'
        devices = parse_windows_memory(p.stdout.decode('utf-8-sig', errors='strict'))
        return devices, '' if devices else 'Nenhum adaptador WDDM retornado.'
    except (OSError, subprocess.TimeoutExpired, ValueError, RecursionError):
        return [], 'Consulta WDDM indisponível (driver, formato ou timeout).'


def snapshot(include_nvidia=False):
    devices = linux_amd() if sys.platform.startswith('linux') else []
    notes = []
    if sys.platform == 'win32':
        extra, note = windows_memory()
        devices.extend(extra)
        if note:
            notes.append(note)
    if include_nvidia:
        extra, note = nvidia()
        devices.extend(extra)
        if note:
            notes.append(note)
    if sys.platform == 'win32':
        notes.append('Windows: memória dedicada e compartilhada WDDM (AMD/Intel/NVIDIA conforme driver); sem percentual ou capacidade WDDM. NVIDIA opcional pode representar o mesmo adaptador: não some os provedores.')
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
        lines.extend(['', f"{d['name']} | {d['source']}", f'Utilização: {usage}'])
        if 'shared_used_bytes' in d:
            lines.extend([f"Memória dedicada em uso: {mib(d['used_bytes'])}",
                          f"Memória compartilhada em uso: {mib(d['shared_used_bytes'])}",
                          'Capacidade total: indisponível neste provedor.'])
        else:
            lines.append(f"VRAM informada: {mib(d['used_bytes'])} / {mib(d['total_bytes'])}")
    lines.extend(['', *result['notes'], 'VRAM não equivale à RAM compartilhada total; não mede FPS, jogo isolado ou impacto do overlay. Sem monitoramento contínuo.'])
    return '\n'.join(lines)
