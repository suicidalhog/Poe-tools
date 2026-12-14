"""Opt-in local process counters. No game access, background collector or GPU inference."""
import os,sys,time,shutil
from benchmark_overlay import rss_bytes

def io_bytes():
    if sys.platform.startswith('linux'):
        try:
            with open('/proc/self/io',encoding='ascii') as f:rows=dict(line.split(':',1) for line in f)
            return int(rows['read_bytes']),int(rows['write_bytes'])
        except (OSError,KeyError,ValueError):return None
    if sys.platform=='win32':
        try:
            import ctypes as c
            from ctypes import wintypes as w
            class Counters(c.Structure):
                _fields_=[(n,c.c_ulonglong) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount')]
            api=c.WinDLL('kernel32',use_last_error=True);api.GetCurrentProcess.restype=w.HANDLE
            api.GetProcessIoCounters.argtypes=(w.HANDLE,c.POINTER(Counters));api.GetProcessIoCounters.restype=w.BOOL
            row=Counters()
            if api.GetProcessIoCounters(api.GetCurrentProcess(),c.byref(row)):return int(row.ReadTransferCount),int(row.WriteTransferCount)
        except (OSError,AttributeError):pass
    return None

def snapshot(path):
    try:disk=shutil.disk_usage(path);free=disk.free;total=disk.total
    except OSError:free=total=None
    try:rss=rss_bytes()
    except (OSError,AttributeError,ValueError):rss=None
    return {'wall':time.monotonic(),'cpu':time.process_time(),'rss':rss,'io':io_bytes(),'free':free,'total':total,'platform':sys.platform}

def delta(before,after):
    elapsed=after['wall']-before['wall'];cpu=after['cpu']-before['cpu']
    if elapsed<=0 or cpu<0:raise ValueError('Intervalo inválido')
    io=None
    if before['io'] is not None and after['io'] is not None and before['platform']==after['platform']:
        values=tuple(b-a for a,b in zip(before['io'],after['io']))
        if min(values)>=0:io=values
    return {'seconds':elapsed,'cpu_percent':100*cpu/elapsed,'rss':after['rss'],'io':io,'free':after['free'],'total':after['total'],'platform':after['platform']}

def report(row):
    def mib(n):return 'indisponível' if n is None else f'{n/1048576:.2f} MiB'
    lines=[f"Amostra local: {row['seconds']:.2f} s",f"CPU do overlay (% de um núcleo lógico): {row['cpu_percent']:.2f}%",f"RAM residente / working set: {mib(row['rss'])}"]
    label='bytes de I/O do processo (inclui outros dispositivos; não é SSD físico)' if row['platform']=='win32' else 'bytes de armazenamento atribuídos ao processo pelo kernel'
    lines.append(f'I/O — {label}: '+('indisponível' if row['io'] is None else f"leitura {mib(row['io'][0])} | escrita {mib(row['io'][1])}"))
    lines.append(f"Volume da pasta de dados: {mib(row['free'])} livres de {mib(row['total'])}")
    lines.append('GPU, frametime, FPS e atividade de outros processos: não medidos. Nenhum monitoramento contínuo.')
    return '\n'.join(lines)
