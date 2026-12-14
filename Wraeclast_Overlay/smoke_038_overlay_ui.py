import os,tempfile,tkinter as tk,logging,time
from tkinter import ttk
from unittest.mock import patch
from test_leveling_loadout import XML
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from compact_overlay_ui import open_compact,open_web
    root=tk.Tk();app=App(root);root.update();w=open_compact(app);root.update();assert 'Nenhum PoB' in w.summary_widget.get('1.0','end')
    app.import_raw(XML);app.lv.set('15');deadline=time.monotonic()+3
    while 'Upgrade Wand' not in w.summary_widget.get('1.0','end') and time.monotonic()<deadline:root.update();time.sleep(.05)
    assert 'Upgrade Wand' in w.summary_widget.get('1.0','end');assert open_compact(app) is w
    with patch('compact_overlay_ui.importlib.util.find_spec',return_value=None):assert open_web(app) is w
    assert 'WebView opcional ausente' in app.status.get()
    app.lv.set('25');deadline=time.monotonic()+3
    while 'nível informado 25' not in w.summary_widget.get('1.0','end') and time.monotonic()<deadline:root.update();time.sleep(.05)
    assert 'nível informado 25' in w.summary_widget.get('1.0','end');assert 'Upgrade Wand' not in w.summary_widget.get('1.0','end');assert app.raw_pob==XML
    w.destroy();root.update();w2=open_compact(app);assert w2 is not w;app.stop.set();root.destroy();logging.shutdown()
print('Overlay compacto: contexto ativo, atualização, fallback e reabertura aprovados')
