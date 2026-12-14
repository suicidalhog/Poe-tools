"""Bounded, sequential evaluation of experimental candidates by a local trusted CLI.
Contract/JSON evidence is not semantic verification. No game interaction.
"""
import hashlib, os, subprocess, tempfile, time, uuid
from pathlib import Path
import build_variants as bv
import intelligence as bi
import engine_contract as ec
import engine_metrics as em

LIMIT=2*1024*1024


def runner(prefix,cwd,cancel,stop,deadline):
    env=os.environ.copy()
    for k in tuple(env):
        if any(s in k.upper() for s in ('POESESSID','POE_CN_SESSID','POE_COOKIE','POE_CN_COOKIE','POB2_CN_COOKIE')):env.pop(k,None)
    env.update(POB_LANG='en',POB_OFFLINE='1')
    def run(args,timeout=30):
        if cancel.is_set() or stop.is_set():raise ValueError('Lote cancelado')
        end=min(deadline,time.monotonic()+timeout)
        if time.monotonic()>=end:raise ValueError('Tempo total excedido')
        with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
            p=subprocess.Popen([*prefix,*args],cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                while p.poll() is None:
                    if cancel.is_set() or stop.is_set():raise ValueError('Lote cancelado')
                    if time.monotonic()>=end:raise ValueError('Tempo limite CLI')
                    if max(os.fstat(out.fileno()).st_size,os.fstat(err.fileno()).st_size)>LIMIT:raise ValueError('Saída CLI excessiva')
                    time.sleep(.05)
                if cancel.is_set() or stop.is_set():raise ValueError('Lote cancelado')
                if max(os.fstat(out.fileno()).st_size,os.fstat(err.fileno()).st_size)>LIMIT:raise ValueError('Saída CLI excessiva')
                if p.returncode:raise ValueError(f'CLI exit {p.returncode}')
                out.seek(0);return out.read(LIMIT+1).decode('utf-8')
            finally:
                if p.poll() is None:p.kill();p.wait()
    return run


def evaluate(game,rows,run,confirmed=False):
    if confirmed is not True:raise ValueError('Confirme mesmo motor e cenário de combate')
    if game not in ('PoE 1','PoE 2') or not 1<=len(rows)<=bv.MAX_VARIANTS:raise ValueError('Lote inválido')
    ids=set();config=None;total=0
    for row in rows:
        raw=row['raw_pob'];s=bi.snapshot(raw);h=bv.fingerprint(raw);total+=len(raw.encode())
        if total>bv.MAX_BYTES or h!=row['fingerprint'] or s['hash']!=row['hash'] or h in ids:raise ValueError('Candidato alterado, duplicado ou excessivo')
        ids.add(h);context=(s['class'],s['asc'],s['level'],s['patch'],s['config'])
        if any(not x or x=='?' for x in context) or (config is not None and context!=config):raise ValueError('Configuração, personagem ou patch divergente')
        config=context
    results=[];errors=[];version=run(['--version'],20).strip()
    if not version or len(version)>4096:raise ValueError('Versão CLI não identificável')
    token=uuid.uuid4().hex[:16]
    with tempfile.TemporaryDirectory(prefix='wr_batch_') as d:
        path=Path(d)/'candidate.xml'
        # Contract shared by all rows, unique load target per candidate.
        checked=ec.preflight(game,bi.cli_commands(game,'stats',path,'wraeclast_batch_'+token+'_0'),lambda a:run(a,20))
        for i,row in enumerate(rows):
            try:
                path.write_text(row['raw_pob'],encoding='utf-8')
                commands=bi.cli_commands(game,'stats',path,'wraeclast_batch_'+token+'_'+str(i))
                load=ec.decode(run(commands[0],90))
                output=run(commands[1],90);stats=em.metrics(ec.decode(output))
                if not stats or stats['FullDPS']<=0 or stats['TotalEHP']<=0:raise ValueError('Schema sem DPS/EHP positivos reconhecidos')
                results.append({'name':row['name'],'fingerprint':row['fingerprint'],'dps':stats['FullDPS'],'ehp':stats['TotalEHP'],'stats':stats,'response_sha256':hashlib.sha256(output.encode()).hexdigest()})
            except (ValueError,OSError,RuntimeError,UnicodeError) as e:
                errors.append(f'Candidato {i+1}: {str(e)[:200]}');break
    # Never compare across a failed or incomplete batch.
    complete=len(results)==len(rows)
    for a in results:a['pareto']=None if not complete else not any(b['dps']>=a['dps'] and b['ehp']>=a['ehp'] and (b['dps']>a['dps'] or b['ehp']>a['ehp']) for b in results)
    return {'at':time.time(),'game':game,'status':'CLI_JSON_ONLY_NOT_SEMANTICALLY_VERIFIED','complete':complete,'results':results,'errors':errors,'pending':len(rows)-len(results),'version_sha256':hashlib.sha256(version.encode()).hexdigest(),'commands_checked':checked}


def rank_budget(batch,rows,costs,unit,budget,confirmed=False):
    """Three-axis Pareto for a single complete CLI batch with explicit costs.
    No exchange rate inference; unknown cost is never assumed zero.
    """
    import lootcraft as lc
    if confirmed is not True:raise ValueError('Confirme custos totais e moeda comparáveis')
    if batch.get('complete') is not True or batch.get('status')!='CLI_JSON_ONLY_NOT_SEMANTICALLY_VERIFIED':raise ValueError('Lote CLI incompleto')
    unit=lc.short(unit,40);budget=lc.number(budget)
    ids={r['fingerprint'] for r in rows};results=batch['results']
    if not 1<=len(rows)<=bv.MAX_VARIANTS or len(ids)!=len(rows) or len(results)!=len(rows) or {r['fingerprint'] for r in results}!=ids or set(costs)!=ids:raise ValueError('Custos ou métricas não correspondem ao lote completo')
    out=[]
    for r in results:
        cost=lc.number(costs[r['fingerprint']]);dps=lc.number(r['dps'],0.000001,1e18);ehp=lc.number(r['ehp'],0.000001,1e18)
        if cost<=budget:out.append(dict(r,cost=cost,dps=dps,ehp=ehp))
    for a in out:
        a['pareto']=not any(b['cost']<=a['cost'] and b['dps']>=a['dps'] and b['ehp']>=a['ehp'] and (b['cost']<a['cost'] or b['dps']>a['dps'] or b['ehp']>a['ehp']) for b in out)
    return {'rows':sorted(out,key=lambda r:(not r['pareto'],r['cost'],-r['dps'],-r['ehp'],r['fingerprint'])),'unit':unit,'budget':budget,'status':'MANUAL_COSTS_CLI_UNVERIFIED'}
