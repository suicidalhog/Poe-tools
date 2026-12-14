"""Portable offline RePoE catalog transfer, never includes market/profile/token files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform_support
import time
import zipfile
import datahub as dh
import craft_intelligence as ci

KINDS=('bases','mods')
LIMIT=dh.MAX


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def export_bundle(cache, game, output):
    data,meta=ci.catalogs(cache,game)
    if meta['bases'].get('pair_sha256'):raise ValueError('Par versionado ativo; use o ZIP original ou desative a seleção para exportar cache móvel.')
    manifest={'format':1,'game':game,'catalogs':{}}
    payload={}
    for k in KINDS:
        raw=encode(data[k])
        if len(raw)>LIMIT:raise ValueError('Catálogo excede o limite')
        payload[k+'.json']=raw
        manifest['catalogs'][k]={'url':meta[k]['url'],'fetched':meta[k]['fetched'],'sha256':hashlib.sha256(raw).hexdigest(),'count':len(data[k])}
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        z.writestr('manifest.json',encode(manifest))
        for name,raw in payload.items():z.writestr(name,raw)
    return manifest


def inspect_bundle(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if sorted(names)!=['bases.json','manifest.json','mods.json']:raise ValueError('Conteúdo inesperado; não extraído')
        if any(i.file_size>(65536 if i.filename=='manifest.json' else LIMIT) for i in z.infolist()):raise ValueError('Tamanho excessivo')
        manifest=json.loads(z.read('manifest.json'))
        if not isinstance(manifest,dict) or manifest.get('format')!=1 or manifest.get('game') not in ('PoE 1','PoE 2'):raise ValueError('Manifesto inválido')
        urls=dh.catalog(manifest['game']);meta=manifest.get('catalogs')
        if not isinstance(meta,dict) or set(meta)!=set(KINDS):raise ValueError('Metadados inválidos')
        data={}
        for k in KINDS:
            row=meta[k];raw=z.read(k+'.json')
            if not isinstance(row,dict) or row.get('url')!=urls[k] or row.get('sha256')!=hashlib.sha256(raw).hexdigest():raise ValueError('Origem ou hash divergente: '+k)
            stamp=row.get('fetched')
            if not isinstance(stamp,(int,float)) or isinstance(stamp,bool) or not 0<stamp<=time.time()+60:raise ValueError('Data inválida')
            value=json.loads(raw)
            if not isinstance(value,dict) or not value or any(not isinstance(x,dict) for x in value.values()) or len(value)!=row.get('count'):raise ValueError('Catálogo inválido: '+k)
            data[k]=value
        return manifest,data


def import_bundle(path,folder):
    manifest,data=inspect_bundle(path)
    folder=Path(folder)
    # Only an empty/new isolated directory, no overwrites of live caches.
    if folder.exists() and any(folder.iterdir()):raise ValueError('Destino não vazio; escolha pasta isolada nova')
    folder.mkdir(parents=True,exist_ok=True)
    cache=dh.Cache(folder)
    written=[]
    try:
        for k in KINDS:
            row=manifest['catalogs'][k];url=row['url'];written.append(cache.path(url))
            cache.write(url,{'schema_version':1,'kind':k,'url':url,'checked':row['fetched'],'fetched':row['fetched'],'data':data[k]})
        ci.catalogs(cache,manifest['game'])
    except BaseException:
        for p in written:p.unlink(missing_ok=True)
        raise
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    e=sub.add_parser('export');e.add_argument('--game',choices=['PoE 1','PoE 2'],required=True);e.add_argument('--out',type=Path,required=True)
    e.add_argument('--cache',type=Path,default=platform_support.data_dir()/'catalog-cache')
    i=sub.add_parser('import');i.add_argument('--file',type=Path,required=True);i.add_argument('--dest',type=Path,required=True)
    v=sub.add_parser('inspect');v.add_argument('--file',type=Path,required=True)
    a=p.parse_args()
    try:
        result=export_bundle(dh.Cache(a.cache),a.game,a.out) if a.cmd=='export' else import_bundle(a.file,a.dest) if a.cmd=='import' else inspect_bundle(a.file)[0]
        print(json.dumps(result,indent=2,ensure_ascii=True));return 0
    except (ValueError,OSError,zipfile.BadZipFile,KeyError,TypeError) as exc:
        p.exit(1,'Falha: '+str(exc)+'\n')

if __name__=='__main__':raise SystemExit(main())
