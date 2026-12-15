"""Compare two explicitly chosen, offline frame interval captures. No causal inference."""
from pathlib import Path
import frametime as ft

METRICS = ('interval_fps', 'p50_ms', 'p95_ms', 'p99_ms', 'slowest_1pct_fps')


def compare(before, after):
    if before['metric'] != after['metric'] or before['target_fps'] != after['target_fps']:
        raise ValueError('Use a mesma métrica e o mesmo FPS alvo nas duas capturas.')
    if any(len(x['streams']) != 1 or not x['streams'][0]['valid'] for x in (before, after)):
        raise ValueError('Cada captura deve ter exatamente um fluxo válido. Exporte os fluxos separadamente.')
    a, b = before['streams'][0], after['streams'][0]
    if a['application'].casefold() != b['application'].casefold():
        raise ValueError('As capturas devem corresponder ao mesmo executável.')
    changes = {k: {'before': a[k], 'after': b[k], 'percent': 100*(b[k]-a[k])/a[k]} for k in METRICS}
    for k in ('over_budget', 'over_double_budget'):
        old, new = 100*a[k]/a['valid'], 100*b[k]/b['valid']
        changes[k] = {'before': old, 'after': new, 'pp': new-old}
    warnings = []
    if min(a['valid'], b['valid']) < 100:
        warnings.append('Amostra curta: percentis de cauda pouco representativos.')
    if max(a['valid'], b['valid']) > 2*min(a['valid'], b['valid']):
        warnings.append('Contagens de intervalos muito diferentes; revise a comparabilidade.')
    if a['invalid'] or b['invalid']:
        warnings.append('Intervalos inválidos foram excluídos; confira a qualidade das capturas.')
    return {'metric':before['metric'], 'target_fps':before['target_fps'], 'before':a, 'after':b, 'changes':changes, 'warnings':warnings}


def analyze_pair(before, after, metric='present', target=60, application='', cancel=None):
    before, after = Path(before), Path(after)
    if before.samefile(after):
        raise ValueError('Escolha dois arquivos de captura distintos.')
    a = ft.analyze(before, metric, target, application, cancel)
    b = ft.analyze(after, metric, target, application, cancel)
    return compare(a, b)


def report(result):
    a, b = result['before'], result['after']
    lines = [f"Comparação antes → depois | {ft.METRICS[result['metric']]} | Alvo {result['target_fps']:g} FPS",
             f"Executável: {a['application']}",
             f"Antes: PID {a['pid']} / fluxo {a['swapchain']} | {a['valid']} válidos / {a['invalid']} inválidos",
             f"Depois: PID {b['pid']} / fluxo {b['swapchain']} | {b['valid']} válidos / {b['invalid']} inválidos", '']
    labels = {'interval_fps':'FPS por intervalos (maior é melhor)', 'p50_ms':'P50 ms', 'p95_ms':'P95 ms', 'p99_ms':'P99 ms', 'slowest_1pct_fps':'1% low FPS', 'over_budget':'Acima do orçamento (%)', 'over_double_budget':'Acima de 2x orçamento (%)'}
    for k, v in result['changes'].items():
        change = f"{v['percent']:+.2f}%" if 'percent' in v else f"{v['pp']:+.2f} p.p."
        lines.append(f"{labels[k]}: {v['before']:.2f} → {v['after']:.2f} ({change})")
    lines.extend(result['warnings'])
    lines += ['', 'Compare a mesma cena, duração, resolução, carga e configuração, alterando apenas a variável em teste.', 'Diferenças observadas não provam causalidade. FPS por intervalos não equivale necessariamente ao exibido. Não mede GPU ou VRAM.']
    return '\n'.join(lines)
