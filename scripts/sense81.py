"""Local surface checks. No automatic semantic substitutions."""
import re,functools
MARKS=re.compile('[\u064b-\u065f\u0670ـ]')
WORD=re.compile(r'[ء-ي]+|[0-9]+')
def forms(s):
    # Keep stems intact. Only remove an article with a plausible remaining stem.
    variants={s}
    if s.startswith('ال') and len(s)>=5:variants.add(s[2:])
    return variants
@functools.lru_cache(1024)
def term_pattern(term):
    tokens=WORD.findall(MARKS.sub('',term))
    if not tokens:return None
    parts=[]
    for j,tok in enumerate(tokens):
        options=set()
        for t in forms(tok):
            options.add(t)
            if len(t)>=3 and not t.isdigit():
                options.add('ال'+t)
                if j==len(tokens)-1:
                    stem=t[:-1]+'ت' if t.endswith('ة') else t
                    options.update(stem+x for x in ('نا','كم','كما','كن','هم','هما','هن','ه','ها','ك','ي'))
                    if t[-1] not in 'ةاىء':options.add(t+'ا')
                if j==0:options.add('لل'+t)
        parts.append((r'[وف]?[بلك]?' if j==0 and not tok.isdigit() else '')+'(?:'+'|'.join(map(re.escape,options))+')')
    return re.compile(r'(?<!\w)'+r'\s+'.join(parts)+r'(?!\w)')
def term_hit(term,ar):
    t=MARKS.sub('',term).strip()
    ar=MARKS.sub('',ar)
    if not re.search('[ء-ي]',t):return t in ar
    if t==ar:return True
    pattern=term_pattern(t)
    return bool(pattern and pattern.search(ar))
# Word-boundary layout. Never change the order, text, tag count or speaker break.
WEAK=set('من إلى عن على في أو بل مع يا أن إن لم لن لا قد ثم حتى دون عند قبل بعد بين هذا هذه الذي التي'.split())
def layout(text,tag,two):
    if text.count('\n')>1:return text
    bare=tag.sub('',text)
    if ('\n' in bare and max(map(len,bare.split('\n')))<=40) or len(bare)<=40:return text
    if two.search(bare) or '\n' in text and re.search(r'(?m)^\s*[-–—♪]',bare):return text
    flat=text.replace('\n',' ')
    if '<' not in flat and '{' not in flat and flat==bare.replace('\n',' '):
        if len(flat)>81:return text
        lo=max(1,len(flat)-41)
        i=flat.find(' ',lo,41)
        if i<0:return text
        best=None
        while i>=0:
            cost=abs(2*i+1-len(flat))+(12 if flat[:i].split()[-1] in WEAK else 0)-(8 if flat[i-1] in '؟!،؛:.' else 0)
            if best is None or cost<best[0]:best=cost,i
            i=flat.find(' ',i+1,41)
        i=best[1]
        return flat[:i]+'\n'+flat[i+1:]
    visible=bare.replace('\n',' ')
    if len(visible)>81:return text
    positions=[];offset=0
    for match in re.finditer(tag.pattern+r'| ',flat,re.I):
        if match[0]!=' ':offset+=len(match[0]);continue
        pos=match.start()-offset
        if max(pos,len(visible)-pos-1)>40:continue
        left=visible[:pos].rstrip()
        if not left:continue
        cost=abs(2*pos+1-len(visible))+(12 if left.split()[-1] in WEAK else 0)-(8 if left[-1] in '؟.!،؛:' else 0)
        positions.append((cost,match.start()))
    if not positions:return text
    _,pos=min(positions)
    return flat[:pos]+'\n'+flat[pos+1:]
