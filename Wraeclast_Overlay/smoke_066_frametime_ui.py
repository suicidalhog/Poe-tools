import logging, os, tempfile, time, tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    import frametime_ui as ui
    p=Path(d)/'sample.csv';p.write_text('Application,ProcessID,SwapChainAddress,MsBetweenPresents\na,1,0x1,10\na,1,0x1,20\n',encoding='utf-8')
    r=tk.Tk();app=App(r);r.update()
    def find(w,cls,text=None):
        for x in w.winfo_children():
            if isinstance(x,cls) and (text is None or x.cget('text')==text):return x
            y=find(x,cls,text)
            if y is not None:return y
    w=ui.open_analyzer(app);assert ui.open_analyzer(app) is w
    b=find(w,ttk.Button,'Importar CSV');out=find(w,tk.Text)
    assert 'Nenhuma coleta' in out.get('1.0','end')
    with patch.object(ui.filedialog,'askopenfilename',return_value=str(p)):b.invoke()
    end=time.monotonic()+5
    while 'FPS por intervalos' not in out.get('1.0','end') and time.monotonic()<end:r.update();time.sleep(.02)
    text=out.get('1.0','end');assert '66.67' in text and 'P50/P95/P99' in text and 'Não mede GPU' in text,text
    second=Path(d)/'after.csv';second.write_text('Application,ProcessID,SwapChainAddress,MsBetweenPresents\na,2,0x2,5\na,2,0x2,10\n',encoding='utf-8')
    with patch.object(ui.filedialog,'askopenfilename',side_effect=[str(p),str(second)]):find(w,ttk.Button,'Comparar 2 CSVs').invoke()
    end=time.monotonic()+5
    while 'Comparação antes' not in out.get('1.0','end') and time.monotonic()<end:r.update();time.sleep(.02)
    text=out.get('1.0','end');assert '+100.00%' in text and 'não provam causalidade' in text,text
    w.destroy();r.update();assert app.frametime_window is None and app.workers.available()
    app.stop.set();r.destroy();logging.shutdown()
print('Frametime offline import and native dialog passed')
