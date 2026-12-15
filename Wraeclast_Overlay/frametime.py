"""Bounded offline frame-interval analysis. No capture, game access or network.
PresentMon column semantics: README-ConsoleApplication.md; generic frametime_ms
is an explicitly per-frame input contract, not a periodically sampled FPS log.
"""
import argparse
from array import array
import csv
import json
import math
import os
from pathlib import Path
import stat

MAX_BYTES = 32 * 1024 * 1024
MAX_LINE = 65536
MAX_ROWS = 500_000
MAX_STREAMS = 16
METRICS = {'present': 'msbetweenpresents', 'display': 'msbetweendisplaychange',
           'generic': 'frametime_ms'}


def signature(s):
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def analyze(path, metric='present', target=60, application='', cancel=None):
    if metric not in METRICS or not isinstance(target, (int, float)) or isinstance(target, bool) or not math.isfinite(target) or not 1 <= target <= 1000:
        raise ValueError('Métrica ou FPS alvo inválido.')
    if not isinstance(application, str) or len(application) > 260:
        raise ValueError('Filtro de aplicativo inválido.')
    path = Path(path)
    initial = path.stat()
    if not stat.S_ISREG(initial.st_mode) or initial.st_size > MAX_BYTES:
        raise ValueError('Arquivo regular de até 32 MiB necessário.')
    streams = {}; skipped = 0; rows = 0; consumed = 0
    with path.open('rb') as f:
        # Windows can return different device/inode identifiers for stat(path)
        # and fstat(fd). Compare each API against its own baseline.
        opened = os.fstat(f.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_size != initial.st_size
                or signature(path.stat()) != signature(initial)):
            raise ValueError('Arquivo mudou antes da leitura.')
        def records():
            nonlocal consumed
            while True:
                if cancel is not None and cancel():
                    raise ValueError('Análise cancelada.')
                raw = f.readline(MAX_LINE + 1)
                if not raw: break
                consumed += len(raw)
                if len(raw) > MAX_LINE or consumed > MAX_BYTES:
                    raise ValueError('Limite de tamanho do CSV excedido.')
                # PresentMon emits one physical line per record. Reject multiline fields.
                yield raw.decode('utf-8-sig' if consumed == len(raw) else 'utf-8')
        it = records()
        try: header = next(csv.reader([next(it)], strict=True))
        except StopIteration: raise ValueError('CSV vazio.') from None
        names = [v.strip().lower() for v in header]
        if len(names) > 128 or len(set(names)) != len(names) or METRICS[metric] not in names:
            raise ValueError('Cabeçalho inválido ou coluna em milissegundos ausente.')
        column = names.index(METRICS[metric]); keys = ('application', 'processid', 'swapchainaddress')
        if metric == 'generic':
            if application or any(k in names for k in keys):
                raise ValueError('CSV genérico deve conter uma única sequência de intervalos por frame.')
            indexes = None
        else:
            if any(k not in names for k in keys):
                raise ValueError('PresentMon exige Application, ProcessID e SwapChainAddress.')
            indexes = tuple(names.index(k) for k in keys)
        for line in it:
            rows += 1
            if rows > MAX_ROWS: raise ValueError('Limite de 500 mil linhas excedido.')
            row = next(csv.reader([line], strict=True))
            if len(row) != len(names): raise ValueError('Linha CSV incompleta ou irregular.')
            key = tuple(row[i].strip() for i in indexes) if indexes else ('CSV genérico', '', '')
            if application and key[0].casefold() != application.casefold():
                skipped += 1; continue
            if indexes and (not all(key) or any(len(v) > 260 for v in key)):
                raise ValueError('Identidade de processo/swapchain inválida.')
            if key not in streams:
                if len(streams) >= MAX_STREAMS:
                    raise ValueError('Mais de 16 fluxos. Filtre pelo executável ou exporte uma captura menor.')
                streams[key] = (array('d'), [0])
            values, bad = streams[key]
            try: value = float(row[column])
            except ValueError: value = math.nan
            if not math.isfinite(value) or value < 0.000001 or value > 600_000:
                bad[0] += 1; continue
            values.append(value)
        if signature(os.fstat(f.fileno())) != signature(opened) or signature(path.stat()) != signature(initial):
            raise ValueError('Arquivo mudou durante a leitura; use uma captura encerrada.')
        # Reopen the named file and compare two descriptor-based signatures.
        # This detects a replaced path without comparing incompatible stat APIs.
        with path.open('rb') as check:
            if signature(os.fstat(check.fileno())) != signature(opened) or signature(path.stat()) != signature(initial):
                raise ValueError('Arquivo mudou durante a leitura; use uma captura encerrada.')
    results = []
    for key, (values, bad) in streams.items():
        if cancel is not None and cancel(): raise ValueError('Análise cancelada.')
        n = len(values)
        item = {'application': key[0], 'pid': key[1], 'swapchain': key[2], 'valid': n, 'invalid': bad[0]}
        if n:
            total = math.fsum(values); ordered = sorted(values)
            percentile = lambda p: ordered[math.ceil(p*n)-1]
            slow_count = math.ceil(n/100)
            slow = math.fsum(ordered[-slow_count:]) / slow_count
            budget = 1000 / target
            item.update(mean_ms=total/n, interval_fps=1000*n/total,
                        p50_ms=percentile(.5), p95_ms=percentile(.95), p99_ms=percentile(.99),
                        worst_ms=ordered[-1], slowest_1pct_fps=1000/slow,
                        over_budget=sum(x>budget for x in values), over_double_budget=sum(x>2*budget for x in values))
        results.append(item)
    if not any(r['valid'] for r in results): raise ValueError('Nenhum intervalo válido no filtro escolhido.')
    return {'metric': metric, 'target_fps': target, 'rows': rows, 'filtered_out': skipped, 'streams': results}


