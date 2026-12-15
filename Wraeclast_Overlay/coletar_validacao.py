"""Single opt-in validation collection. No real profile files, private logs or tokens exported."""
import argparse,json,os,re,subprocess,sys,tempfile,time,zipfile
from pathlib import Path

HOME=Path(__file__).resolve().parent
SMOKES=('smoke_crafting_ui.py','smoke_market_ui.py','smoke_loot_ui.py','smoke_suite_ui.py','smoke_011_ui.py','smoke_012_ui.py','smoke_013_ui.py','smoke_014_ui.py','smoke_015_ui.py','smoke_016_ui.py','smoke_reward_016_ui.py','smoke_offer_018_ui.py','smoke_session_019_ui.py','smoke_advisor_020_ui.py','smoke_build_021_ui.py','smoke_022_ui.py','smoke_023_ui.py','smoke_024_ui.py','smoke_025_roulette_ui.py','smoke_027_stash_ui.py','smoke_028_leveling_ui.py','smoke_029_adaptive_ui.py','smoke_029_roulette_ui.py','smoke_030_builder_ui.py','smoke_031_target_ui.py','smoke_032_goal_ui.py','smoke_033_methods_ui.py','smoke_034_collection_ui.py','smoke_035_variants_ui.py','smoke_036_integrated_ui.py','smoke_036_bench_ui.py','smoke_037_tree_budget_ui.py','smoke_038_overlay_ui.py','smoke_039_overlay_item_ui.py','smoke_040_mechanics_ui.py','smoke_041_shopping_ui.py','smoke_041_candidates_ui.py','smoke_042_ready_ui.py','smoke_043_inventory_ui.py','smoke_048_build_mix_ui.py','smoke_049_templates_ui.py','smoke_050_upgrade_ui.py','smoke_051_build_data_ui.py','smoke_052_external_blueprints_ui.py','smoke_053_generated_items_ui.py','smoke_054_gem_tree_ui.py','smoke_055_composition_ui.py','smoke_056_tree_source_ui.py','smoke_057_gem_source_ui.py','smoke_058_poe2_source_ui.py','smoke_059_equipment_source_ui.py','smoke_060_performance_ui.py','smoke_061_gaming_ui.py','smoke_062_resources_ui.py','smoke_065_catalog_search_ui.py','smoke_066_frametime_ui.py','smoke_067_safe_window_ui.py','smoke_069_gpu_ui.py','smoke_071_adaptive_gaming_ui.py','smoke_072_anoint_ui.py')


def check(args,env,timeout=45,kind='status'):
    start=time.monotonic()
    try:
        p=subprocess.run([sys.executable,'-B',*args],cwd=HOME,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout,check=False)
        out=p.stdout.decode('utf-8',errors='replace');row={'status':'passed' if p.returncode==0 else 'failed','exit_code':p.returncode}
        if kind=='unit':
            m=re.search(r'Ran (\d+) tests? in',out)
            if m:row['tests']=int(m[1])
        if kind=='benchmark' and p.returncode==0:
            try:
                value=json.loads(out.strip().splitlines()[-1]);row['measurement']={k:value[k] for k in ('scope','platform','initialization_seconds','sample_seconds','cpu_percent_one_logical_core','initial_rss_bytes','peak_sampled_rss_bytes','final_rss_bytes','tabs')}
            except (ValueError,KeyError,IndexError,TypeError):row['status']='invalid_output'
        # No raw stdout, traceback, command lines or paths in shareable output.
    except subprocess.TimeoutExpired:row={'status':'timeout'}
    except OSError:row={'status':'unavailable'}
    row['duration_seconds']=round(time.monotonic()-start,3);return row


def run_checks(gui=True, web=False):
    # Separate temporary profile per subprocess, including Linux XDG installs.
    # A smoke that does not set WRAECLAST_DATA_DIR cannot contaminate the next one.
    def isolated(args,timeout=45,kind='status'):
        with tempfile.TemporaryDirectory(prefix='wr_checks_') as d:
            env=os.environ.copy();env.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
            return check(args,env,timeout,kind)
    r={'unit':isolated(['-m','unittest','discover','-q'],90,'unit'),'backend_fixture':isolated(['smoke_backend_013.py']),'gui':{}}
    if gui:
        for name in SMOKES:r['gui'][name]=isolated([name])
        r['benchmark']=isolated(['benchmark_overlay.py'],45,'benchmark')
    else:r['benchmark']={'status':'not_requested'}
    r['web']=isolated(['smoke_web_022.py'],60) if web else {'status':'not_requested'}
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--no-gui',action='store_true');p.add_argument('--web',action='store_true',help='Teste opcional com Playwright e Chromium');p.add_argument('--sync',action='store_true');p.add_argument('--engines',action='store_true');p.add_argument('--market-backend');p.add_argument('--league-poe1');p.add_argument('--league-poe2');p.add_argument('--sync-market',action='store_true');p.add_argument('--export-market',action='store_true');a=p.parse_args()
    if (a.sync_market or a.export_market) and not (a.market_backend and (a.league_poe1 or a.league_poe2)):p.error('Mercado exige backend e liga autorizados')
    a.out.mkdir(parents=True,exist_ok=False)
    print('Executando testes isolados; sem alterar perfis reais.',flush=True)
    checks=run_checks(not a.no_gui,a.web)
    print('Coletando diagnóstico e catálogos públicos.',flush=True)
    cmd=['validar_ambiente.py','--out',str(a.out),'--export-catalogs']
    for flag,on in [('--sync',a.sync),('--engines',a.engines),('--sync-market',a.sync_market),('--export-market',a.export_market)]:
        if on:cmd.append(flag)
    for flag,value in [('--market-backend',a.market_backend),('--league-poe1',a.league_poe1),('--league-poe2',a.league_poe2)]:
        if value:cmd.extend((flag,value))
    checks['diagnostic']=check(cmd,os.environ.copy(),180)
    (a.out/'testes_e_desempenho.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    # Only explicit public report names. No raw logs or profile backups.
    names={'diagnostico.json','testes_e_desempenho.json','PoE1_catalogos.zip','PoE2_catalogos.zip'}
    for item in a.out.iterdir():
        if item.name.startswith(('PoE1_market','PoE2_market')) and item.suffix=='.json':names.add(item.name)
    dest=a.out.with_suffix('.zip')
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for n in sorted(names):
            path=a.out/n
            if path.is_file() and not path.is_symlink():z.write(path,n)
    print('Pacote para revisão antes do envio: '+str(dest),flush=True)
    statuses=[checks['unit'],checks['backend_fixture'],checks['diagnostic'],*checks['gui'].values()]
    if not a.no_gui:statuses.append(checks['benchmark'])
    if a.web:statuses.append(checks['web'])
    return int(any(row['status']!='passed' for row in statuses))

if __name__=='__main__':raise SystemExit(main())
