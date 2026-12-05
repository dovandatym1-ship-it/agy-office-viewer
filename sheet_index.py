"""Bounded, disposable SQLite index for sparse worksheet cells."""
import sqlite3, json
from contextlib import closing
MAX_CELLS=250000
MAX_BYTES=24*1024*1024
MAX_ROWS=1048576
MAX_COLS=16384

def create(path, cells, merges, require):
    """Publish only a complete index. The caller owns a private temp path."""
    path.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('PRAGMA journal_mode=OFF')
            db.execute('CREATE TABLE cells(r INTEGER,c INTEGER,v TEXT,f TEXT,s INTEGER,PRIMARY KEY(r,c)) WITHOUT ROWID')
            db.execute('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT)')
            n=size=lastrow=lastcol=0
            batch=[]
            for cell in cells:
                r,c,v,formula=cell[:4]; style=cell[4] if len(cell)==5 else None
                require(1<=r<=MAX_ROWS and 1<=c<=MAX_COLS,'Cell outside Excel limits')
                n+=1; size+=len(v.encode('utf-8'))+len((formula or '').encode('utf-8'))
                if n>MAX_CELLS or size>MAX_BYTES:
                    raise IndexTooLarge()
                lastrow=max(lastrow,r); lastcol=max(lastcol,c)
                batch.append((r,c,v,formula,style))
                if len(batch)>=1000:
                    db.executemany('INSERT OR REPLACE INTO cells VALUES(?,?,?,?,?)',batch);batch.clear()
            db.executemany('INSERT OR REPLACE INTO cells VALUES(?,?,?,?,?)',batch)
            db.execute('INSERT INTO meta VALUES(?,?)',('dimensions',json.dumps([lastrow,lastcol,merges])))
        return path
    except Exception:
        path.unlink(missing_ok=True)
        raise

class IndexTooLarge(Exception): pass

def read(path,start,count,first,width):
    with closing(sqlite3.connect(path)) as db, db:
        lastrow,lastcol,merges=json.loads(db.execute("SELECT v FROM meta WHERE k='dimensions'").fetchone()[0])
        rows={}
        for r,c,v,formula,style in db.execute('SELECT r,c,v,f,s FROM cells WHERE r>=? AND r<? AND c>=? AND c<? ORDER BY r,c',(start,start+count,first,first+width)):
            cell={'value':v,'formula':formula}
            if style is not None:cell['style']=style
            rows.setdefault(str(r),{})[str(c)]=cell
        return {'rows':rows,'maxRow':lastrow,'maxCol':lastcol,'merges':merges}
