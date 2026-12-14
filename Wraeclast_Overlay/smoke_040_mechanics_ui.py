import os,tempfile,tkinter as tk,logging,time
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    os.environ.update(LOCALAPPDATA=d,WRAECLAST_DATA_DIR=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    from compact_overlay_ui import open_compact
    root=tk.Tk();app=App(root);root.update();w=open_compact(app);root.update()
    def children(w):
        for c in w.winfo_children():yield c;yield from children(c)
    def click(w,n):next(c for c in children(w) if isinstance(c,ttk.Button) and c.cget('text')==n).invoke();root.update()
    game,league=app.qscope();now=time.time()
    app.market_history.record(game,league,'id','fixture',[dict(name='Exalted Orb',category='Currency',price=2,unit='Chaos',fetched=now-10)],now)
    click(w,'Recompensas');r=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Recompensas e recursos'))
    raw,out=[c for c in children(r) if isinstance(c,tk.Text)];click(r,'Otimizar com preços');assert 'Confirme' in app.get(out),app.get(out)
    next(c for c in children(r) if isinstance(c,ttk.Checkbutton)).invoke();click(r,'Otimizar com preços');assert 'Líquido imediato estimado: 5 Chaos' in app.get(out),app.get(out);assert 'Adiar B — reserva, não recebida' in app.get(out)
    raw.insert('end',' ');root.update();click(r,'Otimizar com preços');assert 'Confirme' in app.get(out)
    app.put(app.mraw,'Custom danger modifier');app.put(app.mcustom,'Custom danger');click(w,'Advisor');advisor=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel) and c.title().startswith('Advisor unificado'));assert 'Regra personalizada' in app.get([c for c in children(advisor) if isinstance(c,tk.Text)][-1])
    click(w,'Mapas em lote');assert any(isinstance(c,tk.Toplevel) and c.title().startswith('Map Inspector') for c in root.winfo_children())
    app.char.set('Outro');app.switch();root.update();click(r,'Otimizar com preços');assert 'Perfil mudou' in app.get(out)
    app.stop.set();root.destroy();logging.shutdown()
print('Mechanics market + overlay shortcuts: local prices, confirmation and scope passed')
