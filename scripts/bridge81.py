"""Local, optional source evidence. Reference text never goes to the translator."""
from pathlib import Path
import re,json
from collections import Counter,defaultdict
import guard81 as g
import sense81 as sense
def options(p):
    p.add_argument('--src-lang',default='auto')
    p.add_argument('--sub-index',type=int,help='subtitle index returned by tracks')
    p.add_argument('--es',type=Path)
    p.add_argument('--glossary',type=Path)
    p.add_argument('--bundle',action='store_true',help='Use shared glossary/ranks and layout alongside the source')
    p.add_argument('--layout',type=Path)
    p.add_argument('--series',help='stable series name, auto from SxxExx if omitted, off to disable')
    p.add_argument('--who',type=Path,help='second SRT/ASS of the same cut that names the speakers')
    p.add_argument('--no-rtl',action='store_true')
def lang(src,rows,choice):
    if choice!='auto':
        if choice in ('en','tr'):return choice
        from media81 import code
        return code(choice)
    m=re.search(r'(?:^|\.)([a-z]{2,3}(?:[-_][a-z]{2})?)\.(?:srt|ass)$',src.name,re.I)
    if m:
        from media81 import code
        if code(m[1]) in ('en','tr','pt','ja','it','es','ru','de','fr','ko','zh','hi','pl','uk','nl','sv','vi','id','ar','th','he','el','fa','bn','da','fi','cs','ro','hu','ta','ms','no','ur'):return code(m[1])
    if re.search(r'\.(tr|tur)\.srt$',src.name,re.I):return 'tr'
    if re.search(r'\.(en|eng)\.srt$',src.name,re.I):return 'en'
    sample=' '.join(r[2] for r in rows[:100])
    if re.search(r'[\u3040-\u30ff]',sample):return 'ja'
    if re.search(r'[\uac00-\ud7af]',sample):return 'ko'
    if re.search(r'[\u4e00-\u9fff]',sample):return 'zh'
    if re.search(r'\b(?:não|você|vocês|obrigad[oa]|estão|também|amanhã|então|preciso|agora|bom dia)\b',sample,re.I):return 'pt'
    if re.search(r'[¿¡]|\b(?:gracias|usted|estoy|señor)\b',sample,re.I):return 'es'
    if re.search(r'[а-яА-Я]',sample):return 'other'
    return 'tr' if len(re.findall(r'[ğĞıİşŞ]|\b(?:bir|ben|değil|evet|hayır|şimdi|tamam|sen|ama|yok)\b',sample.lower()))>=5 else ('en' if re.search(r"\b(?:the|you|we|and|but|it's|are|they|this|that|is|hello|yes|what|would|your|please|have|where|with|why|don't|she|he)\b",sample,re.I) else 'other')
def bounds(rows,ms):
    out=[]
    for i,t,_,duration in rows:
        a=ms(t.split('-->')[0].strip());out.append((a,a+duration))
    return out
def audit(rows,ms,starts=None):
    spans=[(starts[i],starts[i]+d) for i,_,_,d in rows] if starts else bounds(rows,ms)
    cuts=[j for j in range(1,len(rows)) if spans[j][0]-spans[j-1][1]>=3500]
    return dict(cuts=cuts,scenes=len(cuts)+1,overlaps=sum(a[1]>b[0] for a,b in zip(spans,spans[1:])),out_of_order=sum(a[0]>b[0] for a,b in zip(spans,spans[1:])),very_short=sum(d<400 for _,_,_,d in rows),multi=sum(s.count('\n')>=2 for _,_,s,_ in rows))
def aligned(rows,other,ms):
    # Reciprocal one-to-one matching, no index fallback. Reject ambiguous cuts.
    A=bounds(rows,ms);B=bounds(other,ms)
    ordered=sorted(range(len(B)),key=lambda j:B[j][0])
    used=Counter();hit={};k=0
    for i in sorted(range(len(A)),key=lambda i:A[i][0]):
        start,end=A[i]
        while k<len(B) and B[ordered[k]][1]<=start:k+=1
        candidates=[];p=k
        while p<len(B) and B[ordered[p]][0]<end:
            j=ordered[p];p+=1
            x,y=B[j];overlap=min(y,end)-max(x,start)
            if overlap>0 and overlap>=.35*min(end-start,y-x):used[j]+=1;candidates.append(j)
        if len(candidates)==1:
            j=candidates[0];x,y=B[j]
            if min(end,y)-max(start,x)>=.70*max(end-start,y-x):hit[i]=j
    return {i:j for i,j in hit.items() if used[j]==1}
