"""Local subtitle extraction and ASS event round-trip. No model or network."""
from pathlib import Path
import hashlib,json,re,shutil,subprocess,unicodedata

GROUPS='en eng english|pt por portuguese português|tr tur turkish|ja jpn japanese|es spa spanish|de deu ger german|fr fra fre french|it ita italian|ru rus russian|zh zho chi chinese|ko kor korean|nl nld dut dutch|pl pol polish|uk ukr ukrainian|hi hin hindi|id ind indonesian|ar ara arabic|sv swe|th tha|vi vie|el ell gre|fa fas per|ur urd|he heb|da dan|fi fin|cs ces cze|ro ron rum|hu hun|bn ben|no nor|ta tam|ms msa may'
LANG={a:g.split()[0] for g in GROUPS.split('|') for a in g.split()}
def code(s):
    s=s.lower().strip().replace('_','-')
    key=s.split('-')[0]
    if key in LANG:return LANG[key]
    if re.fullmatch('[a-z]{2,3}|auto|other',key):return key
    raise ValueError('Use a language code, e.g. pt, ja, en or other')
def tool(name):
    home=Path('C:/Program Files/MKVToolNix')/(name+'.exe')
    return str(home) if home.is_file() else shutil.which(name)
def mkv(name,args):
    try:
        p=subprocess.run([tool(name),'--output-charset','UTF-8',*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=180)
    except subprocess.TimeoutExpired:raise ValueError(name+' timed out')
    if p.returncode:raise ValueError((p.stderr or p.stdout).decode('utf8','replace')[-350:])
    return p.stdout
def invoke(name,args):
    bin=Path.home()/'.gemini/config/skills/torrentx/bin/alass-windows64/ffmpeg/bin'/(name+'.exe')
    exe=str(bin) if bin.is_file() else shutil.which(name)
    if not exe:raise ValueError(name+' missing')
    try:
        p=subprocess.run([exe,'-v','error',*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=180)
    except subprocess.TimeoutExpired:raise ValueError(name+' timed out')
    if p.returncode:raise ValueError(name+' failed: '+p.stderr.decode('utf8','replace')[-300:])
    return p.stdout
CODECS={'ass':'ass','subrip':'srt','mov_text':'srt','webvtt':'srt','text':'srt','ssa':'ass'}
def tracks(video):
    video=video.resolve(strict=True)
    native=video.suffix.lower()=='.mkv' and tool('mkvmerge') and tool('mkvextract')
    if native:
        streams=[]
        for item in json.loads(mkv('mkvmerge',['-J',str(video)]))['tracks']:
            if item['type']!='subtitles':continue
            t=item['properties']
            key=t['codec_id']
            codec={'S_TEXT/ASS':'ass','S_TEXT/UTF8':'subrip'}.get(key,key)
            streams.append(dict(index=item['id'],codec_name=codec,tags=dict(language=t.get('language','und'),title=t.get('track_name','')),disposition=dict(default=t.get('default_track'),forced=t.get('forced_track'),hearing_impaired=t.get('hearing_impaired'))))
    else:
        streams=json.loads(invoke('ffprobe',['-select_streams','s','-show_entries','stream=index,codec_name:stream_tags=language,title:stream_disposition=default,forced,hearing_impaired','-of','json',str(video)]))['streams']
    result=[]
    for s in streams:
        tags=s.get('tags',{});disp=s.get('disposition',{})
        title=tags.get('title','')[:160];lang=tags.get('language','und')
        try:lang=code(lang)
        except ValueError:lang='und'
        codec=s.get('codec_name','unknown')
        partial=bool(disp.get('forced') or re.search(r'\b(forced|signs?(?: & songs?)?|songs? only|commentary)\b',title,re.I) and not re.search(r'\bfull\b',title,re.I))
        result.append(dict(engine='mkvextract' if native else 'ffmpeg',index=s['index'],lang=lang,title=title,codec=codec,partial=partial,default=bool(disp.get('default')),sdh=bool(disp.get('hearing_impaired') or re.search(r'\bSDH\b',title,re.I))))
    return result
def select(items,lang,index):
    choices=[s for s in items if (index is None or s['index']==index) and (lang=='auto' or s['lang']==lang or index is not None and s['lang']=='und')]
    if not choices:raise ValueError('No matching subtitle track: '+json.dumps(items,ensure_ascii=False))
    good=[s for s in choices if s['codec'] in CODECS and (index is not None or not s['partial'])]
    if not good:raise ValueError('No full text subtitles. Image subtitles need OCR. For partial text use --sub-index explicitly. '+str(choices))
    if index is None:
        if len({s['lang'] for s in good})>1:raise ValueError('Specify --src-lang or --sub-index: '+str(good))
        def rank(s):return (not s['sdh'],bool(re.search(r'\bfull\b',s['title'],re.I)),s['default'])
        good=[x for x in good if rank(x)==max(map(rank,good))]
    if len(good)!=1:raise ValueError('Choose --sub-index: '+str(good))
    return good[0]

def stamp(ms):
    return '%02d:%02d:%02d,%03d'%(ms//3600000,ms//60000%60,ms//1000%60,ms%1000)
def millis(t):
    h,m,s=re.split(':',t.strip())
    return (int(h)*3600+int(m)*60)*1000+round(float(s.replace(',','.'))*1000)
def centi(ms):
    c=(ms+5)//10
    return '%d:%02d:%02d.%02d'%(c//360000,c//6000%60,c//100%60,c%100)
def digest(b):return hashlib.sha256(b).hexdigest()
TOKEN=re.compile(r'(\{[^{}]*\}|\\[Nnh])')
KARA=re.compile(r'\\(?:[kK][oft]?)\s*\d+')
def segments(text):
    visible='';anchors=[];draw=False
    for part in TOKEN.split(text):
        if not part:continue
        if part.startswith('{') and part.endswith('}'):
            for tag in re.finditer(r'\\(?:p(\d+)|r[^\\}]*)',part):
                draw=int(tag[1] or '0')>0
            anchors.append([len(visible),part])
        elif draw:anchors.append([len(visible),part])
        elif part in (r'\N',r'\n',r'\h'):
            anchors.append([len(visible),part]);visible+=' '
        else:visible+=part
    return visible,anchors

def read_ass(data):
    lines=data.decode('utf-8-sig').splitlines()
    events=False;fmt=[];spans=[];entries=[];groups={};section='';sfmt=[];high=set();who=[];tops=[]
    for j,line in enumerate(lines):
        if line.strip().startswith('['):section=line.strip().lower();events=section=='[events]'
        if section.startswith('[v4') and ':' in line:
            head,_,body=line.partition(':');cells=[x.strip() for x in body.split(',')]
            if head.lower()=='format':sfmt=[x.lower() for x in cells]
            elif head.lower()=='style' and 'alignment' in sfmt and len(cells)==len(sfmt):
                if cells[sfmt.index('alignment')] in (('7','8','9') if '+' in section else ('5','6','7')):high.add(cells[0].lstrip('*'))
        if not events:continue
        if line.lower().startswith('format:'):
            fmt=[x.strip().lower() for x in line.split(':',1)[1].split(',')];continue
        if not line.lower().startswith('dialogue:'):continue
        if not fmt or fmt[-1]!='text' or not {'start','end','style'}<=set(fmt):raise ValueError('Unsupported ASS Events Format')
        values=line.split(',',len(fmt)-1)
        if len(values)!=len(fmt):raise ValueError('Invalid ASS event '+str(j+1))
        row=dict(zip(fmt,values));txt=row['text'];style=row['style']
        if txt.count('{')!=txt.count('}') or re.search(r'Dialogue:\s*\d+,\d+:\d\d:',txt):
            raise ValueError(f'Broken ASS overrides/event at line {j+1}. Re-extract with MKVToolNix.')
        vis,anchors=segments(txt)
        plain=' '.join(vis.split())
        if not plain or not any(c.isalpha() for c in plain):continue
        start,end=millis(row['start']),millis(row['end'])
        if end<=start:continue
        song=bool(KARA.search(txt) or re.search(r'lyric|song|karaoke|opening|ending|^OP$|^ED$',style,re.I) or '♪' in txt)
        sign=bool(re.search(r'sign|title|credit|label|screen|typeset|placard',style,re.I) or re.search(r'\\(?:pos|move)\(',txt))
        kind='song' if song else 'sign' if sign else ''
        key=(plain,style,kind)
        idx=None
        if kind:
            for k in reversed(groups.get(key,[])):
                lo,hi=spans[k][:2]
                if start<=hi+80 and end>=lo-80:
                    idx=k;spans[k][:2]=[min(start,lo),max(end,hi)];break
        if idx is None:
            idx=len(spans);spans.append([start,end,plain,kind])
            who.append(row.get('name',row.get('actor','')).strip() if not kind else '')
            forced=re.search(r'\\an(\d)',txt)
            tops.append(not re.search(r'\\(?:pos|move)\(',txt) and (forced[1] in '789' if forced else style.lstrip('*') in high))
            if kind:groups.setdefault(key,[]).append(idx)
        entries.append((j,idx,len(txt),vis,anchors))
    if not entries:raise ValueError('ASS contains no translatable text events')
    ids={k:i for i,k in enumerate(sorted(range(len(spans)),key=lambda k:spans[k][0]),1)}
    srt='';roles={}
    for k,i in ids.items():
        lo,hi,text,kind=spans[k]
        if kind:roles[str(i)]=kind
        srt+=f'{i}\n{stamp(lo)} --> {stamp(hi)}\n{text}\n\n'
    return srt.encode(),roles,[(j,ids[k],size,vis,tags) for j,k,size,vis,tags in entries],lines,dict(who=actors({ids[k]:n for k,n in enumerate(who)},{ids[k] for k,x in enumerate(spans) if not x[3]}),tops=sorted(ids[k] for k,x in enumerate(tops) if x))

def actors(names,spoken):
    # The Name column often holds staff notes. Use it only when it clearly names the cast.
    good={i:n for i,n in names.items() if i in spoken and re.fullmatch(r"[^\W\d_][\w .'’-]{0,23}",n)}
    return good if len(set(good.values()))>1 and len(good)>=.3*len(spoken) else {}

BIDI=re.compile(r'[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
WRAPPED=re.compile(r'((?:\{[^{}]*\})*)(.*?)((?:\{[^{}]*\})*)',re.S)
def place(text,vis,tags,kind=''):
    # Preserve order and every override block. Arabic words are never cut, except between
    # karaoke syllables. Arabic line breaks win over the source ones, and no line stays empty.
    marked=BIDI.search(text)
    text=BIDI.sub('',text)
    if re.search(r'[{}\\]',text):raise ValueError('Unsafe ASS control in translated text')
    breaks=[p for p,t in tags if t in (r'\N',r'\n')]
    tags=[(p,t) for p,t in tags if t not in (r'\N',r'\n',r'\h')]
    bounds=[i for i,c in enumerate(text) if not unicodedata.combining(c)]+[len(text)]
    words=[i for i,c in enumerate(text) if c.isspace() and 0<i<len(text)-1]
    cuts=[i for i,c in enumerate(text) if c=='\n']
    if not cuts and breaks and (kind or len(text)>40):
        free=list(words)
        for p in breaks:
            spot=[i for i in free if not cuts or i>cuts[-1]]
            if not vis[:p].strip() or not vis[p:].strip() or not spot:continue
            cuts.append(min(spot,key=lambda i:abs(i-len(text)*p/len(vis))))
    marks=[(c,0,r'\N') for c in cuts];last=0
    for pos,t in tags:
        if not vis[:pos].strip():at=0
        elif not vis[pos:].strip():at=len(text)
        else:
            want=len(text)*pos/len(vis)
            at=min(bounds if KARA.search(t) else words or [0,len(text)],key=lambda v:abs(v-want))
        at=last=max(last,at)
        marks.append((at,1,t))
    out=[];last=0
    for at,_,t in sorted(marks,key=lambda m:m[:2]):
        out.append(text[last:at]);out.append(t);last=max(last,at)
        if t==r'\N' and text[last:last+1].isspace():last+=1
    out.append(text[last:])
    result=''.join(out).replace('\n',' ')
    if not marked or any(re.search(r'\\p[1-9]',t) for _,t in tags):return result
    def embed(row):
        lead,body,tail=WRAPPED.fullmatch(row).groups()
        return lead+'\u202b'+body+'\u202c'+tail if body.strip() else row
    return r'\N'.join(map(embed,result.split(r'\N')))
def render(meta,translated):
    data=Path(meta['ass']).read_bytes()
    if digest(data)!=meta['hash']:raise ValueError('Original ASS changed')
    _,_,entries,lines,_=read_ass(data)
    for j,i,size,vis,tags in entries:
        if i not in translated:raise ValueError(f'Missing ASS text at ID {i}')
        lines[j]=lines[j][:-size]+place(translated[i],vis,tags,meta.get('roles',{}).get(str(i),''))
    result='\r\n'.join(lines)
    if re.findall(r'\{[^{}\r\n]*\}',result)!=re.findall(r'\{[^{}\r\n]*\}',data.decode('utf-8-sig')):
        raise ValueError('ASS override mismatch')
    return ('\r\n'.join(lines)+'\r\n').encode('utf-8-sig')

def basic(checked):
    from layout81 import head
    result=[head]
    for ts,tr in checked:
        start,end=[millis(t.strip().split()[0]) for t in ts.split('-->')]
        end=max(end,start+10)
        top=tr.startswith(r'{\an8}')
        if top:tr=tr[6:]
        if re.search(r'[{}\\]',tr):raise ValueError('Unsafe ASS control in translated text')
        text=tr.replace('<i>',r'{\i1}').replace('</i>',r'{\i0}').replace('\n',r'\N')
        result.append(f'Dialogue: 0,{centi(start)},{centi(end)},{"Upper" if top else "Dialogue"},,0,0,0,,{text}\n')
    return ''.join(result).encode('utf-8-sig')


def setup(args,w):
    src=args.src.resolve(strict=True)
    kind=src.suffix.lower()
    info={'origin':str(src)}
    if kind=='.srt':
        if args.sub_index is not None:raise ValueError('Subtitle index requires video')
        return None
    folder=w/'media'
    folder.mkdir(parents=True,exist_ok=False)
    if kind!='.ass':
        if kind not in ('.mkv','.mp4','.m4v','.mov','.webm','.avi','.ts','.m2ts'):raise ValueError('Use SRT, ASS or video')
        track=select(tracks(src),code(args.src_lang),args.sub_index)
        info['track']=track
        if args.src_lang=='auto' and track['lang']!='und':args.src_lang=track['lang']
        fmt=CODECS[track['codec']]
        dest=folder/('embedded.'+fmt)
        codec='copy' if track['codec'] in ('subrip','ass') else fmt
        if track['engine']=='mkvextract':
            mkv('mkvextract',[str(src),'tracks',str(track['index'])+':'+str(dest)])
        else:invoke('ffmpeg',['-nostdin','-n','-copyts','-i',str(src),'-map','0:'+str(track['index']),'-c:s',codec,str(dest)])
        src=dest
    elif args.sub_index is not None:raise ValueError('Subtitle index requires video')
    if src.suffix.lower()=='.ass':
        raw=src.read_bytes()
        srt,roles,entries,_,extra=read_ass(raw)
        info.update(who={str(k):v for k,v in extra['who'].items()},tops=extra['tops'],ass=str(src),hash=digest(raw),roles=roles,events=len(entries),
                    inline=sum(any(0<x<len(vis) for x,t in tags) for _,_,_,vis,tags in entries),
                    karaoke=sum(any(KARA.search(t) for x,t in tags) for _,_,_,vis,tags in entries))
        src=folder/'dialogue.srt'
        src.write_bytes(srt)
    args.src=src
    return info



