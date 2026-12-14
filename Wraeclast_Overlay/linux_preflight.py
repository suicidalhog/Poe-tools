"""Local launch diagnostics: no network, installation, or writes."""
import argparse,json,os,shutil,sqlite3,sys
import platform_support


def inspect(headless=False, env=None):
    env = os.environ if env is None else env
    result={'python':'.'.join(map(str,sys.version_info[:3])), 'python_ok':sys.version_info >= (3,11), 'sqlite':sqlite3.sqlite_version, 'session':platform_support.desktop_info(env)['session'], 'display_configured':bool(env.get('DISPLAY')), 'tk_import':False, 'tk_window':None, 'data_volume_free_bytes':None, 'warnings':[], 'errors':[]}
    if not result['python_ok']: result['errors'].append('Python 3.11 ou superior necessário.')
    try:
        import tkinter as tk
        result['tk_import']=True
        if not headless:
            if not result['display_configured']: result['errors'].append('DISPLAY ausente: abra uma sessão X11/XWayland ou use --headless-check.')
            else:
                root=None
                try:
                    root=tk.Tk(); root.withdraw(); result['tk_window']=True
                except tk.TclError:
                    result['tk_window']=False; result['errors'].append('Tk não conseguiu abrir DISPLAY. Verifique XWayland/autorização da sessão.')
                finally:
                    if root is not None: root.destroy()
    except ImportError: result['errors'].append('Tkinter ausente. Instale pelo gerenciador de pacotes da distribuição.')
    try:
        target=platform_support.data_dir(env)
        parent=next((p for p in (target,*target.parents) if p.is_dir()),None)
        if parent is None: raise OSError('volume ausente')
        result['data_volume_free_bytes']=shutil.disk_usage(parent).free
        if not os.access(parent,os.W_OK|os.X_OK): result['errors'].append('Pasta de dados não gravável.')
        if target.exists() and not target.is_dir(): result['errors'].append('Destino de dados não é uma pasta.')
        if result['data_volume_free_bytes']<256*1024*1024: result['warnings'].append('Menos de 256 MiB livres no volume de dados.')
    except (ValueError,OSError): result['errors'].append('Pasta ou volume de dados inválido.')
    if result['session']=='wayland': result['warnings'].append('Wayland: requer XWayland para Tk; fixação e atalhos dependem do compositor.')
    if hasattr(os,'geteuid') and os.geteuid()==0: result['warnings'].append('Não execute o overlay como root em uso normal.')
    result['ok']=not result['errors']; return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--headless',action='store_true');a=p.parse_args()
    r=inspect(a.headless);print(json.dumps(r,ensure_ascii=False,indent=2));return int(not r['ok'])

if __name__=='__main__':raise SystemExit(main())
