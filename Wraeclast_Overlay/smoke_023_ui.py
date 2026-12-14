import os,tempfile,tkinter as tk
from pathlib import Path
from unittest.mock import patch
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=str(Path(d)/'WraeclastOverlay'),WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,DATA
    root=tk.Tk();app=App(root);root.update()
    log=Path(d)/'Client.txt';log.write_text('test')
    with patch('platform_support.client_logs',return_value=[log]):app.discover_log();root.update()
    w=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and 'Client.txt' in c.title())
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')=='Usar selecionado').invoke();assert app.logpath.get()==str(log);assert not app.logwatch
    app.open_hud();root.update();app.hud_compact.set(True);app.update_hud();assert 'Próximo:' not in app.hudlabel.cget('text');app.hud_compact.set(False);app.update_hud();assert 'Próximo:' in app.hudlabel.cget('text')
    assert root.bind('<Control-Shift-F12>');app.show_diag();assert 'Sistema:' in app.get(app.diagout);assert DATA==Path(d)/'WraeclastOverlay';assert len(app.tabs)==18
    app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: seleção de Client.txt, HUD compacto e atalhos locais OK')
