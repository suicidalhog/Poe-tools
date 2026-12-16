"""Local verification of cached catalogs; no item/profile uploads."""
import argparse, json, os, socket, ssl, sys
from pathlib import Path
import platform_support
from urllib.error import URLError, HTTPError
import datahub as dh
from craft_intelligence import catalogs
from craft_pool import pool, CLASSES, odds, audit_pool
from catalog_audit import matrix


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=platform_support.data_dir()/'catalog-cache')
    p.add_argument('--sync',action='store_true',help='Consulta somente bases/mods públicos; respeita cache e Retry-After')
    p.add_argument('--game',choices=['PoE 1','PoE 2'],default='PoE 2')
    p.add_argument('--base');p.add_argument('--ilvl',type=int,default=80)
    p.add_argument('--existing',action='append',default=[],help='ID de afixo atual, repetir por afixo')
    p.add_argument('--target',action='append',default=[],help='ID de afixo alvo, repetir por alvo')
    p.add_argument('--side',choices=['both','prefix','suffix'],default='both')
    p.add_argument('--brain',action='store_true',help='Verifica ajuda da CLI local, sem instalação')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--audit',action='store_true',help='Auditoria de um estado, sem calcular chance')
    mode.add_argument('--audit-matrix',action='store_true',help='Auditoria de até 24 classes, sem calcular chance')

    args=p.parse_args()
    if (args.audit or args.audit_matrix) and args.target:p.error('Auditoria não calcula chance; retire --target')
    if args.audit_matrix and (args.base or args.existing or args.side!='both'):p.error('Matriz seleciona bases automaticamente sem afixos e usa ambos os lados')
    cache=dh.Cache(args.cache); report={'game':args.game,'network':{},'catalogs':{},'scenario':None}
    if args.sync:
        for kind in ('bases','mods'):
            url=dh.catalog(args.game)[kind]
            try:
                data,status=cache.get(url,kind,86400);report['network'][kind]=status
            except Exception as e:report['network'][kind]=type(e).__name__
        # DNS diagnostic independent of HTTP/SSL; no local addresses logged.
        try:socket.getaddrinfo('repoe-fork.github.io',443);report['network']['dns']='OK'
        except OSError as e:report['network']['dns']=type(e).__name__
    if args.brain:
        try:
            import brain_bridge as bb
            exe=bb.discover();report['brain']={'commands':{k:bool(v) for k,v in bb.capabilities(exe).items()}}
            try:report['brain']['version_output']=bb.invoke(exe,['--version'],10).strip()
            except (ValueError,OSError):report['brain']['version_output']='não confirmado'
        except (ValueError,OSError) as e:report['brain']={'error':str(e)}
    try:
        data,meta=catalogs(cache,args.game);report['catalogs']=meta
        if args.audit_matrix:
            report['audit_matrix']=matrix(data['bases'],data['mods'],args.ilvl)
            print(json.dumps(report,ensure_ascii=True,indent=2));return 0
        base=args.base
        if not base:
            base=next((k for k,v in data['bases'].items() if v.get('item_class') in CLASSES and v.get('domain')=='item' and v.get('release_state','released')=='released' and not v.get('implicits')),None)
        if not base:raise ValueError('Escolha uma base comum com --base.')
        if args.audit:
            report['audit']={'base':base,'ilvl':args.ilvl,'existing':args.existing,'side':args.side,
                             **audit_pool(data['bases'],data['mods'],base,args.ilvl,args.existing,args.side)}
            print(json.dumps(report,ensure_ascii=True,indent=2));return 0
        rows=pool(data['bases'],data['mods'],base,args.ilvl,args.existing,args.side)
        report['scenario']={'base':base,'ilvl':args.ilvl,'existing':args.existing,'side':args.side,'count':len(rows),'weight':str(sum(x.weight for x in rows)),'sample':[{'id':x.id,'weight':str(x.weight),'side':x.side} for x in rows[:5]],'note':'Estado informado/hipotético; não confirma a mecânica de uma currency nem a versão dos catálogos.'}
        if args.target:report['scenario']['chance_conditional']=str(odds(rows,args.target))
    except (ValueError,TypeError,KeyError) as e:report['error']=str(e)
    print(json.dumps(report,ensure_ascii=True,indent=2));return int('error' in report)

if __name__=='__main__':sys.exit(main())
