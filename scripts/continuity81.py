"""Local series memory: terminology, finished lines and house style. No media, user messages or network."""
import re,os,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from bridge81 import term_pattern
EP=re.compile(r'(?i)(?:^|[\s._-])(?:s\d{1,3}[ ._-]*e\d{1,4}|\d{1,3}x\d{2,4})(?=$|[\s._-])')
def series_key(src,choice,lang):
    if choice and choice.lower()=='off':return ''
    if choice:identity='explicit '+choice
    else:
        m=EP.search(src.stem)
        if not m:return ''
        title=src.stem[:m.start()].strip(' .-_')
        folder=src.parent
        if re.fullmatch(r'(?:season|s)[ ._-]*\d+',folder.name,re.I):folder=folder.parent
        if not title and folder.name.lower() in ('downloads','movies','series','videos','subs','subtitles','temp'):return ''
        identity='auto '+str(folder)+' '+title
    return hashlib.sha256((lang+' '+identity.casefold()).encode()).hexdigest()[:32]
def db(key):
    if not re.fullmatch('[0-9a-f]{32}',key):raise ValueError('Invalid series key')
    return Path(os.getenv('AMS_SERIES_HOME') or Path.home()/'.gemini/ams-series')/(key+'.sqlite')
def connect(key):
    import sqlite3
    p=db(key);p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p,timeout=.25)
    c.execute('CREATE TABLE IF NOT EXISTS lines (ep TEXT, pos INTEGER, src TEXT, ar TEXT, ok INTEGER, PRIMARY KEY(ep,pos))')
    c.execute('CREATE TABLE IF NOT EXISTS terms (name TEXT PRIMARY KEY, src TEXT, ar TEXT, sex TEXT, manual INTEGER)')
    return c
def fold(s):return ' '.join(s.casefold().replace('i\u0307','i').split())
def recall(key,rows,manual):
    if not key or len(manual)>=24 or not db(key).is_file():return []
    from contextlib import closing
    with closing(connect(key)) as c: pairs=c.execute('SELECT src,ar,sex FROM terms ORDER BY manual DESC, length(name) DESC,name LIMIT 2000').fetchall()
    skip={fold(x[0]) for x in manual};extra=[]
    if not pairs:return []
    text='\n'.join(fold(r[2]) for r in rows)
    for src,ar,sex in pairs:
        k=fold(src)
        if k in skip or k not in text or not re.search(term_pattern(k),text):continue
        extra.append([src,ar,sex])
        if len(extra)>=max(0,24-len(manual)):break
    return extra[:max(0,24-len(manual))]
# Isolated forms or aligned vocatives, never free sentence fragments.
CALL=re.compile(r'^(?:Hey, |Dear )?([A-ZÇĞİÖŞÜ][^\W\d_]{2,22})[,!]\s+.+')
AR_CALL=re.compile(r'^(?:يا )?([ء-ي]{2,23})[،!]\s+.+')
END_NAME=re.compile(r",\s*([A-ZÇĞİÖŞÜ][^\W\d_]{2,22})[!.?…]*$")
END_AR=re.compile(r"(?:،\s*يا | يا )([ء-ي]{2,23})[!.؟…]*$")
TITLE=re.compile(r"^[A-ZÇĞİÖŞÜ][^\W\d_'-]{1,24}(?:[ -][A-ZÇĞİÖŞÜ][^\W\d_'-]{1,24}){0,2}$")
IS_AR=re.compile(r'[ء-ي]{2,24}(?: [ء-ي]{2,24}){0,3}')
SKIP=set('yes no hello hey thank thanks thankyou okay now come wait go stop please good right look well listen really sure sorry goodbye dad mom sir captain general doctor attention warning fire help evet hayır tamam hayir peki hadi merhaba'.split())
def discover(targets,names):
    votes=defaultdict(Counter);calls=set();names=set(names)
    for src,ar in targets:
        if not ar or not src:continue
        m=CALL.match(src);n=AR_CALL.match(ar)
        if not m and not n:m=END_NAME.search(src);n=END_AR.search(ar)
        if m and n:
            k,t=m[1],n[1];calls.add(k)
        else:
            k=src.strip(' !?.…«»"');t=ar.strip(' !؟.،…«»"').removeprefix('يا ')
            if not TITLE.fullmatch(k) or not IS_AR.fullmatch(t):continue
        if fold(k.split()[0]) in SKIP or len(k)>52 or len(t)>60:continue
        votes[k][t]+=1
    for k,v in votes.items():
        if len(v)==1 and sum(v.values())>=2 and (k in names or k in calls or ' ' in k):
            yield [k,next(iter(v)),'']