# Concrete distinctions across different domains. Require both a modifier and a head.
GROUPS=[
(r'older|elder|younger|eldest|youngest',r'brother|sister|son|daughter|sibling|child',r'كبر|كبرى|كبير|أصغر|صغرى|صغير|سنا|بكر','kin-age'),
(r'step|half|adoptive|biological|foster',r'mother|father|parent|daughter|son|brother|sister',r'زوج|شقيق|رضاع|تبن|بالتبني|حقيقي|بيولوج|كف[لي]|رعا|غير|أخ لأ|أخت لأ','kin-type'),
(r'deputy|assistant|acting|vice|interim',r'president|minister|chief|director|governor|chairman|commander|mayor|manager|sheriff|prosecutor',r'نائب|نائبة|معاون|مساعد|وكيل|نيابة|مؤقت|قائم|إنابة|بالوكالة|بالوكاله|مكلف','office'),
(r'intercept(?:ion)?|defensive|defense|reconnaissance|rescue|relief|escort|supply|medical|transport|reserve|expeditionary|diversionary|training|reinforcement',r'fleet|force|unit|team|mission|convoy|ship|group|squadron|battalion|brigade|division|aircraft|crew|column|vehicle|troop|army|operation|base|camp|corps|plane|vessel|squad|party|helicopter|equipment',None,'unit-role'),
(r'civilian|military|nuclear|classified|confidential|secret|civil|criminal',r'trial|court|courtroom|case|record|document|file|facility|target|weapon|vehicle|ship|aircraft|plane|convoy|building|hospital|population|law|code|operation|project|base|investigation',None,'qualifier'),
(r'left|right|northern|southern|western|eastern',r'flank|side|bank|wing|border|wall|gate|front|entrance|exit|shore|coast|district|sector|arm|leg|eye|hand|lung|kidney|engine|wheel|lane|turn',None,'direction')]
MAP={
'intercept':'اعتراض|اعتراضي|تصدي|صد|تصد|قطع الطريق','interception':'اعتراض|تصد|صد','defensive':'دفاع|حماي','defense':'دفاع|حماي','reconnaissance':'استطلاع|استكشاف|كشف','rescue':'إنقاذ|نجدة|إغاث','relief':'إغاث|نجدة|إمداد|إسناد','escort':'مرافق|حراس|حماي|مواكب','supply':'تموين|مؤون|إمداد|تزويد','medical':'طب|إسعاف|صحي','transport':'نقل|ناقل|شحن','reserve':'احتياط|رديف','expeditionary':'حملة|حملات|استكشاف|تدخل|بعثة|تجريد|مهام|خارج','diversionary':'إلهاء|تشتيت|تضليل|تمويه|خداع|صرف|مشاغل','training':'تدريب|تمرين','reinforcement':'تعزيز|دعم|إسناد|مدد','civilian':'مدني|مدنيو|أهلي|أبرياء','civil':'مدني|أهلي','criminal':'جنائ|إجرام|جزائ','military':'عسكر|حرب|جيش','nuclear':'نوو|ذري','secret':'سري|سرّي|خفي|سرا','classified':'سري|محظور|مصنف','confidential':'سري|خصوص|خاص','left':'يسر|يسار|شمال','right':'يمن|يمين','northern':'شمال','southern':'جنوب','western':'غرب','eastern':'شرق'}
RULES=[(re.compile(r'\b('+mods+r')(?:[ -]|(?<=step)(?=[a-z]))(?:'+heads+r')s?\b'),ar,key) for mods,heads,ar,key in GROUPS]
PREFILTER=re.compile(r'\b(?:'+'|'.join(g[0] for g in GROUPS)+r')(?:[ -]|(?<=step)(?=[a-z]))')
BENEFIT=re.compile(r'\b(?:duty|obligation|responsibility|debt|promise|service|commitment|loyalty) (?:owed )?(?:to|towards?) (?:the |our |your |their )?(citizens|people|patients|employees|children|workers|public|voters|families)\b')
BEN={'citizens':'مواطن|شعب|رعي|أهال','people':'ناس|شعب|قوم|أهال|رعي','patients':'مرض|مريض','employees':'موظف|عامل','children':'أطفال|طفل|أبناء|صغار|أولاد','workers':'عمال|عامل','public':'عام|جمهور|شعب|ناس','voters':'ناخب|مصوت','families':'عائل|أسر'}
TITLE_RX=re.compile(r"\b(?i:(admiral|commander|captain|major|colonel|lieutenant|sergeant|general|commodore|marshal|professor|doctor|senator|governor|president|minister|ambassador|judge|inspector|detective|director|deputy|chief|king|queen|prince|princess|duke|baron))\s+[A-ZÀ-Þ][^\W\d_]{2,}")
TITLE_AR=dict(zip("admiral commander captain major colonel lieutenant sergeant general commodore marshal professor doctor senator governor president minister ambassador judge inspector detective director deputy chief king queen prince princess duke baron".split(),
    "أميرال|ادميرال|أدميرال|لواء|فريق|أمير\\s+البحر قائد|مقدم|آمر|عقيد|رائد نقيب|ربان|قبطان|كابتن|قائد|عقيد رائد عقيد ملازم رقيب|عريف جنرال|لواء|فريق عميد|كومودور مارشال|مشير أستاذ|بروفيسور|دكتور دكتور|طبيب سيناتور|شيوخ|نائب حاكم|محافظ|والي رئيس وزير سفير قاض|حضرة مفتش|محقق محقق|مفتش مدير|مخرج نائب|وكيل رئيس|قائد|زعيم ملك ملكة أمير أميرة دوق بارون".split()))
