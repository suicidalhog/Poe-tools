import os,tempfile,tkinter as tk,logging,time,json
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
from test_market_comparables import RAW,fixture
from test_leveling_loadout import XML
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from compact_overlay_ui import open_compact,hot_item
    from offer_session import session
    import engine_metrics
    root=tk.Tk();app=App(root);root.update();app.import_raw(XML);app.lv.set('15');root.update();w=open_compact(app);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(name):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==name).invoke();root.update()
    def text():return w.item_widget.get('1.0','end')
    def wait(widget,needle):
        end=time.monotonic()+4
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if needle in widget.get('1.0','end'):return
        raise AssertionError(widget.get('1.0','end'))
    game,league=app.qscope();doc=fixture();doc.update(game=game,league=league,observed_at=time.time()-2);p=Path(d)/'offers.json';p.write_text(json.dumps(doc));session(app).import_snapshot(app.current,game,league,p,True)
    root.clipboard_clear();root.clipboard_append(RAW);hot_item(app);root.update();assert 'Mediana: 3 Divine' in text(),text()
    assert app.get(app.lootraw)==''
    root.clipboard_clear();root.clipboard_append('other text');click('Loot Inspector');assert app.get(app.lootraw)==RAW;assert 'mediana 3 Divine' in app.get(app.lootout)
    session(app).clear_import(app.current,game,league);wait(w.item_widget,'Preço ocultado');assert '3 Divine' not in text()
    click('Reavaliar');assert 'Preço desconhecido' in text()
    app.engine_metrics_record=engine_metrics.record(app.current,app.raw_pob,{'FullDPS':12345,'TotalEHP':67890});wait(w.summary_widget,'Métricas CLI desta sessão');assert '12,345.00' in w.summary_widget.get('1.0','end')
    app.engine_metrics_record['at']=time.time()-3700;click('Atualizar');assert 'Métricas CLI' not in w.summary_widget.get('1.0','end')
    app.char.set('Outro');app.switch();root.update();click('Loot Inspector');assert 'Sem item deste perfil' in text();wait(w.item_widget,'Perfil mudou')
    root.clipboard_clear();root.clipboard_append('invalid');click('Ler item copiado');assert 'Item indisponível' in text()
    w.destroy();root.update();root.clipboard_clear();root.clipboard_append(RAW);hot_item(app);root.update();assert app.get(app.new)==RAW
    app.stop.set();root.destroy();logging.shutdown()
print('Overlay quick check: local prices, explicit clipboard, transfer, invalidation, metrics and scope OK')