def spanish(rows,other,ms):
    import oracle81 as o
    hits=aligned(rows,other,ms);signals={};text={}
    if not hits or len(hits)<.35*len(rows):return {},{},dict(status='timing-mismatch',matched=len(hits))
    for i,j in hits.items():
        ident,_,src,_=rows[i]
        es=' '.join(o.TAG_RE.sub('',other[j][2]).split())
        if g.TWO.search(es) or g.TWO.search(src) or '♪' in es or '[' in es:continue
        codes=[]
        for who,f,m in [('S',o.ORACLE_SPK_FEM,o.ORACLE_SPK_MASC),('A',o.ORACLE_ADR_FEM,o.ORACLE_ADR_MASC)]:
            female=o._lower_hit(f,es);male=o._lower_hit(m,es)
            if bool(female)!=bool(male):
                adj=(female or male)[0].split()[-1].lower()
                if adj.endswith(('a','o')) and adj not in {'solo','sola','hecho','hecha','estado','todo','toda','hablando'}:
                    codes.append(who+('F' if female else 'M'))
        if re.search(r'\b(?:vosotros|vosotras|ustedes)\b',es,re.I):codes.append('AP')
        if codes:
            signals[str(ident)]=','.join(codes);text[str(ident)]=es
    return signals,text,dict(status='ok' if signals else 'no-clear-signals',matched=len(hits),signals=len(signals))
def clean_cell(s):return s.strip(' *‘’«»"'+chr(96))
def glossary(path):
    raw=path.read_text('utf-8-sig')
    if path.suffix.lower()=='.json':
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError('glossary expects a JSON object')
        for k,v in data.items():
            if isinstance(v,str):yield k,v,''
            elif isinstance(v,dict) and isinstance(v.get('ar'),str) and v.get('gender','') in ('M','F',''):yield k,v['ar'],v.get('gender','')
            else:raise ValueError('invalid glossary entry')
        return
    header=[]
    for line in raw.splitlines():
        if not line.startswith('|'):header=[];continue
        parts=[x.strip() for x in line.strip('|').split('|')]
        if not header:header=parts;continue
        if not parts or ':' in parts[0] and '---' in parts[0]:continue
        def col(pattern):
            return next((parts[i] for i,h in enumerate(header) if i<len(parts) and re.search(pattern,h,re.I)),'')
        src=col('تركي|إنجليز|english|turkish|source')
        ar=col('عربي|الترجمة المو|arabic|target')
        sex=clean_cell(col('الجنس|gender'))
        if not src or not ar:continue
        terms=re.findall(chr(96)+'([^'+chr(96)+']+)'+chr(96),src) or [clean_cell(src)]
        for t in terms:
            if '/' in t or '/' in ar or len(terms)>1:continue
            yield clean_cell(t),clean_cell(ar),{'ذكر':'M','أنثى':'F','M':'M','F':'F'}.get(sex,'')
# Japanese, Chinese, Korean and Thai do not separate words with spaces.
UNSPACED='\u0e00-\u0eff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af'
def term_pattern(k):
    def edge(c,look):
        if re.match('[\u30a1-\u30fa\u30fc]',c):return '(?'+look+'[\u30a1-\u30fa\u30fc])'
        return '' if re.match('['+UNSPACED+']',c) else '(?'+look+r'[^\W'+UNSPACED+'])'
    return edge(k[0],'<!')+re.escape(k)+edge(k[-1],'!')
def fold(s):return ' '.join(s.lower().replace('i\u0307','i').strip(' .,?!:«»؟،').split())
def select_terms(path,rows,extra=''):
    terms={};bad=set()
    for key,ar,gender in glossary(path):
        k=fold(key)
        if len(k)<2 or len(k)>70 or len(ar)>80 or not re.search(r'[^\W_]',ar) or '\n' in ar:continue
        if k in terms and terms[k][1:]!=[ar,gender]:bad.add(k)
        terms[k]=[key,ar,gender]
    if not terms:raise ValueError('No usable glossary terms')
    text='\n'.join(fold(x[2]) for x in rows)+'\n'+fold(extra)
    keep={}
    for k,v in terms.items():
        if k in bad:continue
        if re.search(term_pattern(k),text):keep[k]=v
        if v[2] and ' ' in k and ' ' in v[1] and k.split()[0] not in ('mr','mrs','dr','miss','ms'):
            name=k.split()[0]
            short=[v[0].split()[0],v[1].split()[0],v[2]]
            if name in keep and keep[name]!=short:bad.add(name)
            if name not in terms and re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',text):keep[name]=short
    return [v for k,v in keep.items() if k not in bad]
def refs(rows,terms):
    if not terms:return {}
    lookup={fold(x[0]):x for x in terms}
    rx=re.compile('|'.join(map(term_pattern,sorted(lookup,key=len,reverse=True))))
    out={}
    for i,_,s,_ in rows:
        norm=fold(s)
        hits=rx.findall(norm)
        if not hits:continue
        matched=dict.fromkeys(hits)
        if matched:out[str(i)]=[lookup[k] for k in matched]
    return out