def store(key,targets,names,manual):
    from contextlib import closing
    with closing(connect(key)) as c,c:
        for k,v,h in discover(targets,names):
            c.execute('INSERT OR IGNORE INTO terms VALUES(?,?,?,?,0)',(fold(k),k,v,h))
        for k,v,h in manual:
            c.execute('INSERT OR REPLACE INTO terms VALUES(?,?,?,?,1)',(fold(k),k,v,h))
        return c.execute('SELECT count(*) FROM terms').fetchone()[0]


# --- finished lines. A replayed scene keeps its approved wording and is not translated again.
BIDI=re.compile(r'[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
def episode(stem):
    m=EP.search(stem)
    return re.sub(r'\D+','x',m[0]).strip('x') if m else stem.casefold()
def norm(s):return ' '.join(re.findall(r'[^\W_]+',re.sub(r'<[^>]*>|\{[^}]*\}','',s).casefold()))
def store_lines(key,ep,pairs,ok):
    from contextlib import closing
    pairs=[(ep,n,norm(s),BIDI.sub('',ar),ok) for n,(s,ar) in enumerate(pairs)]
    with closing(connect(key)) as c,c:
        if not ok and c.execute('SELECT 1 FROM lines WHERE ep=? AND ok=1 LIMIT 1',(ep,)).fetchone():return 0
        c.execute('DELETE FROM lines WHERE ep=?',(ep,))
        c.executemany('INSERT INTO lines VALUES(?,?,?,?,?)',pairs)
    return len(pairs)
def history(key,ep):
    if not key or not db(key).is_file():return []
    from contextlib import closing
    with closing(connect(key)) as c:return c.execute('SELECT ep,src,ar,ok FROM lines WHERE ep<>? ORDER BY ep,pos',(ep,)).fetchall()
def reuse(old,rows):
    # Safe cases only, measured on 43,575 proofread lines: three or more consecutive cues, two with
    # enough text, or one long sentence. A short line alone may change gender with its speaker.
    where=defaultdict(list)
    for j,r in enumerate(old):
        if r[1] and r[2]:where[r[1]].append(j)
    src=[norm(r[2]) for r in rows];best={}
    def same(i,j,step):
        n=size=0
        while True:
            i+=step;k=j+step
            if not(0<=i<len(src) and 0<=k<len(old)) or old[k][0]!=old[j][0] or not src[i] or old[k][1]!=src[i]:return n,size
            n+=1;size+=len(src[i]);j=k
    for i,s in enumerate(src):
        for j in where.get(s,())[-40:]:
            (a,x),(b,y)=same(i,j,-1),same(i,j,1)
            run=a+b+1;size=x+y+len(s)
            if run>=3 and size>=30 or run==2 and size>=50 or len(s)>=45:
                rank=(old[j][3],run,j)
                if i not in best or rank>best[i][0]:best[i]=(rank,old[j][2])
    out={}
    for i,(_,ar) in best.items():
        parts=ar.split('\n')
        if len(parts)<=2 and len(ar)<=80 and all(parts) and '<' not in rows[i][2] and '<' not in ar and '{' not in ar:out[str(rows[i][0])]=ar
    return out
STOP=re.compile(r'(?<!\.)\.(?=(?:</i>|[»"”])*(?:$|\n))')
PLAIN=re.compile(r'[ء-ي\u064b-\u0652](?:</i>|[»"”])*$')
def habits(lines):
    """Share of statements that end in a full stop, and use of the dammatan mark."""
    stops=sum(bool(STOP.search(t)) for t in lines);bare=sum(bool(PLAIN.search(t)) for t in lines)
    return stops,bare,sum('\u064c' in t for t in lines)
def style(old,new):
    # Follow the series. For a new series follow the majority of this file, so one job is never mixed.
    stops,bare,tan=habits([r[2] for r in old])
    known=stops+bare>=100
    a,b,_=habits(new)
    return dict(stop=stops<.1*(stops+bare) if known else a<=b,tanwin=known and tan<.02*len(old))
def polish(t,rule):
    if rule.get('stop'):t=STOP.sub('',t)
    if rule.get('tanwin'):t=t.replace('\u064c','')
    return t
