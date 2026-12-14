"""Real subprocess I/O with a fake engine, not real PoB."""
import os,sys,time,tempfile,tkinter as tk,subprocess,json
from pathlib import Path
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=str(Path(d)/'data'),WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from test_intelligence import xml
    root=tk.Tk();app=App(root);root.update();app.game.set('PoE 2');app.switch();app.import_raw(xml());app.go('brain')
    fixture=Path(d)/'fixture.py';fixture.write_text('import sys,json\na=sys.argv[1:]\nif "--help" in a: print("--json --slot --target --offline")\nelif "--version" in a: print("fixture 1")\nelse: print(json.dumps({"fixture":True,"FullDPS":123,"TotalEHP":456}))\n')
    real=subprocess.Popen
    def spawn(args,**kw):return real([sys.executable,str(fixture),*args[1:]],**kw)
    def wait():
        end=time.monotonic()+12
        while app.job and time.monotonic()<end:root.update();time.sleep(.02)
        assert not app.job,app.status.get()
    with patch('brain_bridge.discover',return_value=sys.executable),patch('overlay.subprocess.Popen',side_effect=spawn),patch('overlay.messagebox.askyesno',return_value=True):
        app.brain('stats');wait();assert app.engine_receipt and app.engine_receipt['json_responses']==2,(app.get(app.brainout),app.status.get(),app.current);assert app.engine_receipt['semantic_validation']=='pending';assert app.engine_metrics_record['stats']['FullDPS']==123;assert '123.00' in app.get(app.intelout);assert 'CLI —' in app.get(app.intelout)
        dst=Path(d)/'receipt.json'
        with patch('overlay.filedialog.asksaveasfilename',return_value=str(dst)):app.export_engine_receipt()
        assert json.loads(dst.read_text())['action']=='stats'
        fixture.write_text('import sys\nprint("--json")\n')
        app.brain('stats');wait();assert app.engine_receipt is None;assert app.engine_metrics_record is None;assert 'não confirma' in app.get(app.brainout)
    app.stop.set();root.destroy();import logging;logging.shutdown()
print('UI: CLI fixture, preflight, JSON receipt, invalid contract blocked')
