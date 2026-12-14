"""One local diagnostic, no credentials, paths, profile names or clipboard in report."""
import argparse, json, platform, shutil, sys, tempfile, time, os, zipfile
from pathlib import Path
import platform_support
import datahub as dh
import brain_bridge as bb
import craft_intelligence as ci
import catalog_bundle as cb
import check_release_gates as gates
import market_validation as mv
import importlib.util


def report(cache, sync=False, engines=False, export=None, market_backend=None, market_leagues=None, sync_market=False, export_market=None):
    result={'system':platform.system(),'python':platform.python_version(),'desktop':platform_support.desktop_info(),'engines':{},'games':{},'release_blockers':gates.blockers(json.loads(Path(__file__).with_name('RELEASE_GATES.json').read_text(encoding='utf-8')))}
    for name in ('pob','poe2','uv'):result['engines'][name]={'in_path':bool(shutil.which(name))}
    try:
        exe=bb.discover();result['engines']['poe2']['discovered']=True
        if engines:
            result['engines']['poe2']['commands']={k:bool(v) for k,v in bb.capabilities(exe).items()}
            # CLI --version may contain an arbitrary path; only retain exit success.
            try:bb.invoke(exe,['--version'],10);result['engines']['poe2']['version_command_ok']=True
            except Exception:result['engines']['poe2']['version_command_ok']=False
    except (ValueError,OSError):result['engines']['poe2']['discovered']=False
    for game in ('PoE 1','PoE 2'):
        g={'catalogs':{},'scenario':None};result['games'][game]=g
        for kind in ('bases','mods','tree'):
            url=dh.catalog(game)[kind]
            try:
                if sync:v,state=cache.get(url,kind,86400)
                else:v=cache.read(url);state='cache local' if v else 'sem cache'
                if v:
                    dh.validate(kind,v['data']);g['catalogs'][kind]={'status':state,'source':url,'records':len(v['data']['nodes'] if kind=='tree' else v['data']),'fetched':v.get('fetched'),'patch':'não confirmado'}
                else:g['catalogs'][kind]={'status':state,'source':url}
            except Exception as e:g['catalogs'][kind]={'status':type(e).__name__,'source':url}
        try:
            from craft_pool import pool,CLASSES
            data,meta=ci.catalogs(cache,game);base=next((k for k,v in data['bases'].items() if v.get('item_class') in CLASSES and v.get('domain')=='item' and v.get('release_state','released')=='released' and not v.get('implicits')),None)
            if not base:raise ValueError('Sem base comum')
            rows=pool(data['bases'],data['mods'],base,80,[],'both');g['scenario']={'base_id':base,'ilvl':80,'state':'hipotético sem mods','eligible':len(rows),'weight':str(sum(x.weight for x in rows)),'hashes':{k:v['sha256'] for k,v in meta.items()},'patch':'não confirmado'}
        except Exception as e:g['scenario_error']=type(e).__name__
        if export:
            try:
                path=export/(game.replace(' ','')+'_catalogos.zip');cb.export_bundle(cache,game,path);g['catalog_export']=path.name
            except Exception as e:g['catalog_export_error']=type(e).__name__
        if market_backend and market_leagues and market_leagues.get(game):
            try:g['market']=mv.inspect(cache,market_backend,game,market_leagues[game],sync_market,export_market)
            except Exception as e:g['market']={'status':type(e).__name__}
    result['readiness']={
        'desktop_core':{'python_3_11_plus':sys.version_info >= (3,11),'tkinter_importable':importlib.util.find_spec('tkinter') is not None,'sqlite3_importable':importlib.util.find_spec('sqlite3') is not None,'status':'environment_check_only'},
        'poe1_cli':'detected_not_validated' if result['engines']['pob']['in_path'] else 'missing_from_path',
        'poe2_cli':'detected_not_validated' if result['engines']['poe2']['discovered'] else 'not_discovered_default_locations',
        'economy_backend':'requested_not_certified' if market_backend else 'not_requested_in_this_report',
        'offer_provider':'external_authorized_collector_required',
        'build_feed':'authorized_source_required_for_live_meta',
        'gameplay':'manual_real_platform_validation_required',
        'release':'blocked' if result['release_blockers'] else 'human_review_required',
    }
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sync',action='store_true',help='Consultar somente catálogos públicos');p.add_argument('--engines',action='store_true',help='Executar ajuda da CLI local confiável');p.add_argument('--out',type=Path,required=True);p.add_argument('--export-catalogs',action='store_true',help='Exportar bases/mods públicos para validação offline');p.add_argument('--cache',type=Path,default=platform_support.data_dir()/'catalog-cache')
    p.add_argument('--market-backend',help='Backend de economia autorizado, opcional; não registrado no relatório')
    p.add_argument('--league-poe1');p.add_argument('--league-poe2');p.add_argument('--sync-market',action='store_true',help='Consultar backend autorizado explicitamente');p.add_argument('--export-market',action='store_true',help='Exportar preços públicos normalizados, sem URL/credenciais')
    a=p.parse_args()
    if (a.sync_market or a.export_market) and not (a.market_backend and (a.league_poe1 or a.league_poe2)):p.error('Informe backend e pelo menos uma liga')
    if a.market_backend:dh.backend_url(a.market_backend,'/test')
    a.out.mkdir(parents=True,exist_ok=True);dest=a.out/'diagnostico.json'
    if dest.exists():p.exit(1,'Escolha uma pasta nova; relatório existente não será sobrescrito.\n')
    r=report(dh.Cache(a.cache),a.sync,a.engines,a.out if a.export_catalogs else None,a.market_backend,{"PoE 1":a.league_poe1,"PoE 2":a.league_poe2},a.sync_market,a.out if a.export_market else None)
    with dest.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2)
    print('Relatório criado: '+str(dest));return 0
if __name__=='__main__':raise SystemExit(main())
