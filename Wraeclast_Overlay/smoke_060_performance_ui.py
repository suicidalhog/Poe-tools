import os,tempfile,time,logging,tkinter as tk
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App,CONFIG
    from performance_ui import open_preferences
    from compact_overlay_ui import open_compact
    import storage,performance as perf
    root=tk.Tk();app=App(root);root.update()
    import sys
    assert not any(m in sys.modules for m in ('craft_target_ui','build_variants_ui','unified_advisor_ui'))
    assert app.policy==perf.POLICIES['Equilibrado'];assert app._clock_id is None
    w=open_preferences(app);root.update();assert w.winfo_exists();w.destroy()
    assert app.apply_preferences({'mode':'Econômico','palette':'Alto contraste','font':11,'pin':False,'motion':True})
    assert app.policy.idle_poll==500 and app.notes.cget('bg')=='#17191e' and not app.pin.get()
    assert storage.read_db(CONFIG)['appearance']['mode']=='Econômico'
    app.put(app.notes,'before');app.put(app.notes,'after');assert root.tk.call(app.notes._w,'edit','canundo')==0
    n=app._text_updates;app.put(app.notes,'after');assert app._text_updates==n
    app.notes.insert('end',' typed');assert root.tk.call(app.notes._w,'edit','canundo')==1
    assert app.save();n=app.writer.writes;assert app.save() and app.writer.writes==n
    app.start_timer();assert app._clock_id is not None;app.pause_timer();assert app._clock_id is None
    old=app._poll_id;app.apply_preferences({'mode':'Responsivo'});assert app._poll_id!=old
    w=open_compact(app);root.update();w.withdraw();root.update();w.deiconify();root.update();w.destroy()
    app.stop.set();root.destroy();logging.shutdown()
print('Preferences, persisted appearance, idle timers, text undo and compact UI passed')