def learn(src,ar,out,parse,ms):
    rows=parse(src.read_bytes());translated=parse(ar.read_bytes())
    links=aligned(rows,translated,ms);pairs=defaultdict(Counter)
    for i,j in links.items():
        a=' '.join(rows[i][2].split());b=' '.join(BIDI.sub('',translated[j][2]).split())
        if 2<=len(a)<=60 and 1<=len(b)<=70 and not re.search(r'[\[\]<>♪]',a+b) and not g.TWO.search(a):
            pairs[a][b]+=1
    result={k:next(iter(v)) for k,v in pairs.items() if len(v)==1 and sum(v.values())>=2}
    with out.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    return {'candidates':len(result),'matched':len(links),'review_before_use':True}
TURN=re.compile(r'(?m)^\s*[-–—]\s*(?=[^\s\d])')
def turns(src,t):
    if src.count('\n')<2:return t
    explicit=len(TURN.findall(src))>=3 or len(TURN.findall(t))>=3
    turns=[re.sub(r'^[-–—]\s+(?=\D)','',x.strip()) if explicit else x.strip() for x in t.splitlines()]
    if len(turns)!=src.count('\n')+1 or not all(turns):return t
    def join(seq):return '- '+' - '.join(seq) if explicit else ' '.join(seq)
    options=[(join(turns[:j]),join(turns[j:])) for j in range(1,len(turns))]
    return '\n'.join(min(options,key=lambda xy:max(map(len,xy))))
