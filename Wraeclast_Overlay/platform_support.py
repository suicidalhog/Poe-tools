"""Local desktop platform helpers. No registry writes, recursive scans, or game input."""
import os, sys, re, shutil, subprocess, webbrowser
from pathlib import Path

GAMES={'PoE 1':('238960','Path of Exile'),'PoE 2':('2694490','Path of Exile 2')}

def data_dir(env=None,home=None,system=None):
    env=os.environ if env is None else env;home=Path.home() if home is None else Path(home);system=sys.platform if system is None else system
    explicit=env.get('WRAECLAST_DATA_DIR')
    if explicit:
        p=Path(explicit).expanduser()
        if not p.is_absolute():raise ValueError('WRAECLAST_DATA_DIR precisa ser absoluto')
        return p
    # Preserve LOCALAPPDATA override, including existing isolated smoke tests.
    if env.get('LOCALAPPDATA'):return Path(env['LOCALAPPDATA'])/'WraeclastOverlay'
    old=home/'WraeclastOverlay'
    if system.startswith('linux') and not old.exists():
        xdg=Path(env.get('XDG_DATA_HOME') or home/'.local/share')
        if not xdg.is_absolute():xdg=home/'.local/share'
        return xdg/'WraeclastOverlay'
    return old

def desktop_info(env=None,system=None):
    env=os.environ if env is None else env;system=sys.platform if system is None else system
    if system=='win32':session='windows'
    elif env.get('WAYLAND_DISPLAY') or env.get('XDG_SESSION_TYPE','').lower()=='wayland':session='wayland'
    elif env.get('DISPLAY'):session='x11'
    else:session='unknown'
    return {'session':session,'global_shortcuts_supported':system=='win32','local_shortcuts_supported':True,'hud_topmost':'window_manager_dependent','steam_log_discovery':system=='win32' or system.startswith('linux')}

def _unique(paths):
    seen=set()
    for p in paths:
        try:k=os.path.normcase(str(p.resolve()))
        except (OSError,RuntimeError):continue
        if k not in seen:seen.add(k);yield p

def _read_small(path):
    try:
        with path.open('rb') as f:raw=f.read(1024*1024+1)
        return raw.decode('utf-8-sig',errors='replace') if len(raw)<=1024*1024 else ''
    except OSError:return ''

def _vdf_values(text,key):
    # Only quoted scalar keys, no evaluation. Steam escapes backslash and quote.
    for m in re.finditer(r'(?im)^\s*"'+re.escape(key)+r'"\s+"((?:\\.|[^"\\])*)"',text):
        yield re.sub(r'\\([\\"])',r'\1',m.group(1))

def steam_roots(env=None,home=None,system=None):
    env=os.environ if env is None else env;home=Path.home() if home is None else Path(home);system=sys.platform if system is None else system
    if system=='win32':
        return list(_unique([Path(env[k])/'Steam' for k in ('ProgramFiles(x86)','ProgramFiles') if env.get(k)]))
    if not system.startswith('linux'):return []
    xdg=Path(env.get('XDG_DATA_HOME') or home/'.local/share');xdg=xdg if xdg.is_absolute() else home/'.local/share'
    return list(_unique([home/'.steam/steam',home/'.steam/root',xdg/'Steam',home/'.var/app/com.valvesoftware.Steam/.local/share/Steam']))

def steam_libraries(roots):
    paths=[]
    for root in list(roots)[:12]:
        root=Path(root);paths.append(root)
        for value in list(_vdf_values(_read_small(root/'steamapps/libraryfolders.vdf'),'path'))[:32]:
            p=Path(value)
            if p.is_absolute():paths.append(p)
    return list(_unique(paths))[:48]

def client_logs(game,env=None,home=None,system=None,roots=None,extra=()):
    if game not in GAMES:raise ValueError('Jogo inválido')
    env=os.environ if env is None else env;home=Path.home() if home is None else Path(home);system=sys.platform if system is None else system
    appid,name=GAMES[game];paths=[]
    for root in steam_libraries(steam_roots(env,home,system) if roots is None else roots):
        sa=root/'steamapps';manifest=_read_small(sa/f'appmanifest_{appid}.acf')
        names=list(_vdf_values(manifest,'installdir'))[:1] or [name]
        for folder in names:
            if folder not in ('','.','..') and not any(c in folder for c in '/\\:\x00'):
                paths.append(sa/'common'/folder/'logs/Client.txt')
        # Conventional standalone installation inside this specific Proton prefix.
        for pf in ('Program Files','Program Files (x86)'):
            paths.append(sa/'compatdata'/appid/'pfx/drive_c'/pf/'Grinding Gear Games'/name/'logs/Client.txt')
    if system=='win32':
        for key in ('ProgramFiles','ProgramFiles(x86)'):
            if env.get(key):paths.append(Path(env[key])/'Grinding Gear Games'/name/'logs/Client.txt')
    for p in list(extra)[:16]:
        p=Path(p);paths.append(p if p.name.lower()=='client.txt' else p/'logs/Client.txt')
    return [p for p in _unique(paths) if p.is_file()][:32]

def open_folder(path):
    path=Path(path).resolve()
    if not path.is_dir():raise ValueError('Pasta inexistente')
    if os.name=='nt':os.startfile(str(path));return True
    exe=shutil.which('xdg-open')
    if exe:subprocess.Popen([exe,str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);return True
    return webbrowser.open(path.as_uri())
