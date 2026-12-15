import os,tempfile,tkinter as tk,logging
from unittest.mock import patch
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d, WRAECLAST_OFFLINE='1', WRAECLAST_DIAGNOSTIC='1')
    from overlay import App, CONFIG
    import storage
    from compact_overlay_ui import open_compact,open_web
    root=tk.Tk(); app=App(root,safe_window=True);root.update()
    assert app.preferences['pin'] and not app.pin.get()
    assert str(app.pin_button.cget('state'))=='disabled'
    assert not root.attributes('-topmost')
    app.pin.set(True);app.set_pin();assert not app.pin.get()
    assert app.apply_preferences({'mode':'Econômico','pin':False})
    assert storage.read_db(CONFIG)['appearance']['pin'] is True
    assert not root.attributes('-topmost')
    with patch('compact_overlay_ui.importlib.util.find_spec',side_effect=AssertionError('Web não deve ser iniciado')):
        w=open_web(app)
    root.update();assert not w.attributes('-topmost');assert open_compact(app) is w
    w.withdraw();root.update();w.deiconify();root.update();w.destroy();root.update()
    assert w.window_trace.count>=3
    root.withdraw();root.update();app.toggle();root.update();assert root.state()=='normal'
    app.show_diag();assert 'Janela segura: True' in app.get(app.diagout)
    app.stop.set();root.destroy();logging.shutdown()
    text=(Path(d)/'overlay.log').read_text(encoding='utf-8')
    assert 'janela_segura=True' in text and 'Janela compact:' in text
print('Janela segura, perfil preservado, Web desativado e eventos no log aprovados')