BIDI=re.compile(r'[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
def rtl(t):
    # One embedding per line keeps punctuation, digits and Latin words in place in every player.
    return '\n'.join('\u202b'+s+'\u202c' for s in BIDI.sub('',t).split('\n'))
SOUND=re.compile('音|声|笑|泣|息|拍手|鳴|歌|曲|悲鳴|歓声|一同|効果|ＢＧＭ|BGM')
SPOKEN=re.compile(r'^\s*[（(]([^（）()\n]{1,12})[）)]\s*(?=\S)')
def spoken_names(rows):
    # Japanese captions open a cue with the speaker, e.g. （伊角）. Sound notes are left alone.
    found={i:m[1].strip() for i,_,s,_ in rows if len(re.findall('[（(]',s))==1 and (m:=SPOKEN.match(s)) and not SOUND.search(m[1])}
    seen=Counter(found.values())
    return {i:n for i,n in found.items() if seen[n]>1}
def strip_names(rows,who):
    return [(i,t,SPOKEN.sub('',s,1) if i in who else s,d) for i,t,s,d in rows]
def borrow_names(rows,other,who,ms):
    # Speaker names from a second track of the same cut. Ambiguous overlaps are ignored.
    A=bounds(rows,ms);B=bounds(other,ms);out={}
    for (i,_,s,_),(a,b) in zip(rows,A):
        if g.TWO.search(s):continue
        near=[(who.get(o[0]),min(b,y)-max(a,x)) for o,(x,y) in zip(other,B) if min(b,y)-max(a,x)>=.5*min(b-a,y-x)]
        if near and len({n for n,_ in near})==1 and near[0][0]:out[i]=near[0][0]
    return out
def plain_term(ar,terms):
    # A line without Arabic is valid when it has no words, or only words the glossary keeps as they are.
    words=re.findall(r'[^\W\d_]+',ar.lower())
    allowed={w for t in terms for w in re.findall(r'[^\W\d_]+',t[1].lower())}
    return bool(words) and set(words)<=allowed
NEG=re.compile(r"\b(?:never|nobody|nothing|neither|no longer|cannot|not|can't|couldn't|didn't|doesn't|don't|won't|wasn't|weren't|isn't|aren't|haven't|hasn't|wouldn't|shouldn't|mustn't)\b")
ALT=re.compile(r'\b(?:[وف](?:لم|لن|ليس\w*|لا|ما)|ما|لست\w*|لس\w*|غير|قبلما|مستحيل|محال|كلا|بلى|رفض\w*|عجز\w*|أبدا|قط|تجهل\w*|أجهل\w*|يجهل\w*|أكره\w*|إياك\w*|ممنوع|أبى|استحال\w*|تعذر\w*|خال\w*|انس\w*|بلا|مستبعد|سوى|إلا|كلهم)\b')
TRNEG=re.compile(r'\b(?:yok(?:tu|tur|um|sun|uz|sunuz)?|değil\w*|asla|\w{2,}(?:m[ae]d[ıi](?:m|n|k|nız|niz|lar|ler)?|m[ıiuü]yor(?:um|sun|uz|sunuz|lar)?|m[ae]z(?:sin|siniz|ler|lar)?|m[ae]y[ae]c[ae][kğ]\w*))\b')
TRREL=re.compile(r'\b(?:\w{2,}(?:[dt][ıiuü]ys[ae]|[aeıiuü]rs[ae]|[ıiuü]yors[ae])(?:m|n|k|nız|niz|lar|ler)?|çünkü|eğer|yoksa|rağmen|hariç|dışında|olursa|olmasaydı|olmasına rağmen|bu yüzden|diye)\b')
TITLE=re.compile(r'^(?:[\wÇĞİÖŞÜçğıöşü-]+\s+)?(hanım(?:efendi)?|bey(?:efendi)?|abi|abla|amca|teyze|oğlum|kızım|anne|baba)\s*[,!:]',re.I)
PLURAL=re.compile(r'\b(?:أنتم|أنتن|لديكم|عليكم|إليكم|لكم|اذهبوا|انتظروا|تفضلوا|تعالوا|اسمعوا|اجلسوا|توقفوا)\b')
def checks(src,ar,lang,f,en=None):
    if lang=='tr':
        s=fold(src)
        negative=TRNEG.search(s)
        if TRREL.search(s) and not re.search(r'لأن|بسبب|إذا|إن |إلا|عدا|سوى|رغم|بالرغم|مع أن|خارج|كي |لذلك|حتى|غير أن|لكي|لولا|ما عدا|وإلا|قال',ar):f.append('link-tr?')
    else:
        s=en or src.lower().replace('’',"'")
        negative=NEG.search(s) if ('n' in s and ("n't" in s or 'no' in s or 'ne' in s) and '♪' not in s and '?' not in s) else None
        if negative and re.search(r"\b(?:can't|cannot|couldn't)\b",s) and re.search(r'\b(?:مشغول\w*|منشغل\w*|تعذر\w*|أعجز|يعجز|نعجز|تعجز)\b',ar):negative=None
        if negative and (s.startswith(('not only','not just','why not','never mind')) or 'nobody' in s and 'but' in s):negative=None
    if negative and not g.ANEG.search(ar) and not ALT.search(ar) and 'polarity?' not in f:f.append('negation?')
    if src.endswith('?') and '؟' not in ar and '?' not in ar and 'question?' not in f and not re.search(r'(?:, (?:you know|right|okay|see|huh|eh)|you know what|guess what|isn\'t it|tamam mı|değil mi)\?',s):
        if lang=='tr' or re.match(r'^(?:why|who|what|where|which|when|how|is|are|can|could|did|does|do|have|would|will|should|was|were)\b',s):f.append('lost-question?')
    if 'اللعين' in ar and re.search(r'(?:^| )(?:اخرس|اصمت|اذهب|اغرب|انصرف|توقف|تبا|أسرع|انتظر|احذر) (?:اللعين|اللعينة)(?:$|[،.!؟])',ar):f.append('curse-order')
    if 'ة ال' in ar and re.search(r'(?:^|\s)(?!ال)[ء-ي]{2,}ة (?:اللعينة|البائسة|المسكينة|الحمقاء|الملعونة)\b',ar):f.append('agreement?')
def evidence(key,src,ar,state,terms,f):
    tr=state.get('lang')=='tr'
    gender=''
    if tr and (title:=TITLE.search(src)):gender='F' if title[1].lower() in ('hanım','hanımefendi','abla','teyze','kızım','anne') else 'M'
    for name,word,h in terms:
        if h and re.match(r'^'+re.escape(name)+r'\s*[,!:]',src,re.I):gender=h
        if (not h or fold(name)==fold(src)) and not any(sense.term_hit(fold(x),ar) if re.search('[ء-ي]',x) else fold(x) in ar.lower() for x in word.split('/') if x.strip()):f.append('term?')
    if gender and not g.TWO.search(src):
        if (g.MASC if gender=='F' else g.FEM).search(ar):f.append('vocative')
        if tr and re.search(r'\b(?:siz|sizce|sizden|size|sizi|sizin)\b|s[ıiuü]n[ıiuü]z\b',src,re.I) and PLURAL.search(ar):f.append('formal?')
    if key in state.get('oracle',{}):
        import oracle81 as o
        reasons=o.oracle_mismatch(ar,state['oracle'][key],source=src)
        adr=re.match(r'^(?:هل )?أنت (.+)',ar)
        pred=g.PRED.match(adr[1]) if adr else None
        codes=state.get('signals',{}).get(key,'').split(',')
        if reasons or pred and ('AM' if pred[1] else 'AF') in codes:f.append('es-check?')
def tr_voice(src,ar,hint,f):
    if hint in ('M','F') and not g.TWO.search(src) and re.search(r'^(?:ben\s+)?\w{2,}(?:y[ıiuü]m|[ıiuü]m)\b',fold(src)) and re.match(r'^أنا ',ar):
        pred=g.PRED.match(ar)
        if pred and bool(pred[1])!=(hint=='F'):f.append('speaker-check')