assert len(TITLE_AR)==29
def details(en,ar):
    if PREFILTER.search(en):
        for rx,base,key in RULES:
            for match in rx.finditer(en):
                pattern=base or MAP[match[1]]
                if key=='kin-age':
                    pattern='صغر|صغرى|صغير|أحدث سنا' if match[1].startswith('young') else 'كبر|كبرى|كبير|بكر|أسن'
                if key=='direction' and match[0] in ('right hand','left hand') and 'hand man' in en:continue
                if not re.search(pattern,ar):yield key,pattern
    if m:=BENEFIT.search(en):
        pat=BEN[m[1]]
        if not re.search(pat,ar):yield 'beneficiary',pat
STARTS=frozenset(re.findall(r'[a-z]+', ' '.join(x[0] for x in GROUPS)) + ['interception','duty','obligation','responsibility','debt','promise','service','commitment','loyalty','stepsister','stepbrother','stepmother','stepfather'])
def check(src,ar):
    if ' ' in src and not src[1:].islower():
        for match in TITLE_RX.finditer(src):
            if match[0].split()[-1].lower() in {"general","admiral","colonel","commander","minister","president","captain","inspector","chief","director","marshal","major","doctor","sergeant"}:continue
            p=TITLE_AR[match[1].lower()]
            if not re.search(p,ar):yield 'rank',p
    en=src.lower()
    if not STARTS.isdisjoint(en.replace('-',' ').lstrip('«"“ ').split()):yield from details(en,ar)
def protect(rows,targets,cuts,issues,hints,labels):
    for j,(src,ar) in enumerate(targets):
        if not ar or len(src)<8:continue
        for reason,pattern in check(src,ar):
            # Handle translated fragments split along a continuous utterance.
            for k in (j-1,j+1):
                if not 0<=k<len(rows):continue
                lo=min(j,k);hi=lo+1
                if hi in cuts or rows[hi][0]!=rows[lo][0]+1 or str(rows[hi][0]) in labels:continue
                if targets[lo][0].endswith(('.','!','?','…')) or targets[hi][0].startswith(('-','–','—')):continue
                x,y=(hints.get(str(rows[t][0])) for t in (lo,hi))
                if x and y and x!=y:continue
                if re.search(pattern,targets[k][1]):break
            else:
                f=issues.setdefault(rows[j][0],[])
                if reason+'?' not in f:f.append(reason+'?')


