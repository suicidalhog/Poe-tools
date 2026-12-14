"""Explicit release checklist. A declared evidence entry still requires human review."""
import json
from pathlib import Path

REQUIRED=('market_auto','item_auto','craft_prices','catalog_real','build_engines','windows_gameplay','feature_completion')
def blockers(doc):
    if doc.get('schema_version')!=1 or doc.get('target')!='1.0':raise ValueError('Manifesto de release inválido')
    gates=doc.get('gates',{});return [k for k in REQUIRED if not isinstance(gates.get(k),dict) or gates[k].get('status')!='VALIDATED' or not isinstance(gates[k].get('evidence'),list) or not any(isinstance(e,str) and e.strip() for e in gates[k]['evidence'])]

def main():
    doc=json.loads(Path(__file__).with_name('RELEASE_GATES.json').read_text(encoding='utf-8'));pending=blockers(doc)
    for k in pending:print('BLOQUEIO 1.0:',k)
    if not pending:print('Checklist de release declarado validado; revisar evidencias reais antes da release. Outros criterios ainda se aplicam.')
    return int(bool(pending))
if __name__=='__main__':raise SystemExit(main())
