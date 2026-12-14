"""Real UI path: repeated ordinary query, then replacement on disk."""
import os,tempfile,time,tkinter as tk,logging,json
from unittest.mock import patch
import datahub as dh
with tempfile.TemporaryDirectory() as d:
    os.environ.update(WRAECLAST_DATA_DIR=d,LOCALAPPDATA=d,WRAECLAST_OFFLINE='1',WRAECLAST_DIAGNOSTIC='1')
    from overlay import App
    root=tk.Tk();app=App(root);root.update()
    game=json.loads(app.current)[0];url=dh.catalog(game)['mods']
    row={'url':url,'kind':'mods','schema_version':1,'checked':1,'fetched':1,'data':{'a':{'name':'Life first'}}}
    app.hcache.write(url,row);app.hkind.set('mods');app.hquery.set('Life')
    def query(term):
        app.put(app.hout,'');app.hsearch();end=time.monotonic()+8
        while time.monotonic()<end:
            root.update();time.sleep(.04)
            if term in app.get(app.hout) and app.workers.available():return
        raise AssertionError(app.get(app.hout))
    query('Life first')
    with patch.object(app.hcache,'_read_entry',side_effect=AssertionError('unexpected decompression')):query('Life first')
    dh.Cache(app.hcache.folder).write(url,{**row,'data':{'b':{'name':'Life replacement'}}})
    query('Life replacement');assert 'Life first' not in app.get(app.hout)
    app.hcache.path(url).unlink();query('Sem cache válido')
    app.stop.set();root.destroy();logging.shutdown()
print('Local catalog UI search, repeat, replacement and deletion passed')