def report(result):
    out = [f"Métrica: {METRICS[result['metric']]} | Alvo: {result['target_fps']:g} FPS",
           f"Linhas: {result['rows']} | Fora do filtro: {result['filtered_out']}",
           'FPS calculado dos intervalos válidos; não equivale necessariamente ao FPS exibido.']
    for r in result['streams']:
        out += ['', f"{r['application']} | PID {r['pid']} | Swapchain {r['swapchain']}", f"Válidos: {r['valid']} | Inválidos: {r['invalid']}"]
        if r['valid']:
            n = r['valid']
            out += [f"FPS por intervalos: {r['interval_fps']:.2f} | Média: {r['mean_ms']:.2f} ms",
                    f"P50/P95/P99: {r['p50_ms']:.2f} / {r['p95_ms']:.2f} / {r['p99_ms']:.2f} ms | Máximo: {r['worst_ms']:.2f} ms",
                    f"1% low (inverso da média dos 1% intervalos mais lentos): {r['slowest_1pct_fps']:.2f} FPS",
                    f"Acima do orçamento: {r['over_budget']}/{n} ({100*r['over_budget']/n:.1f}%) | Acima de 2x: {r['over_double_budget']}/{n}"]
            if n < 100: out.append('Amostra curta: percentis de cauda pouco representativos.')
    out.append('\nNão mede GPU, VRAM ou causas de travamento. Nenhuma captura iniciada.')
    return '\n'.join(out)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('csv',type=Path)
    p.add_argument('--metric',choices=METRICS,default='present');p.add_argument('--target',type=float,default=60);p.add_argument('--application',default='');p.add_argument('--json',action='store_true');a=p.parse_args()
    try: result=analyze(a.csv,a.metric,a.target,a.application)
    except (OSError, ValueError, csv.Error) as e: p.exit(2, f'Análise recusada: {e}\n')
    print(json.dumps(result,ensure_ascii=True,allow_nan=False) if a.json else report(result))

if __name__=='__main__': main()
