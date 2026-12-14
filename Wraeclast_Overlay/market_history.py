"""Local bounded market history. No network, no game inputs, no account data."""
import hashlib, json, math, sqlite3, time
from contextlib import contextmanager
from pathlib import Path

MAX_ROWS=100_000
MAX_WATCH=200
MAX_BATCH=20_000
RETENTION=90*86400

def text(value,limit=200,empty=False):
    if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 for c in value) or (not empty and not value.strip()):raise ValueError('Texto inválido')
    return value.strip()

def numeric(value,positive=False):
    if type(value) not in (int,float) or not math.isfinite(value) or value<0 or value>1e15 or (positive and value==0):raise ValueError('Valor inválido')
    return float(value)

def source_id(base):return hashlib.sha256(base.strip().rstrip('/').encode()).hexdigest()[:24]

def freshness(game,stamp,now=None):
    now=time.time() if now is None else now
    return 0<stamp<=now and now-stamp < (3600 if game=='PoE 2' else 900)

def scope(game,league):
    if game not in ('PoE 1','PoE 2'):raise ValueError('Jogo inválido')
    return game,text(league)

class History:
    def __init__(self,path):self.path=Path(path)
    @contextmanager
    def db(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        c=sqlite3.connect(self.path,timeout=2)
        try:
            c.row_factory=sqlite3.Row
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('PRAGMA auto_vacuum=INCREMENTAL')
            version=c.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0,1):raise ValueError('Versão de banco incompatível')
            if version==0:
                c.executescript('''CREATE TABLE IF NOT EXISTS series(id TEXT PRIMARY KEY, game TEXT, league TEXT, ident TEXT, source TEXT, category TEXT, name TEXT, base TEXT, variant TEXT, corrupted TEXT, unit TEXT);
                CREATE INDEX IF NOT EXISTS series_scope ON series(game,league,category,name);
                CREATE TABLE IF NOT EXISTS prices(series TEXT REFERENCES series(id) ON DELETE CASCADE, stamp REAL, price REAL, PRIMARY KEY(series,stamp));
                CREATE INDEX IF NOT EXISTS prices_stamp ON prices(stamp);
                CREATE TABLE IF NOT EXISTS watch(series TEXT PRIMARY KEY REFERENCES series(id) ON DELETE CASCADE, direction TEXT, threshold REAL);
                PRAGMA user_version=1;''')
            with c:yield c
        finally:c.close()
    def record(self,game,league,ident,source,rows,now=None):
        game,league=scope(game,league);ident=text(ident);source=text(source,100);now=time.time() if now is None else now
        if len(rows)>MAX_BATCH:raise ValueError('Lote excede limite')
        batch={};ambiguous=set();skipped=0
        for row in rows:
            try:
                stamp=numeric(row['fetched'],True);price=numeric(row['price']);cor=row.get('corrupted')
                if stamp>now or stamp<now-RETENTION:raise ValueError('Data fora da janela')
                if cor is not None and type(cor) is not bool:raise ValueError('Estado de corrupção inválido')
                key=(game,league,ident,source,text(row['category']),text(row['name']),text(row.get('base') or '',empty=True),text(row.get('variant') or '',empty=True),str(cor),text(row['unit']))
                sid=hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest(); k=(sid,stamp)
                if k in batch:ambiguous.add(k)
                batch[k]=(key,price)
            except (ValueError,TypeError,KeyError,AttributeError):skipped+=1
        inserted=0
        with self.db() as c:
            for (sid,stamp),(key,price) in batch.items():
                if (sid,stamp) in ambiguous:continue
                c.execute('INSERT OR IGNORE INTO series VALUES(?,?,?,?,?,?,?,?,?,?,?)',(sid,*key))
                inserted+=c.execute('INSERT OR IGNORE INTO prices VALUES(?,?,?)',(sid,stamp,price)).rowcount
            c.execute('DELETE FROM prices WHERE stamp<?',(now-RETENTION,))
            count=c.execute('SELECT COUNT(*) FROM prices').fetchone()[0]
            if count>MAX_ROWS:c.execute('DELETE FROM prices WHERE rowid IN (SELECT rowid FROM prices ORDER BY stamp,rowid LIMIT ?)',(count-MAX_ROWS,))
            c.execute('DELETE FROM series WHERE NOT EXISTS(SELECT 1 FROM prices WHERE prices.series=series.id) AND NOT EXISTS(SELECT 1 FROM watch WHERE watch.series=series.id)')
            c.execute('PRAGMA incremental_vacuum(32)')
        return inserted,skipped+len(ambiguous)
    def latest(self,game,league,query='',category='',watch_only=False,limit=300):
        game,league=scope(game,league);q=text(query,empty=True);category=text(category,empty=True);limit=max(1,min(500,int(limit)))
        with self.db() as c:
            return [dict(r) for r in c.execute('''SELECT s.*,p.stamp,p.price,w.direction,w.threshold FROM series s LEFT JOIN prices p ON p.series=s.id AND p.stamp=(SELECT MAX(stamp) FROM prices WHERE series=s.id) LEFT JOIN watch w ON w.series=s.id WHERE game=? AND league=? AND (?='' OR category=?) AND instr(lower(name),lower(?))>0 AND (?=0 OR w.series IS NOT NULL) AND (p.stamp IS NOT NULL OR w.series IS NOT NULL) ORDER BY name,variant,source LIMIT ?''',(game,league,category,category,q,int(watch_only),limit))]
    def exact(self,game,league,name,limit=100):
        game,league=scope(game,league);name=text(name);limit=max(1,min(200,int(limit)))
        with self.db() as c:
            return [dict(r) for r in c.execute('''SELECT s.*,p.stamp,p.price FROM series s JOIN prices p ON p.series=s.id AND p.stamp=(SELECT MAX(stamp) FROM prices WHERE series=s.id) WHERE game=? AND league=? AND lower(name)=lower(?) ORDER BY p.stamp DESC,s.id LIMIT ?''',(game,league,name,limit))]
    def points(self,game,league,sid,limit=120):
        game,league=scope(game,league)
        with self.db() as c:return [dict(r) for r in c.execute('SELECT p.stamp,p.price FROM prices p JOIN series s ON s.id=p.series WHERE s.game=? AND s.league=? AND s.id=? ORDER BY p.stamp DESC LIMIT ?',(game,league,sid,max(1,min(500,int(limit)))))]
    def watch(self,game,league,sid,direction,threshold):
        game,league=scope(game,league)
        if direction not in ('below','above','favorite'):raise ValueError('Alerta inválido')
        threshold=None if direction=='favorite' else numeric(threshold,True)
        with self.db() as c:
            if not c.execute('SELECT 1 FROM series WHERE game=? AND league=? AND id=?',(game,league,sid)).fetchone():raise ValueError('Série fora do perfil')
            if not c.execute('SELECT 1 FROM watch WHERE series=?',(sid,)).fetchone() and c.execute('SELECT COUNT(*) FROM watch').fetchone()[0]>=MAX_WATCH:raise ValueError('Limite de favoritos atingido')
            c.execute('INSERT OR REPLACE INTO watch VALUES(?,?,?)',(sid,direction,threshold))
    def unwatch(self,game,league,sid):
        game,league=scope(game,league)
        with self.db() as c:c.execute('DELETE FROM watch WHERE series IN (SELECT id FROM series WHERE game=? AND league=? AND id=?)',(game,league,sid))

def alert(row,now=None):
    if not row.get('direction'):return ''
    if row['direction']=='favorite':return 'Favorito'
    if row.get('stamp') is None or not freshness(row['game'],row['stamp'],now):return 'Sem cotação recente'
    if row['direction']=='below':hit=row['price']<=row['threshold']
    else:hit=row['price']>=row['threshold']
    return 'Limite atingido' if hit else 'Monitorado'

def convert_snapshot(a,b,amount,now=None):
    amount=numeric(amount);p=numeric(a['price'],True);q=numeric(b['price'],True)
    if any(a[k]!=b[k] for k in ('game','league','ident','source','unit','stamp')) or a['category']!='Currency' or b['category']!='Currency':raise ValueError('Cotações de snapshots diferentes')
    if not freshness(a['game'],a['stamp'],now):raise ValueError('Cotações antigas; sincronize antes de converter')
    result=amount*p/q
    if not math.isfinite(result):raise ValueError('Resultado fora do intervalo')
    return result
