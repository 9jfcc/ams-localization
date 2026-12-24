"""Text-only SRT workflow. Python 3.9+, stdlib."""
import time
START = time.perf_counter_ns()
WALL = time.time_ns()
import argparse, hashlib, json, re, sys, os, tempfile
from pathlib import Path

import guard81 as guard
import bridge81 as ext
import clean81 as cleaner
BIDI=re.compile(r'[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
SIZE = 160
ENC=json.JSONEncoder(ensure_ascii=False,separators=(",",":")).encode
TS = r'\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3}'
HEADER = re.compile(r'(\d+)\n('+TS+r'\s*-->\s*'+TS+r'[^\n]*)\n(.+)',re.S)
TAG = re.compile(r'</?(?:i|b|u|font)(?:\s+[^>]*)?>|\{\\[^}]+\}|[\u200e\u200f\u202a-\u202e\u2066-\u2069]',re.I)
MARK = re.compile('[\u064b-\u065f\u0670ـ]')
NOISE = re.compile(r'(?s)^\s*(?:(?:\[[^\]]+\]|\([^()]*\)|[♪♫♬♩\s–—-])+)\s*$')
MUSIC=re.compile(r'[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞\s–—.\-…\ufe0f]+')
NOTE=re.compile('[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞]')
AR = re.compile('[ء-ي]')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def compact(x):
    return ENC(x)
def save(p,x):
    p.write_text(compact(x),'utf8')
def load(p):
    return json.loads(p.read_text('utf-8-sig'))
def sha(b):
    return hashlib.sha256(b).hexdigest()
def ms(s):
    h,m,t,n=int(s[:-10]),int(s[-9:-7]),int(s[-6:-4]),int(s[-3:])
    return ((h*60+m)*60+t)*1000+n
def ids(values):
    if not values:return set()
    text=' '.join(map(str,values))
    require(re.fullmatch(r'\s*\d+(?:(?:\s*[,،]\s*|\s+)\d+)*\s*',text),'invalid non-dialogue IDs')
    return set(map(int,re.findall(r'\d+',text)))

BREAK=re.compile(r'\n[ \t]*\n+')
TIMING=re.compile(TS)
NEXT=re.compile(r'\n\d+\n'+TS+r'\s*-->')
def parse(raw,starts=None):
    text=raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n').strip()
    seen=set();rows=[]
    blocks=BREAK.split(text)
    for k,block in enumerate(blocks,1):
        m=HEADER.fullmatch(block)
        if not m or NEXT.search(block):raise ValueError(f'invalid SRT block {k}')
        num,t,body=m.groups();i=int(num)
        if i in seen:raise ValueError(f'duplicate source ID {i}')
        seen.add(i)
        if len(t)==29 and t[12:17]==' --> ':a,b=t[:12],t[17:]
        else:a,b=TIMING.findall(t)[:2]
        begin=ms(a);duration=ms(b)-begin
        if starts is not None:starts[i]=begin
        if duration<=0 or not body.strip():raise ValueError(f'invalid duration or text {i}')
        rows.append((i,t,body,duration))
    return rows
def batch(k):
    return f'batch_{k:03d}.ndjson'
def vacant(w):
    if w.is_dir() and any(w.iterdir()):return Path(tempfile.mkdtemp(prefix='ams81-',dir=w))
    return w
def ready(w,timeout=95):
    # A single local waiter, independent of the lifetime of the quota monitor.
    deadline=time.monotonic()+timeout
    p=w/'prepared.json'
    while True:
        if p.exists():
            result=load(p)
            if result.get('failed'):raise ValueError(result['failed'])
            if not (w/'input.txt').is_file() or not (w/'run.json').is_file():raise ValueError('Incomplete workspace')
            return result
        if time.monotonic()>=deadline:raise ValueError('Not ready. Check prepare output.')
        time.sleep(.15)
def announce(w,result):
    from meter81 import save as atomic
    atomic(w/'prepared.json',result)
def display(r):
    # Keep the full records on disk. Preserve all translation and QA signals.
    if 'lines' in r or 'dialogue' in r:
        skip={'work','last','input_bytes','input','audio_report','series'}
        r={k:v for k,v in r.items() if k not in skip and v not in (None,[],{})}
    return compact(r)
def meter(w,phase,result,watch=False):
    if phase=='before':
        result['work']=str(w.resolve())
        if watch:announce(w,result)
    if os.getenv('AMS_NO_QUOTA')=='1':return
    import meter81
    try:
        if phase=='before':
            if watch:print(display(result),flush=True)
            meter81.monitor(w,watch)
        else:result['quota']=meter81.signal(w)
    except (OSError,ValueError) as e:result['meter_error']=type(e).__name__

def patches(p):
    if p is None:return {}
    fixes={}
    for line in p.read_text('utf-8-sig').splitlines():
        obj=ARRAY(line)
        require(type(obj)==list and len(obj)==2 and type(obj[0])==int and type(obj[1])==str,'expected [ID,text]')
        i,t=obj
        require(i not in fixes and not CONTROL.search(t) and '\\n' not in t,'duplicate or invalid patch')
        fixes[i]=t.strip()
    return fixes

def flat(s):
    return ' '.join(s.split())

SINGLE=re.compile(r'^((?:<i>)?)[-–—][ \t]+(?=(?:<i>)?[ء-ي])',re.I)
def undash(src,tr):
    if not tr.startswith(('-', '–','—','<i>','<I>')) or not any(c in tr for c in '-–—'):return tr
    if guard.TWO.search(src) or guard.TWO.search(TAG.sub('',tr)) or '\n-' in tr or '\n–' in tr or '\n—' in tr:return tr
    return SINGLE.sub(r'\1',tr,count=1)

DASHES='-–—'
SPACES=re.compile(r'[^\S\n]+')
BEFORE_PUNCT=re.compile(r' +(?=[،؛؟!,.…:])')
TAG_PART=re.compile(r'(<[^>]*>|\{\\[^}]*\})')
LEAD=re.compile(r'^((?:<i>)?)[-–—][ ]*(?=(?:<i>)?[ء-ي])',re.I)
TRAIL=re.compile(r' +[-–—](?=(?:</i>)?$)',re.I)
INLINE=re.compile(r' +[-–—] +(?=(?:<i>)?[ء-ي])',re.I)
VISIBLE=re.compile(r'^(?:<i>)?[ء-ي]',re.I)
NEEDS_CLEAN=re.compile(r'[ \n](?=[ ،؛؟!,.…:\n])|[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]')
def spaces(text):
    def clean(s):
        return BEFORE_PUNCT.sub('',SPACES.sub(' ',s)).replace(' \n','\n').replace('\n ','\n')
    if '<' not in text and '{' not in text:return clean(text)
    return ''.join(s if k%2 else clean(s) for k,s in enumerate(TAG_PART.split(text)))
def dashline(s,dual):
    if not s:return s
    suffix=TRAIL.search(s)
    if suffix and not s[suffix.start()-1:suffix.start()].isdigit():s=TRAIL.sub('',s)
    if dual:
        if LEAD.match(s):return LEAD.sub(r'\1- ',s,1)
        if VISIBLE.match(s):
            return s[:3]+'- '+s[3:] if s[:3].lower()=='<i>' else '- '+s
    return s
def normalize(src,tr):
    if NEEDS_CLEAN.search(tr):tr=spaces(tr).strip()
    if not ('-' in tr or '–' in tr or '—' in tr or src.startswith(('-', '–','—'))):return tr
    if guard.TWO.search(src):
        parts=tr.split('\n')
        if len(parts)==1 and not LEAD.match(tr) and tr.count('؟')==1 and src.count('?')==1 and re.search(r'\?\s+- ',src):
            left,right=tr.split('؟')
            if left.strip() and right.strip():parts=[left.strip()+'؟',right.strip()]
        if len(parts)==1 and LEAD.match(tr):
            parts=INLINE.split(tr)
        if len(parts)==2 and all(AR.search(x) for x in parts):
            # Infer missing leading marks only from a source turn boundary and
            # matching layout or explicit marks; never split ordinary prose.
            return '\n'.join(dashline(x,True) for x in parts)
        return tr
    if guard.TWO.search(TAG.sub('',tr)):return tr
    tr=undash(src,tr)
    if TRAIL.search(tr) and not re.search(r'\d +[-–—](?:</i>)?$',tr) and not src.rstrip().endswith(tuple(DASHES)) and (src.startswith(tuple(DASHES)) or re.search(r'[!.؟،…] +[-–—](?:</i>)?$',tr)):
        tr=TRAIL.sub('',tr)
    return tr

def wrap(s):
    # Preserve emphasis around a whole cue when balancing long single lines.
    if len(s)<=40 or '\n' in s:return s
    if s[:3].lower()=='<i>' and s[-4:].lower()=='</i>' and '<' not in s[3:-4]:
        return s[:3]+fold(s[3:-4])+s[-4:]
    return fold(s)


def prepare(src,w,hints=None,*,clean=False,lang='auto',es=None,glossary=None,rtl=False,short=False,series=None,layout_file=None,media=None,who=None):
    src=src.resolve()
    require(src.suffix.lower()=='.srt','expected SRT')
    starts={};raw=src.read_bytes();rows=parse(raw,starts)
    w.mkdir(parents=True,exist_ok=True)
    require(not any(x for x in w.iterdir() if not (media and x.name=='media')),'work directory must be empty')
    hints=hints or {}
    if hints:require(hints.keys()<={str(x[0]) for x in rows} and all(x in ('M','F','M?','?M','?F','F?','MF','FM','MM','FF') for x in hints.values()),'invalid speaker hints')
    total=len(rows)
    removed=[];labels={};names=[];votes={};size=320 if clean else SIZE
    origin=Path(media['origin']) if media else src
    lang=ext.lang(origin,rows,lang)
    roles=media.get('roles',{}) if media else {}
    # Screen position travels in the job, never through the translator.
    tops=set(media.get('tops',[])) if media else set()
    if not (media and 'ass' in media):
        tops={i for i,_,s,_ in rows if (m:=TOP.match(s)) and m[1] in '789'}
        rows=[(i,t,TOP.sub('',s,1),d) for i,t,s,d in rows]
        require(all(r[2].strip() for r in rows),'empty cue after position tag')
    if clean and (lang not in ('en','tr') or media and 'ass' in media):
        if not (media and 'ass' in media):
            removed=[i for i,_,s,_ in rows if MUSIC.fullmatch(TAG.sub('',s).strip()) and NOTE.search(s)]
            drop=set(removed)
            rows=[r for r in rows if r[0] not in drop]
            require(rows,'no dialogue or lyrics after cleanup')
            hints={k:v for k,v in hints.items() if int(k) not in drop}
        hints={k:v for k,v in hints.items() if roles.get(k)!='sign'}
        labels={}
    elif clean:
        rows,removed,labels,names,votes,hints=cleaner.cleanup(rows,hints,lang=='tr')
        require(rows,'no dialogue or lyrics after cleanup')
        size=320
    audit=ext.audit(rows,ms,starts)
    speakers={int(k):v for k,v in media.get('who',{}).items()} if media else {}
    if clean and lang in ('ja','zh'):
        called=ext.spoken_names([r for r in rows if str(r[0]) not in roles])
        rows=ext.strip_names(rows,called);speakers={**called,**speakers}
    if who:speakers={**named(who,rows),**speakers}
    kept={r[0] for r in rows}
    for i,name in speakers.items():
        if i in kept:labels.setdefault(str(i),name)
    terms=ext.select_terms(glossary,rows,'\n'.join(set(labels.values()))) if glossary else []
    series_id='';seed=len(terms);memory_error=None;auto={}
    if clean and (series or re.search(r'(?i)(?:s\d{1,3}[ ._-]*e\d+|\d{1,3}x\d\d)',origin.stem)):
        import continuity81 as seriesdb
        series_id=seriesdb.series_key(origin,series,lang)
        if series_id:
            try:
                terms+=seriesdb.recall(series_id,rows,terms)
                if short:auto=seriesdb.reuse(seriesdb.history(series_id,seriesdb.episode(origin.stem)),rows)
            except Exception as exc:memory_error=type(exc).__name__
    signals,oracle,ref=ext.spanish(rows,parse(es.read_bytes()),ms) if es else ({},{},{'status':'off'})
    if len(auto)==len(rows):auto={}
    todo=[r for r in rows if str(r[0]) not in auto]
    def packet_row(i,s,d):
        budget=min(80,d*18//1000) or 1
        if clean:
            reserve=4 if s.startswith(('-', '–','—')) and guard.TWO.search(s) else 0
            if '♪' in s:reserve+=2*s.count('♪')
            budget=max(1,budget-reserve)
        if short:
            key=str(i)
            meta=' '.join(filter(None,(roles.get(key),hints.get(key),labels.get(key,'').replace('|','/'),signals.get(key))))
            return str(i)+'/'+str(budget)+(' '+meta if meta else '')+'|'+s.replace('\n',r'\n')
        head=f'[{i},{budget},'+json.encoder.encode_basestring(s)
        if str(i) in signals:return head+','+compact(hints.get(str(i)))+','+compact(labels.get(str(i)))+','+compact(signals[str(i)])+']'
        if labels and str(i) in labels:
            return head+','+compact(hints.get(str(i)))+','+compact(labels[str(i)])+']'
        if hints and str(i) in hints:return head+',"'+hints[str(i)]+'"]' 
        return head+']'
    packet=('\n'.join(packet_row(i,s,d) for i,_,s,d in todo)+'\n').encode()
    input_name='input.txt' if short else 'input.ndjson'
    with (w/input_name).open('xb') as f:f.write(packet)
    save(w/'source-audit.json',dict(audit,reference=ref,lang=lang,terms=terms,signals=signals))
    n=(len(todo)+size-1)//size
    state=dict(version=81,auto=auto,tops=sorted(tops),episode=origin.stem,series=series_id,seed=seed,lang=lang,input_name=input_name,short=short,rtl=rtl,terms=terms,oracle=oracle,signals=signals,reference=ref,cuts=audit['cuts'],clean=clean,size=size,removed=removed,labels=labels,votes=votes,names=names,source=str(src),sha=sha(raw),input_sha=sha(packet),count=len(rows),batches=n,hints=hints,start=START,wall=WALL)
    # Reuse validated rows on retries only after verifying both source and row data.
    encoded=compact(rows).encode()
    if media:state['media']=media
    if layout_file:state['ass_layout']=str(layout_file)
    state['rows_sha']=sha(encoded)
    with (w/'rows.json').open('xb') as f:f.write(encoded)
    state['ready']=time.perf_counter_ns()
    with (w/'run.json').open('x',encoding='utf8') as f:f.write(compact(state))
    result=dict(cues=total,batches=n,last=(f"batch_{n:03d}.txt" if short else batch(n)),input_bytes=len(packet))
    if clean:result.update(lang=lang,scenes=audit['scenes'],input=input_name,lines=len(todo),batch_size=size,auto_omitted=len(removed),names=names,labels=len(labels),active_hints=len(hints))
    if layout_file:result['ass']=True
    if media:
        if 'track' in media:result['subtitle']=media['track']
        if 'ass' in media:result.update(ass_events=media['events'],karaoke=media['karaoke'],signs=sum(x=='sign' for x in roles.values()),songs=sum(x=='song' for x in roles.values()))
    if series_id:result.update(series=series_id[:10],recalled=len(terms)-seed,reused=len(auto))
    if speakers:result['speakers']=len(speakers)
    if memory_error:result['memory_error']=memory_error
    if terms:result['terms']=terms
    if es:result['es']=ref
    if audit['out_of_order'] or audit['multi']:result.update(multi=audit['multi'],out_of_order=audit['out_of_order'])
    return result
TOP=re.compile(r'^\s*\{\\an(\d)\}\s*')
def named(path,rows):
    if path.suffix.lower()=='.ass':
        import media81
        srt,_,_,_,extra=media81.read_ass(path.read_bytes())
        return ext.borrow_names(rows,parse(srt),extra['who'],ms)
    other=parse(path.read_bytes())
    return ext.borrow_names(rows,other,ext.spoken_names(other),ms)
def approve(src,ar,lang,series):
    # Learn from the proofread file: repeated scenes in later episodes keep the approved wording.
    import continuity81 as seriesdb,media81
    def read(p):
        raw=p.read_bytes()
        if p.suffix.lower()=='.ass':
            srt,roles,entries,lines,_=media81.read_ass(raw)
            text={}
            for j,i,size,_,_ in entries:text.setdefault(i,re.sub(r'\{[^{}]*\}','',lines[j][-size:]).replace(r'\N','\n').replace(r'\n','\n').replace(r'\h',' '))
            return [(i,t,text[i],d) for i,t,_,d in parse(srt)]
        return [(i,t,TAG.sub('',s),d) for i,t,s,d in parse(raw)]
    rows=read(src);done=read(ar)
    key=seriesdb.series_key(src.resolve(),series,ext.lang(src,rows,lang))
    require(key,'Series not recognised. Use an SxxEyy file name or --series NAME')
    where={}
    for r in done:where.setdefault(r[1].split('-->')[0].strip(),[]).append(r)
    pairs=[]
    for i,t,s,d in rows:
        # Cues sharing a timestamp are taken in file order.
        near=where.get(t.split('-->')[0].strip(),[])
        hit=next((x for x in near if abs(x[3]-d)<=20),None)
        if hit:near.remove(hit)
        pairs.append((s,hit[2].strip() if hit else ''))
    hits=sum(bool(a) for _,a in pairs)
    require(hits>=.6*len(rows),f'Only {hits} of {len(rows)} cues match. Check that both files are the same episode')
    seriesdb.store_lines(key,seriesdb.episode(src.stem),pairs,1)
    return dict(series=key[:10],approved=hits,cues=len(rows))
def unique(pairs):
    d=dict(pairs)
    require(len(d)==len(pairs),'duplicate JSON key')
    return d
PAIR=re.compile(r'\[\d+,\s*"[^"\\\x00-\x1f]*"\]')
ARRAY=json.JSONDecoder().decode
DEC=json.JSONDecoder(object_pairs_hook=unique).decode
CONTROL=re.compile(r'[\x00-\x09\x0b-\x1f\u0085\u2028\u2029]')
def compact_rows(path):
    for k,line in enumerate(path.read_text('utf-8-sig').splitlines(),1):
        if not line.strip():continue
        num,sep,t=line.partition('|')
        if not (sep and num.strip().isascii() and num.strip().isdigit()):raise ValueError(f'{path.name}:{k} expected ID|Arabic')
        if CONTROL.search(t):raise ValueError(f'{path.name}:{k} invalid character')
        yield int(num),t.strip().replace(r'\n','\n')
def verify(w):
    state=load(w/'run.json')
    require(state.get('version')==81,'not a V81 workspace')
    require(sha(Path(state['source']).read_bytes())==state['sha'] and sha((w/state['input_name']).read_bytes())==state['input_sha'] and sha((w/'rows.json').read_bytes())==state['rows_sha'],'source or input changed')
    return state
def status(w):
    state=verify(w);rows=[r for r in load(w/'rows.json') if str(r[0]) not in state.get('auto',{})];size=state['size']
    todo=[];done=[];bad=[]
    for k in range(state['batches']):
        target=rows[k*size:(k+1)*size];p=w/(f'batch_{k+1:03d}.txt' if state['short'] else batch(k+1))
        if not p.exists():todo.append(p.name);continue
        try:
            if state['short']:
                pairs=list(compact_rows(p))
                require([i for i,t in pairs]==[r[0] for r in target] and all(t for i,t in pairs),'IDs or text incomplete')
            else:require(all(t for r,t in read_batch(p,target)),'empty')
            done.append(p.name)
        except ValueError:bad.append(p.name)
    if state['short'] and (bad or todo):
        actual=sorted(w.glob('batch_*.txt'))
        if actual and all(p.name==f'batch_{k:03d}.txt' and p.stat().st_size for k,p in enumerate(actual,1)):
            try:
                if [i for p in actual for i,t in compact_rows(p) if t]==[r[0] for r in rows] and sum(1 for p in actual for pair in compact_rows(p))==len(rows):
                    done=[p.name for p in actual];bad=[];todo=[]
            except ValueError:pass
    return dict(work=str(w),input=state['input_name'],done=done,missing=todo,check=bad,next=(bad+todo+[None])[0],published=(w/'report.json').exists())
def read_batch(p,expected):
    data=p.read_text('utf-8-sig').split('\n')
    if data and not data[-1]:data.pop()
    if len(data)!=len(expected):
        at=min(len(data),len(expected))+1
        for j,(row,raw) in enumerate(zip(expected,data),1):
            try:
                obj=DEC(raw)
                if (obj[0] if isinstance(obj,list) else obj['i'])==row[0]:continue
            except (IndexError,KeyError,ValueError,TypeError):pass
            at=j;break
        raise ValueError(f'{p.name}:{at} expected {len(expected)} lines, got {len(data)}. Restore IDs/order here only.')
    # Bulk decode compact rows only when each physical line is one complete pair.
    values=None
    if all(PAIR.fullmatch(line) for line in data):
        try:values=ARRAY('['+','.join(data)+']')
        except ValueError:pass
    for k,(row,line) in enumerate(zip(expected,data),1):
        i=row[0]
        def fail(reason):raise ValueError(f'{p.name}:{k} expected ID {i} '+reason)
        try:obj=values[k-1] if values is not None else ARRAY(line) if line.startswith('[') else DEC(line)
        except ValueError:fail('invalid JSON')
        if isinstance(obj,dict) and set(obj)=={'i','t'}:obj=[obj['i'],obj['t']]
        if not (type(obj)==list and len(obj)==2 and type(obj[0])==int and obj[0]==i and type(obj[1])==str):fail('restore [integer ID,string translation] in order')
        tr=obj[1]
        if not tr.isprintable() and CONTROL.search(tr):fail('control character')
        if '\\n' in tr:fail('replace literal backslash-n with JSON newline escape')
        yield row,tr.strip()
def italics(s):
    return [x.lower() for x in re.findall(r'</?i>',s,re.I)]
def italic_content(s):
    return italics(re.sub(r'<i>[\s\-–—♪♫♬♩]*</i>', '',s,flags=re.I))
def fold(s):
    if '\n' in s or len(s)<=40:return s
    # Only reflow a single untagged line when both halves fit.
    if '<' in s or '{' in s:return s
    if len(s)>81:return s
    choices=[i for i,c in enumerate(s) if c==' ' and max(i,len(s)-i-1)<=40]
    if choices:
        k=min(choices,key=lambda i:abs(i*2-len(s))+ (0 if s[i-1] in '،؟!؛.' else 6))
        return s[:k].rstrip()+'\n'+s[k+1:].lstrip()
    return s

WORDS=re.compile(r'[^\W\d_]')
SPELL=re.compile(r'(?<![ء-ي])(?:هاذا|هاذه|لاكن|ذالك|اللذي|اللتي|أنتي|إمرأة|إسم|إبن|هاؤلاء|أولائك|إثنين|إنتظر|إذهب|إجلس|إستمع|أرجوكي|إليكي|عليكي|لماذاا|شيئاً|شيئاا|يبدوا)(?![ء-ي])')
GRAM=re.compile(r'\b(?:لم (?:يذهبون|تذهبين|يأتي|يرى|ينسى|يبقى|تنسى|يريدون)|لن (?:يذهبون|تذهبين|يستطيعون)|(?:هذا|ذلك) (?:المرأة|الفتاة|السيدة)|(?:هذه|تلك) (?:الرجل|الولد|الطفل)|(?:هذان|هاتان) (?:الرجال|النساء|الأطفال))\b')
# Cheap candidate filter. Full boundary checks still run on every match.
SUSPECT=re.compile('(?:'+SPELL.pattern+'|'+GRAM.pattern+')')
LITERAL=[(re.compile(x,re.I),re.compile(y)) for x,y in [
 (r'\bkeep (?:an |your )?eye on\b',r'عين\w* على'),(r'\bdaydream\w*',r'حلم النهار'),
 (r'\b(?:change|changed) (?:my|your|his|her) mind\b',r'(?:عقل|دماغ)'),
 (r'\b(?:take|took|taking) (?:your|his|her|my) time\b',r'(?:خذ|أخذ)\w* وقت'),
 (r'\b(?:face|facing) the music\b',r'موسيقى'),(r'\bpiece of cake\b',r'كعك'),
 (r'\bunder the weather\b',r'الطقس'),(r'\b(?:neck|ass|butt|skin)\b',r'مؤخر|رقب|جلد'),
 (r'\b(?:ring|rings) a bell\b',r'جرس'),(r'\bspill\w* the beans\b',r'فاصول|حبوب')]]
LITERAL.extend((re.compile(x),re.compile(y)) for x,y in [
 (r"\b(?:bend|bent) over backwards\b",r'انحن|للخلف'),
 (r"\b(?:bit|bite|biting) (?:the )?bullet\b",r'رصاص'),
 (r"\b(?:pull|pulling|pulled) (?:my|his|your|her|their) leg\b",r'ساق|رجل'),
 (r"\b(?:get|got|have) cold feet\b",r'قدم|بارد'),
 (r"\b(?:cut|cutting) (?:me|him|her|us) (?:some )?slack\b",r'ارتخاء|رخاوة'),
 (r"\b(?:rain|raining|rained) cats and dogs\b",r'قطط|كلاب'),
 (r"\b(?:a|the) ballpark (?:figure|estimate)\b",r'ملعب'),
 (r"\b(?:come|comes|came) in handy\b",r'اليد|يدي')])
LIT_AR=re.compile('|'.join('(?:'+x.pattern+')' for _,x in LITERAL))
def flags(src,text):
    return scan(TAG.sub('',src),MARK.sub('',TAG.sub('',text)))
def scan(src,text,normalized=False,lang="en",extra=False):
    if not normalized:src=flat(src);text=flat(text)
    en=src.replace('’',"'").lower()
    ar=text
    found=[]
    if lang=='en':guard.phrasing(en,ar,found)
    if SUSPECT.search(ar):
        if SPELL.search(ar):found.append('spelling')
        if GRAM.search(ar):found.append('grammar')
    if lang not in ('en','tr'):return found
    if lang=='tr':
        if extra:ext.checks(src,ar,lang,found,en)
        if guard.HUMAN.search(ar):found.append('case')
        return found
    if ('two' in en or 'both' in en) and re.search(r'\b(?:you two|both of you|the two of you)\b',en) and re.search(r'\b(?:أنتم|أنتن|انتبهوا|توقفوا|تعالوا|اذهبوا|اسمعوا|خذوا)\b',ar):found.append('dual')
    if ('all' in en or 'three' in en or 'yourselves' in en) and re.search(r'\b(?:you all|all of you|the three of you|yourselves)\b',en) and re.search(r'\b(?:أنتما|كلاكما|كليكما|توقفا|تعالا|اذهبا)\b',ar):found.append('plural')
    guard.local(en,ar,found)
    guard.intent(en,ar,found)
    if extra:ext.checks(src,ar,lang,found,en)
    if 'كما تعلم' in ar and guard.FILLER.search(en) and not guard.ACTUAL.search(en):found.append('filler?')
    if LIT_AR.search(ar) and any(ay.search(ar) and rx.search(en) for rx,ay in LITERAL):
        if guard.FIGURATIVE.search(en) and guard.BODY_LITERAL.search(ar):
            found.append('literal?')
        elif re.search(r'\b(?:skin|neck|ass|butt)\b',en) and not re.search(r'\b(?:save\w*|risk\w*|kick\w*|cover\w*|find|pain|work\w*|bust\w*|out|stick\w*|haul\w*|breath\w*|hard|drag\w*)\b',en):
            found.append('body?')
        else:found.append('literal?')
    return found
def publish(out,content):
    out.parent.mkdir(exist_ok=True,parents=True)
    # Publish only a fully written file; never replace an existing output.
    fd,tmp=tempfile.mkstemp(dir=out.parent,suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as f:f.write(content)
        for k in range(10000):
            target=out if k==0 else out.with_name(out.stem+f'.{k}'+out.suffix)
            try:
                if os.name=='nt':os.rename(tmp,target)
                else:os.link(tmp,target)
                return target
            except FileExistsError:continue
        raise ValueError('no unused output name')
    finally:
        Path(tmp).unlink(missing_ok=True)

# Decode a whole stream only if every ID still matches the original ordered sequence.
def recover_batches(paths,rows,size,audit):
    decoded=[]
    for path in paths:
        raw=path.read_text('utf-8-sig').strip()
        if raw.startswith('~~~') or raw.startswith(chr(96)*3):
            fence=raw[:3];first,_,body=raw.partition('\n')
            require(first[3:].strip().lower() in ('','json','jsonl','ndjson') and body.endswith(fence),'invalid batch fence')
            raw=body[:-3].strip()
        pos=0
        while pos<len(raw):
            obj,end=STREAM.raw_decode(raw,pos)
            seq=obj if type(obj)==list and obj and isinstance(obj[0],list) else [obj]
            for pair in seq:
                if isinstance(pair,dict) and set(pair)=={'i','t'}:pair=[pair['i'],pair['t']]
                require(type(pair)==list and len(pair)==2 and type(pair[0])==int and type(pair[1])==str,'invalid translation pair')
                require(len(decoded)<len(rows) and pair[0]==rows[len(decoded)][0],'invalid ID')
                t=pair[1]
                require(not CONTROL.search(t) and '\\n' not in t,'invalid text')
                decoded.append((rows[len(decoded)],t.strip()))
            pos=SEP.match(raw,end).end()
    require(len(decoded)==len(rows),'missing rows')
    audit['repairs'].append('batch-layout')
    return decoded
STREAM=json.JSONDecoder(object_pairs_hook=unique)
SEP=re.compile(r'\s*,?\s*')
def read_all(paths,rows,size,audit):
    try:
        return [pair for k,p in enumerate(paths) for pair in read_batch(p,rows[k*size:(k+1)*size])]
    except ValueError as original:
        try:return recover_batches(paths,rows,size,audit)
        except ValueError:raise original from None

# Formatting only. Keep the spoken interruption and the question mark.
def layout(src,t):
    if ('…؟' in t or '...؟' in t) and guard.TAG_BREAK.search(src):
        candidate=guard.ELLIPSIS_AR.sub('…؟',t).replace('،…؟','…؟')
        if AR.search(candidate):t=candidate
    if '\n' in t and len(t)>41 and '<' not in t and '{' not in t and t.count('\n')==1 and not guard.TWO.search(src) and not guard.TWO.search(t):
        left,right=t.split('\n')
        if left and right and max(len(left),len(right))>40:
            candidate=fold(left+' '+right)
            if '\n' in candidate:t=candidate
    return t

def keep_tokens(values):
    if not values:return set()
    raw=values if isinstance(values,str) else ' '.join(values)
    parts=re.split(r'[\s,،]+',raw.strip())
    require(all(re.fullmatch(r'[0-9]+@[a-f0-9]{10}',t) for t in parts),'Invalid --keep. Use ID@hash separated by spaces or commas.')
    return set(parts)

def finish(w,out=None,allow=(),keep=(),patch=None,clear=False,layout_file=None,both=False):
    t=time.perf_counter()
    audit={'at':round(time.time(),3),'repairs':[],'status':'failed'}
    try:
        result=_finish(w,out,allow,keep,patch,clear,audit,layout_file,both)
        audit.update(status='published',over19=result['over19'],over40=result['over40'])
        return result
    except (ValueError,OSError,KeyError) as ex:
        if 'pending' not in audit:audit['error']=type(ex).__name__+': '+str(ex).split(' | ')[0][:120]
        raise
    finally:
        audit['check_ms']=round((time.perf_counter()-t)*1000,2)
        if (w/'run.json').is_file():
            try:
                with (w/'attempts.ndjson').open('a',encoding='utf8') as log:log.write(compact(audit)+'\n')
            except OSError as ex:print('history unavailable: '+str(ex),file=sys.stderr)


def _finish(w,out,allow,keep,patch,clear,audit,layout_file,both):
    start=time.perf_counter_ns()
    edits=patches(patch)
    audit['patch_ids']=sorted(edits)
    previous=load(w/'qa.json') if (w/'qa.json').exists() else {}
    retained={} if clear else {int(k):v for k,v in previous.get('retained',{}).items()}
    applied={};formatted=[]
    state=load(w/'run.json')
    src=Path(state['source']);raw=src.read_bytes()
    require(sha(raw)==state['sha'] and sha((w/state.get('input_name','input.ndjson')).read_bytes())==state['input_sha'],'source or input changed')
    if 'rows_sha' in state:
        encoded=(w/'rows.json').read_bytes()
        require(sha(encoded)==state['rows_sha'],'prepared rows changed')
        rows=list(map(tuple,json.loads(encoded)))
    else:rows=parse(raw)
    short=state.get('short')
    paths=[w/(f'batch_{k+1:03d}.txt' if short else batch(k+1)) for k in range(state['batches'])]
    if short:
        paths=sorted(w.glob('batch_*.txt'))
        require(paths and all(p.name==f'batch_{k:03d}.txt' and p.stat().st_size for k,p in enumerate(paths,1)),'missing or empty batch')
    else:require(set(w.glob('batch_*.ndjson'))==set(paths),'missing or extra batch')
    media=state.get('media',{})
    origin=Path(media.get('origin',src))
    default_ext='.ass' if 'ass' in media else '.srt'
    out=out or origin.with_name(origin.stem+('.AMS81-Voice.ar' if (w/'voice.json').exists() else '.AMS81-Lite.ar')+default_ext)
    require(out.suffix.lower() in ('.srt','.ass') and out.resolve() not in {src.resolve(),origin.resolve()},'choose a separate .srt or .ass output')
    translated={};auto=state.get('auto',{});tops=set(state.get('tops',[]));final=[]
    todo=[r for r in rows if str(r[0]) not in auto]
    generic=state.get('lang','en') not in ('en','tr')
    if edits:require(edits.keys()<={row[0] for row in rows},'unknown patch ID')
    allow=ids(allow)
    if allow:require(set(allow)<={r[0] for r in rows},'unknown non-dialogue ID')
    size=state.get('size',SIZE)
    undashed=[];blocks=[];issues={};omitted=list(state.get('removed',[]));speeds=[];long=[];hard=[];checked=[];targets=[]
    hints={**state.get('hints',{}),**state.get('votes',{})}
    inferred=guard.continuity(rows,hints,state.get('labels',{}),ms) if hints and not generic else {}
    scan_cache={}
    offers={};shortened=[]
    protected=[t[1] for t in state.get('terms',[]) if t[1]]
    choices={} if clear else previous.get('fit_offers',{})
    confirmed={i for i,t in edits.items() if t=='@'}
    proposed={}
    for i,t in list(edits.items()):
        if t.startswith('~') or (str(i) in choices and t!='@'):
            proposed[i]=edits.pop(i).removeprefix('~').strip()
    for i in confirmed:edits.pop(i)
    # Cache only cue-local checks across mandatory patch attempts. Always
    # recompute context, evidence, structural checks and final timings.
    memo_path=w/'local-checks.json'
    stamp=[state['rows_sha'],state.get('lang'),*[Path(m.__file__).stat().st_mtime_ns for m in (ext,guard,sys.modules[__name__])]]
    prior={};term_cache=None
    if memo_path.exists():
        try:
            data=load(memo_path)
            if data.get('stamp')==stamp and isinstance(data.get('rows'),dict):
                prior=data['rows']
                if data.get('glossary')==state.get('terms',[]):term_cache=data.get('refs')
        except (ValueError,OSError,KeyError,AttributeError):pass
    memo={}
    lang=state.get('lang','en');cuts=set(state.get('cuts',[]))
    terms=term_cache if isinstance(term_cache,dict) else ext.refs(rows,state.get('terms',[]))
    if short:
        pairs=[pair for p in paths for pair in compact_rows(p)]
        for j,(r,pair) in enumerate(zip(todo,pairs)):
            if r[0]!=pair[0]:raise ValueError(f'line {j+1}: expected ID {r[0]}, got {pair[0]}')
        require(len(pairs)==len(todo),f'expected {len(todo)} rows, got {len(pairs)}')
        given=dict(pairs)
        stream=((r,auto[str(r[0])] if str(r[0]) in auto else given[r[0]]) for r in rows)
        rule={}
        if state.get('clean'):
            import continuity81 as seriesdb
            try:rule=seriesdb.style(seriesdb.history(state.get('series',''),seriesdb.episode(state.get('episode',''))),[t for _,t in pairs])
            except Exception as exc:audit['repairs'].append('style:'+type(exc).__name__)
    else:stream=read_all(paths,rows,size,audit);rule={}
    for row,tr in stream:
        i,ts,src_line,duration=row
        draft=tr
        if edits or retained:
            if i in edits:applied[i]=[sha(tr.encode()),edits[i]]
            elif i in retained and retained[i][0]==sha(tr.encode()):
                text=retained[i][1]
                require(type(text)==str and not CONTROL.search(text) and '\\n' not in text,'invalid retained text')
                applied[i]=retained[i]
            if i in applied:tr=applied[i][1]
        plain=(TAG.sub('',src_line) if not src_line.isascii() or '<' in src_line or '{' in src_line else src_line).strip()
        if plain and not plain.isascii() and MUSIC.fullmatch(plain) and NOTE.search(plain):
            omitted.append(i);targets.append((plain,''));continue
        if not tr:
            if i not in allow and not re.fullmatch(r'[♪♫♬♩\s–—-]+',plain):hard.append([i,'empty dialogue or unconfirmed non-dialogue'])
            omitted.append(i);targets.append((plain,''));continue
        if i in allow:hard.append([i,'non-dialogue ID has text'])

        if state.get('clean') and '\n' in tr and tr.count('\n')>=2:
            tr=ext.turns(plain,tr)
        if state.get('clean') and ('--' in tr or cleaner.NOTE.search(plain)):
            clean=normalize(plain,cleaner.format_target(plain,tr))
        else:clean=normalize(plain,tr)
        if clean!=tr and not guard.TWO.search(plain) and any(tr.count(ch)>clean.count(ch) for ch in DASHES):undashed.append(i)
        if state.get('clean') and ('…؟' in clean or '...؟' in clean or (len(clean)>41 and '\n' in clean)) and clean.count('\n')<2:
            clean=layout(plain,clean)
        if lang=='en' and len(clean)*1000>19*duration and state.get('clean') and ('كما تعلم' in clean or clean.startswith('حس')) and len(TAG.sub('',clean).replace('\n',''))*1000>19*duration:
            shorter=guard.fit(plain,clean)
            if shorter!=clean:
                audit.setdefault('trimmed',[]).append(i)
                clean=shorter
        if short and str(i) not in auto and len(clean)*1000>19*duration and i not in applied and len(clean.replace('\n',''))*1000>19*duration and not BIDI.search(clean):
            import fit81
            budget=19*duration//1000
            reduced,option=fit81.choose(plain,clean,budget,protected)
            if reduced!=clean:
                clean=reduced
                audit.setdefault('compact',[]).append(i)
            if i in proposed:
                old=choices.get(str(i))
                sig=sha(draft.encode())
                if old and old[0]==sig:
                    new=fit81.validate(plain,clean,proposed[i],budget,protected,option)
                    if new and max(map(len,ext.sense.layout(new,TAG,guard.TWO).splitlines()))<=40:
                        clean=new
                        shortened.append(i)
                        applied[i]=[sig,clean]
            if not option and not previous and len(offers)<4:
                alternate=fit81.rephrase(plain,clean,budget,protected)
                if alternate:
                    option=(alternate,'~'+str(budget))
            if option and i in confirmed:
                # Recompute instead of trusting replacement text in a mutable QA file.
                sig=sha(draft.encode())
                if choices.get(str(i))==[sig,option[0],option[1]]:
                    clean=option[0]
                    applied[i]=[sig,clean]
                    shortened.append(i)
            if option and not previous and max(map(len,ext.sense.layout(option[0],TAG,guard.TWO).splitlines()))<=40:
                offers[i]=[sha(draft.encode()),option[0],option[1]]
        if len(clean)>40:
            if short:
                clean=ext.sense.layout(clean,TAG,guard.TWO)
            else:clean=wrap(clean)
        if clean!=tr or '\n' in draft and draft.count('\n')>1 and clean!=draft:formatted.append(i)
        tr=clean
        lines=(TAG.sub('',tr) if '<' in tr or '{' in tr or BIDI.search(tr) else tr).split('\n')
        if len(lines)>2 or (not lines[0].strip() if len(lines)==1 else any(not l.strip() for l in lines)):hard.append([i,'lines'])
        if not AR.search(tr) and not (ext.plain_term(TAG.sub('',tr),state.get('terms',[])) or not WORDS.search(plain) and not WORDS.search(TAG.sub('',tr))):hard.append([i,'no Arabic'])
        if ('<' in src_line or '<' in tr) and (italic_content(src_line)!=italic_content(tr) or not re.fullmatch(r'(?:<i></i>)*',''.join(italics(tr)))):hard.append([i,'italics'])
        if len(lines)==1:
            width=total_chars=len(lines[0])
        else:
            width=max(map(len,lines));total_chars=sum(map(len,lines))
        if width>40:
            long.append(i)
            if short:hard.append([i,'width'])
        if total_chars*1000>19*duration:speeds.append(i)
        bare=lines[0] if len(lines)==1 else '\n'.join(lines)
        targets.append((flat(plain),flat(MARK.sub('',bare))))
        pair=targets[-1]
        key=str(i)+'|'+pair[1]
        if key in prior and isinstance(prior[key],list):f=prior[key].copy()
        elif pair in scan_cache:f=scan_cache[pair].copy()
        else:
            f=scan(*pair,normalized=True,lang=lang,extra=True)
            if len(pair[0])<32:scan_cache[pair]=f.copy()
        memo[key]=f.copy()
        if str(i) in terms or str(i) in state.get('oracle',{}) or lang=='tr':ext.evidence(str(i),*pair,state,terms.get(str(i),()),f)
        if i in applied:
            prior_ar=flat(MARK.sub('',TAG.sub('',draft)))
            if lang=='en':guard.repair(pair[0].lower().replace('’',"'"),prior_ar,pair[1],f)
            guard.patch_quality(prior_ar,pair[1],f)
        if inferred and str(i) in inferred:
            extra=[]
            guard.speaker(pair[0],pair[1],inferred[str(i)],extra)
            if extra:f.append('continuity?')
        if hints and (hint:=hints.get(str(i))):
            if lang=='tr':ext.tr_voice(*pair,hint,f)
            elif lang=='en':guard.speaker(*pair,hint,f)
        if '\n' in plain and plain.count('\n')>=2 and len(ext.TURN.findall(plain))>=3 and len(re.findall(r'(?:^|\s)[-–—]\s+(?=\D)',tr))<len(ext.TURN.findall(plain)):
            f.append('turn-labels')
        if state.get('clean') and '|' in state['labels'].get(str(i),'') and guard.TWO.search(plain) and not guard.TWO.search(tr):
            f.append('turn-labels')
        if f:issues[i]=list(dict.fromkeys(f))
        if rule:tr=seriesdb.polish(tr,rule)
        final.append((plain,tr))
        if state.get('rtl'):tr=ext.rtl(tr)
        if 'ass' in media:translated[i]=tr
        if i in tops:tr=r'{\an8}'+tr
        blocks.append(f'{len(blocks)+1}\n{ts}\n{tr}\n\n')
        checked.append((ts,tr))
    if hints and not generic:
        for j,(i,ts,src,duration) in enumerate(rows):
            if not j or hints.get(str(i)) not in ('M','F') or not guard.ANSWER.match(targets[j][0]):continue
            prev=rows[j-1]
            if hints.get(str(prev[0]))==hints[str(i)] or not guard.reply(targets[j-1],targets[j],hints[str(i)]):continue
            gap=ms(ts.split()[0].split('-->')[0])-ms(prev[1].split('-->')[1].strip().split()[0])
            if 0<=gap<=1500:issues.setdefault(prev[0],[]).append('listener?')
    if state.get('clean'):
        if not generic:guard.listeners(rows,targets,hints,issues,ms)
        omitted.sort()
    if short and lang=='en':ext.sense.protect(rows,targets,cuts,issues,hints,state.get('labels',{}))
    if issues and not generic:guard.sentence_negation(rows,targets,issues,cuts,hints,state.get('labels',{}),ms)
    # Reused lines were already accepted in another episode.
    for k in auto:
        if int(k) not in applied:issues.pop(int(k),None)
    asks=guard.review(rows,targets,issues,size,cuts,generic=generic)
    asks={t:v for t,v in asks.items() if t.split('@')[0] not in auto or int(t.split('@')[0]) in applied}
    valid=keep_tokens(keep)
    old=set(previous.get('accepted',[])) if not clear else set()
    invalid=valid-asks.keys()
    accepted=sorted((old|valid)&asks.keys())
    pending={t:v for t,v in asks.items() if t not in accepted}
    if offers:
        # Keep hashes depend on neighbouring cues; never invalidate one with a speed edit.
        excluded=set(issues)|{i for i,_ in hard}
        borders={rows[k][0] for j,r in enumerate(rows) if r[0] in excluded for k in (j-1,j+1) if 0<=k<len(rows)}
        excluded.update(borders)
        offers=dict([(i,t) for i,t in offers.items() if i in speeds and i not in excluded][:4]) if pending or hard else {}
    declined=sorted((confirmed|proposed.keys())-set(shortened)-applied.keys())
    audit.update(fit_offers=list(offers),fit_accepted=shortened,fit_skipped=declined)
    audit.update(flags=issues,errors=hard,pending=list(pending),accepted=accepted,stale=sorted(invalid),retained=sorted(applied),formatted=len(formatted),over19=len(speeds),over40=len(long))
    if invalid and not edits:raise ValueError('Stale --keep. Retry with latest text and current tokens only.')
    save(w/'qa.json',dict(compact=audit.get('compact',[]),fit_offers=offers,fit_accepted=shortened,fit_skipped=declined,inferred=inferred,repairs=audit['repairs'],retained=applied,formatted=formatted,undashed=undashed,errors=hard,flags=issues,over19=speeds,over40=long,omitted=omitted,accepted=accepted,pending=pending))
    if hard or pending or invalid:
        audit['status']='review'
        try:save(memo_path,dict(stamp=stamp,rows=memo,glossary=state.get('terms',[]),refs=terms))
        except OSError:pass
        helptext={'width':'shorten to 2x40; keep meaning, ranks, names and turns','italics':'restore spoken <i> tags in order','lines':'use 1-2 nonempty lines','music':'set t empty','no Arabic':'supply Arabic dialogue','empty dialogue or unconfirmed non-dialogue':'supply dialogue or --non-dialogue ID','non-dialogue ID has text':'remove ID from --non-dialogue or clear t'}
        lines=['Stale --keep. Use latest tokens only.'] if invalid else []
        by_id={row[0]:k for k,row in enumerate(rows)};at={row[0]:k for k,row in enumerate(todo)}
        lines.extend('%03d:%d ID '%(1+at.get(i,0)//size,1+at.get(i,0)%size)+str(i)+' '+helptext.get(why,why) for i,why in hard)
        bundle=[]
        for token,val in pending.items():
            j=by_id[int(token.split('@')[0])]
            src_preview,tr_preview=targets[j]
            left=j;right=j
            if j and j not in cuts:left-=1
            if j+1<len(rows) and j+1 not in cuts:right+=1
            bundle.append([token,val,src_preview,tr_preview,[targets[k] for k in range(left,right+1) if k!=j]])
            lines.append(token+' '+re.sub(r'^\d+:\d+ ', '', val))
        save(w/'review.json',bundle)
        fit_note=' Optional fit '+', '.join(str(i)+' '+v[2] for i,v in offers.items())+'. ' if offers else ''
        raise ValueError('--patch / verified --keep. '+fit_note+(' | '.join(lines) if len(lines)<=24 else 'See all in qa.json and review.json. '+' | '.join(lines[:4])))
    if (w/'review.json').exists():save(w/'review.json',[])
    require(blocks,'no translated dialogue')
    data=''.join(blocks).encode('utf8')
    # Input timestamps were already parsed. Compare each serialized field in order.
    emitted=data.decode('utf8').split('\n\n')
    require(len(emitted)==len(checked)+1 and not emitted[-1] and all(
        chunk==f'{j}\n{ts}\n{tr}' for j,(chunk,(ts,tr)) in enumerate(zip(emitted,checked),1)
    ),'rebuild mismatch')
    extra={}
    if not layout_file and state.get('ass_layout'):layout_file=Path(state['ass_layout'])
    ass_only=out.suffix.lower()=='.ass'
    if layout_file or ass_only or both:
        tic=time.perf_counter()
        if 'ass' in media:
            import media81
            ass=media81.render(media,translated)
            extra.update(ass_events=media['events'],inline_estimates=media['inline'],karaoke=media['karaoke'])
        elif layout_file:
            from layout81 import render
            ass=render(data.replace(rb'{\an8}',b''),layout_file)
        else:
            import media81
            ass=media81.basic(checked)
        target=publish(out,ass if ass_only else data)
        ap=target if ass_only else publish(target.with_suffix('.ass'),ass)
        sp=publish(target.with_suffix('.srt'),data) if ass_only and both else None if ass_only else target
        require(ap.read_bytes()==ass and (not sp or sp.read_bytes()==data),'file verification failed')
        if sp:extra['srt_output']=str(sp.resolve())
        extra.update(ass_output=str(ap.resolve()),ass_s=round(time.perf_counter()-tic,4))
    else:target=publish(out,data)
    series_result={}
    if state.get('series'):
        try:
            import continuity81 as seriesdb
            series_result['series_terms']=seriesdb.store(state['series'],targets,state['names'],state['terms'][:state['seed']])
            seriesdb.store_lines(state['series'],seriesdb.episode(state.get('episode','')),final,0)
        except Exception as exc:series_result['memory_error']=type(exc).__name__
    end=time.perf_counter_ns()
    def seconds(ns):return round(ns/1e9,4)
    total=end-state['start']
    valid=0<=state['ready']-state['start']<=start-state['start']<=total and abs((time.time_ns()-state['wall'])-total)<2e9
    result=dict(output=str(target.resolve()),formatted=len(formatted),applied=len(applied),undashed=len(undashed),dialogue=len(blocks),omitted=len(omitted),over19=len(speeds),over40=len(long),flags=len(issues),accepted=len(accepted),advisories=len(issues)-len(accepted),
        prepare_s=seconds(state['ready']-state['start']),translation_interval_s=seconds(start-state['ready']) if valid else None,
        check_build_s=seconds(end-start),total_s=seconds(total) if valid else None,timer_valid=valid)
    if state.get('clean'):result.update(lang=lang,scenes=len(cuts)+1,es=state.get('reference'),trimmed=len(audit.get('trimmed',[])),repairs=audit['repairs'],continuity=len(inferred),auto_omitted=len(state['removed']),labels=len(state['labels']),active_hints=len(state['hints']),batches=len(paths))
    result.update(series_result,**extra)
    if auto:result['reused']=len(auto)
    if rule.get('stop'):result['style']='no final stop'
    if audit.get('compact'):result['compacted']=len(audit['compact'])
    if shortened:result['fit_accepted']=len(shortened)
    if declined:result['fit_skipped']=len(declined)
    history=w/'attempts.ndjson'
    result['finish_attempts']=1+(len(history.read_bytes().splitlines()) if history.exists() else 0)
    if result['advisories']:
        cleared={int(t.split('@')[0]) for t in accepted}
        result['advisory_preview']={i:issues[i] for i in sorted(issues.keys()-cleared)[:6]}
    save(w/'report.json',result)
    return result
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='cmd',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--watch',action='store_true');prep.add_argument('src',type=Path);prep.add_argument('work',type=Path)
    ext.options(prep)
    sub.add_parser('tracks').add_argument('video',type=Path)
    voice=prep.add_mutually_exclusive_group()
    voice.add_argument('--voice',dest='video',type=Path,metavar='VIDEO')
    voice.add_argument('--no-voice',action='store_true')
    prep.add_argument('--track',type=int)
    prep.add_argument('--fresh',action='store_true')
    prep.add_argument('--mode',choices=['fast','turns'])
    sub.add_parser('ready').add_argument('work',type=Path)
    sub.add_parser('status').add_argument('work',type=Path)
    learn=sub.add_parser('learn')
    for key in ['src','arabic','out']:learn.add_argument(key,type=Path)
    good=sub.add_parser('approve')
    for key in ['src','arabic']:good.add_argument(key,type=Path)
    good.add_argument('--series');good.add_argument('--src-lang',default='auto')
    end=sub.add_parser('finish');end.add_argument('--patch',type=Path);end.add_argument('work',type=Path);end.add_argument('--out',type=Path)
    end.add_argument('--non-dialogue',nargs='+',default=[])
    end.add_argument('--clear-patch',action='store_true')
    end.add_argument('--layout',type=Path)
    end.add_argument('--both',action='store_true')
    end.add_argument('--keep',nargs='+',default=[])
    args=parser.parse_args()
    try:
        if args.cmd=='tracks':
            import media81
            result=media81.tracks(args.video)
        elif args.cmd=='ready':result=ready(args.work)
        elif args.cmd=='status':result=status(args.work)
        elif args.cmd=='approve':result=approve(args.src,args.arabic,args.src_lang,args.series)
        elif args.cmd=='learn':result=ext.learn(args.src,args.arabic,args.out,parse,ms)
        elif args.cmd=='prepare':
            if args.video is None and (args.track is not None or args.fresh or args.mode):
                parser.error('Audio options require --voice VIDEO')
            import context81
            args.work=context81.setup(args,args.work)
            if args.video is not None:
                import importlib.util,subprocess
                backend=Path(__file__).resolve().parent/'audio/job.py'
                try:
                    spec=importlib.util.spec_from_file_location('ams_voice_worker',backend)
                    worker=importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(worker)
                    args.mode=args.mode or 'fast'
                    info=worker.prepare_voice(args.work,args,sys.modules[__name__])
                except (OSError,ValueError,KeyError,RuntimeError,subprocess.TimeoutExpired) as exc:
                    if args.watch:
                        args.work.mkdir(parents=True,exist_ok=True)
                        announce(args.work,{'failed':str(exc)})
                    sys.exit(str(exc))
                print(display(info))
                sys.exit(0)
            try:result=prepare(args.src,args.work,clean=True,lang=args.src_lang,es=args.es,glossary=args.glossary,series=args.series,rtl=not args.no_rtl,short=True,layout_file=args.layout,media=args.media,who=args.who)
            except (OSError,ValueError,KeyError) as e:
                if args.watch:
                    args.work.mkdir(parents=True,exist_ok=True)
                    announce(args.work,{'failed':str(e)})
                raise
            meter(args.work,'before',result,args.watch)
            if args.watch and os.getenv('AMS_NO_QUOTA')!='1' and 'meter_error' not in result:sys.exit(0)
        else:
            result=finish(args.work,args.out,args.non_dialogue,args.keep,args.patch,args.clear_patch,args.layout,args.both)
            if (args.work/'voice.json').exists():
                au=load(args.work/'voice.json')
                result.update(au,prepare_without_voice_s=round(result['prepare_s']-au['audio_wall_s'],4))
                save(args.work/'report.json',result)
            meter(args.work,'after',result)
        print(display(result))
    except (OSError,ValueError,KeyError) as exc:sys.exit(str(exc))






