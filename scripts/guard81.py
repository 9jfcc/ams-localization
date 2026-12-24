"""Sparse checks for SRT translations. No model, dictionary download or rewrites."""
import re, hashlib
from collections import defaultdict
LATIN=re.compile(r"[^\W_]+")
ARKEY=re.compile('[^ء-ي0-9]+')
TWO=re.compile(r'^\s*[-–—]\s*\S.*?(?:\n|\s)[-–—]\s*\S',re.S)
Q=re.compile(r'[؟?][\s»"”’!]*$')
END=re.compile(r'[.!?؟…]["»’”\s]*$')
NEG=re.compile(r"\b(?:not|no|never|cannot|\w+n't|nobody|nothing)\b")
ANEG=re.compile(r'\b(?:و?لا|ل[من]|ليس\w*|ما|غير|دون|ألا|ألم|لن|أليس\w*|ولا|بلا|فلا)\b')
MISSING=re.compile(r'\b(?:because|unless|provided that|even if|instead of|in order to|so that(?!\x27s\b)|in case|as long as|only if)\b')
EXCEPTION=re.compile(r'\b(?:except(?: for)?|apart from|other than|excluding)\b')
EX_AR=re.compile(r'(?:سوى|سوا|إلا|عدا|باستثناء|باستثنائ|غير|خلا|دون|لولا|حاشا)')
CAUSE=re.compile(r'(?:لأن|لذلك|لهذا|لذا|إذ |بفضل|بغية|لغاية|كي|حتى|بسبب|لئلا|إذا|إلا|غير|لولا|على أن|بدل|عوض|ما دام|طالما|شرط|تحسب|رغم|إن |خشي|ل[يتنأ])')
ROLE=re.compile(r"\b(mr|mrs|miss|ms|sister|brother|daughter|son|wife|husband|aunt|uncle|queen|king|prince|princess|lady|lord)\b[.,]?\s+([A-Z][a-zA-Z'-]{1,30})\b",re.I)
CALL=re.compile(r"^(?:Hey,\s*)?([A-Z][a-zA-Z'-]{1,30})[,!:]\s*(?:please[, ]*)?(?:[A-Za-z]+)")
F_ROLES=frozenset('mrs miss ms sister daughter wife aunt queen princess lady'.split())
def names(targets,rows,issues):
    facts=defaultdict(set)
    for s,_ in targets:
        if s[1:].islower():continue
        for m in ROLE.finditer(s):
            if m[2][0].isupper():
                facts[m[2]].add(m[1].lower() in F_ROLES)
    if not facts:return
    for (s,ar),row in zip(targets,rows):
        if ',' not in s and '!' not in s and ':' not in s:continue
        match=CALL.match(s)
        if not match or len(facts.get(match[1],()))!=1 or TWO.search(ar):continue
        mismatch=MASC if True in facts[match[1]] else FEM
        if mismatch.search(ar):
            issues.setdefault(row[0],[]).append('name-gender')
HUMAN=re.compile(r'^(?:هؤلاء|كان (?:هناك|هنا)|ثمة|وصل|حضر|بقي|يوجد|جاء|عاد|ظهر|وقف|جلس|رحل)\s+(?:رجال|أشخاص|عمال|طلاب|مسافرون|أطباء|لاعبون|متهمون|جنود|أطفال|مواطنون|أفراد|ركاب|أعضاء|موظفون|ضباط|شهود|أولاد|مشتبهون|زوار|رجال شرطة)\s+(?:آخر|جديد|متأخر|غائب|مفقود|متعب|مصاب|مسرع|مسلح|مجهول|محتجز|ناجح|قادم|عائد|مستعد)ين\b')
MASC=re.compile(r'\b(?:انتظر|اسمع|اذهب|توقف|احذر|استمع|تفضل|انظر|تعال|أسرع|استيقظ|استعد|استدر|انتبه|اجلس|اهدأ|عد|اركض|انهض|اصبر|اهرب|اصمت|استمر)\b')
FEM=re.compile(MASC.pattern[:-2]+r'ي\b')
V_M=re.compile(r"(?:^|,\s*)(?:sir|mister|dad|daddy|papa|father|brother|son|gentleman|mr\.? \w+)\s*[,!?.]")
V_F=re.compile(r"(?:^|,\s*)(?:madam|ma'am|mom|mommy|mum|mother|sister|daughter|lady|(?:mrs|miss|ms)\.? \w+)\s*[,!?.]")
LINK=re.compile(r'^(?:and|or|but|to|if|who|which|that|how|where|because|when|with|for|of|from|the|a|an)\b')
# Require an explicit aligned possession, never infer an owner from a bare suffix alone.
NOUN={}
for keys,forms in [
 ('name names','اسم أسمائ أسماء'),('life lives','حيات أعمار'),('heart hearts','قلب قلوب'),
 ('family relatives','عائلت أسرت أقارب'),('home house','بيت منزل دار'),('money cash','مال أموال نقود'),
 ('hand hands','يد يدي أيدي'),('eyes eye','عين عيني عيون'),('voice','صوت'),('car vehicle','سيارت مركبت'),
 ('phone','هاتف جوال'),('job work','عمل وظيفت'),('son child','ابن ولد طفل'),('daughter','ابنت بنت'),
 ('mother mom','أم والدت'),('father dad','أب والد أبا أبي أبو'),('wife','زوجت'),('husband','زوج'),
 ('brother','أخ أخا أخي أخو'),('sister','أخت شقيقت'),('friend','صديق صديقت'),('head','رأس'),
 ('room','غرفت'),('key keys','مفتاح مفاتيح'),('bag','حقيبت'),('dog','كلب'),('book','كتاب'),
 ('passport','جواز'),('address','عنوان'),('letter message','رسالت'),('boss','مدير رئيس'),
 ('choice decision','قرار اختيار'),('fault mistake','خطأ خطئ غلطت ذنب'),('secret','سر'),('future','مستقبل')]:
    match=re.compile(r'\b[وف]?[بلك]?(?:'+'|'.join(forms.split())+r')(?:ه|ها|هما|هم|هن)\b')
    for key in keys.split():NOUN[key]=match
OWN=re.compile(r'\byour\s+(\w+)')
OTHER=re.compile(r"\b(?:his|hers?|its|their|my|our|whose|yours|him|them)\b|'s\s+(?!your\b)\w|[“”\"\n]")
def ownership(en,ar,found):
    if en.count('your ')!=1 or OTHER.search(en) or TWO.search(en) or TWO.search(ar):return
    m=OWN.search(en)
    if not m or not (rx:=NOUN.get(m[1])) or not rx.search(ar):return
    if re.search(r'\b(?:لديك|لك|ملكك|خاصتك|الخاصة بك|الخاص بك)\b',ar):return
    found.append('owner')
SELF=re.compile(r"^(?:well, |oh, )?i(?: am|['’]m) (?:so |really |very )?(?:ready|sorry|sure|happy|alone|afraid|scared|tired|hungry|busy|late|guilty|innocent|married|sick|proud|lost|wrong|glad|worried|excited|angry|upset|exhausted)\b",re.I)
PRED=re.compile(r'^(?:أنا\s+)?(?:آسف|مستعد|جاهز|واثق|متأكد|سعيد|خائف|متعب|جائع|مشغول|متأخر|مذنب|بريء|بريئ|متزوج|مريض|فخور|تائه|وحيد|مخطئ|قلق|مسرور|غاضب|متحمس|منزعج|منهك)(ة?)\b')
def speaker(src,ar,hint,found):
    # A cue can have multiple speakers. Do not transfer a single vote across turns.
    if hint not in ('M','F') or not SELF.match(src) or TWO.search(src) or TWO.search(ar):return
    m=PRED.match(ar)
    if m and bool(m[1])!=(hint=='F'):found.append('speaker-check')

# Only request review for paired signals. Never synthesize a translation.
MARKER=re.compile(r'\b(?:سوف سوف|من من ال\w+|يجب أن تقوم ب\w+|كنت قد قمت ب\w+|قم بعمل \w+|جدا للغاية|للغاية جدا|للغاية كثيرا|مرة أخرى مجددا|مجددا مرة أخرى|تماما بالكامل|فقط لا غير فقط|معا جدا|أبدا إطلاقا|أكثر أفضل|أكثر أسوأ)\b')
# Detect mismatched predicate frames rather than looking up whole source phrases.
PERSON=re.compile(r"\b(?:i'm|you're|we're|they're|he's|she's|(?:you|they|we|he|she|i) (?:are|is|am|were|was))\s+(?:\w+\s+){0,2}(?:full|made|out|short|sick|tired) of\b")
CONTAINER=re.compile(r'\b(?:مليء|مليئة|مملوء\w*|مصنوع\w*) (?:ب|من )\w+')
INSULT=re.compile(r'\b(?:bullshit|crap|shit|rubbish|nonsense|garbage|hot air|lies|baloney|bologna|trash)\b')
LIGHT=re.compile(r'\b(?:put|puts|putting|place|placed|keep|kept|leave|left) (?:me|you|us|them|him|her) (?:on|in|at|under)\s+\w+')
OBJECT=re.compile(r'\b(?:تضع|ضع|وضع|يضع|اترك|ترك|تترك|أبق|أبقى)\w* (?:على|في|عند|تحت) ال\w+')
CURSE=re.compile(r'\b(?:fuck\w*|goddamn|damn|bloody|hell)\b')
INSERT=re.compile(r'\b[ء-ي]{3,}(?:ني|نا|وا|ه|ها|هم) اللعنة (?:في|من|إلى|عن|على|ل|ب|هنا|هناك)')
REDUNDANT=re.compile(r'\b(?:أحمق غبي|غبي أحمق|كاذب كذاب|خائف مذعور|ارجع للخلف مجددا|اصعد إلى الأعلى|اهبط إلى الأسفل|تقدم إلى الأمام)\b')
DETAIL=re.compile(r'\b(?:(?:teenage|adolescent|underage|elderly|pregnant|armed|unarmed|missing|injured|former|exiled|disabled|deaf|blind|identical|adopted|only) (?:\w+ )?(?:boys?|girls?|men|women|man|woman|kids?|children|child|passengers?|soldiers?|officers?|suspects?|drivers?|pilots?|witnesses?|patients?|brothers?|sisters?|sons?|daughters?|twins?|guards?|workers?|prisoners?))\b')
QUALIFIERS={
 'teenage':'مراهق|يافع|فتية|قاصر|صغير', 'adolescent':'مراهق|يافع|صغير','underage':'قاصر|دون السن|صغير',
 'elderly':'مسن|عجوز|عجائز|كبير|كهول|طاعن','pregnant':'حامل|حوامل|حبلى','armed':'مسلح|سلاح|أسلحة','unarmed':'أعزل|عزل|دون سلاح|بلا سلاح|غير مسلح|عزلاء',
 'missing':'مفقود|مختف|اختف|غائب|فقد','injured':'جريح|مصاب|جرحى|أصيب','former':'سابق|قديم|سالف',
 'exiled':'منفي|نفي|منفى','disabled':'إعاقة|معاق|عاجز','deaf':'أصم|صم|سمع','blind':'أعمى|عمياء|عميان|كفيف|بصر|مكفوف',
 'identical':'تطابق|متطابق|متماثل|شبيه','adopted':'تبن','only':'وحيد|فقط|إلا|سوى|وحد'}
QUALIFIERS={k:re.compile(v) for k,v in QUALIFIERS.items()}
STYLE=re.compile(MARKER.pattern+'|'+REDUNDANT.pattern)
TAGQ=re.compile(r",\s*(?:do|did|does|is|are|will|can|could|have|has|would|was|were) (?:i|you|he|she|it|we|they)\s*\?$",re.I)
TRAIL_CURSE=re.compile(r'[ء-ي]\s+اللعنة[.!؟…]*$')
ABSTRACT=re.compile(r'\b(?:clueless|useless|hopeless|worthless|incompetent|idiot|stupid|fool|foolish)\b')
RESIDUE=re.compile(r'(?:لا (?:تفقه|تفهم|تجيد|تحسن)|عاجز|أخرق|غبي|فاشل).{0,44}(?:بكلتا|بكلا|بكلتا? يدي|بيديك|بقدميك|بأسنانك|برأسك)')
def phrasing(en,ar,found):
    if len(ar)>7:
        if ' ' in ar and STYLE.search(ar):
            if MARKER.search(ar):found.append('order?')
            if REDUNDANT.search(ar) and len(en.split())<=5:found.append('redundancy?')
        if 'اللعنة' in ar and CURSE.search(en) and not IS_CURSE.search(en) and not re.search(r'(?:ما|من|أي) هذه اللعنة[؟!]*$',ar) and (INSERT.search(ar) or TRAIL_CURSE.search(ar)):found.append('curse-order')
        if ('with ' in en or 'using ' in en) and RESIDUE.search(ar) and (ABSTRACT.search(en) or CURSE.search(en) or 'ass' in en.split()):found.append('image?')
        if ' of ' in en and PERSON.search(en) and INSULT.search(en) and CONTAINER.search(ar):found.append('calque')
        elif (' على ال' in ar or ' في ال' in ar or ' عند ال' in ar or ' تحت ال' in ar) and LIGHT.search(en) and OBJECT.search(ar) and re.search(r'\b(?:hold|standby|notice|pause|risk|alert|ease|rest|doubt|charge|control)\b',en):found.append('frame?')
    if len(en)>8 and ' ' in en and (m:=DETAIL.search(en)) and not QUALIFIERS[m[0].split()[0]].search(ar):found.append('detail?')

# Negative declarative questions express surprise more often than inverted negatives.
DECL=re.compile(r"\b(?:you|he|she|they|we) (?:don['’]t|didn['’]t|won['’]t|can['’]t|wouldn['’]t|aren['’]t|isn['’]t|haven['’]t|hasn['’]t|never|do not|did not|will not|cannot)\s",re.I)
EXPECT=re.compile(r'(?:^|[.،!?؟!]\s*)(?:أليس|ألست|أما |ألم |ألا )')
CONTRA=re.compile(r"^(?:no[,.! ]|of course not|absolutely not|never\b|i (?:didn['’]t|don['’]t|wouldn['’]t|never))",re.I)
PLAIN_NEG=re.compile(r'(?:^|[.،!?؟!]\s*)لا\s+[تنيأ]\w+')
FOCUS=re.compile(r'\b(?:seriously|honestly|really|actually|possibly|truly|damn|fucking|hell)\b',re.I)
COMMAND_START=re.compile(r'^(?:please |now |and )?(?:go|wait|run|look|come|stop|hurry|stay|listen|sit|stand|turn|watch|move|wake|hold)\b',re.I)
def exchange(prev,cur,nxt,add,j):
    src,ar=cur
    if '?' in src and (EXPECT.search(ar) or (PLAIN_NEG.search(ar) and FOCUS.search(src))) and DECL.search(src) and not TAGQ.search(src) and not TWO.search(src):
        add(j,'stance-reply?' if nxt and CONTRA.match(nxt[0]) else 'stance?')
    if prev and ar and len(src)<80 and COMMAND_START.match(src) and not TWO.search(src):
        # No automatic speaker propagation. Only adjacent imperatives after a direct address.
        s,t=prev
        if not t or TWO.search(s) or not (MASC.search(ar) or FEM.search(ar)):return
        if (V_F.search(s.lower()) and FEM.search(t) and MASC.search(ar)) or (V_M.search(s.lower()) and MASC.search(t) and FEM.search(ar)):
            add(j,'address-chain?')


IMPERATIVE=re.compile(MASC.pattern[:-2]+r'ي?\b')
def local(en,ar,found):
    if "your " in en:ownership(en,ar,found)
    if HUMAN.search(ar):found.append('case')
    if en and not en.startswith(('-', '–','—')) and IMPERATIVE.search(ar):
        if MASC.search(ar):
            if V_F.search(en):found.append('gender')
            elif FEM.search(ar):found.append('agreement')
        elif FEM.search(ar) and V_M.search(en):found.append('gender')
    if 'you' in en and not en.startswith(('there you go','here you go')) and 'ه' in ar and not re.search(r'\b(?:her|him|his|she|he|them|their|they|it)\b',en):
        if 'أين هو' not in ar and 'أين هي' not in ar and re.search(r'\b(?:هو|هي|هم|هن|هما)\b',ar) and not re.search(r'ك\b|كم\b|أنت',ar):found.append('person?')
    if len(en)>26 and len(ar)*2<len(en):
        if NEG.search(en) and not ANEG.search(ar):found.append('polarity?')
        if (MISSING.search(en) and not CAUSE.search(ar)) or (EXCEPTION.search(en) and not EX_AR.search(ar)):found.append('relation?')
    if en.endswith(('-', '—')) and CUT.search(en) and not ar.endswith(('...', '…','-','–','—')):found.append('cutoff?')
    if en.endswith('?') and ar.endswith('!'):found.append('question?')
    if ('-' in en or '–' in en or '—' in en or '-' in ar) and bool(TWO.search(en))!=bool(TWO.search(ar)):
        if not implicit_exchange(en,ar):found.append('turns?')
# A duplicated completion needs both broken segmentation and lexical evidence.
CONTENT=re.compile('[ء-ي]{4,}')
COMMON=set('الذي التي الذين هذا هذه ذلك ولكن كانت هناك ماذا لماذا عندما أليس نحن أنتم أنتِ'.split())
def echo(left,right,prev,src):
    if TWO.search(left) or TWO.search(right) or len(right)>len(left):return False
    if (set(LATIN.findall(prev.lower())) & set(LATIN.findall(src.lower()))) - {'a','an','the','to','of','and','is','that','it','in'}:return False
    terms=set(CONTENT.findall(right))-COMMON
    shared=terms.intersection(CONTENT.findall(left))
    return len(shared)>=2 or (bool(shared) and terms==shared and len(right)<=24 and Q.search(left) and Q.search(right))

# The first-person answer can identify a listener only tentatively.
ASK=re.compile(r"^(?:are|were) you (?:still |really |already |very )?(?:sure|ready|happy|alone|afraid|scared|tired|hungry|busy|late|guilty|innocent|married|sick|proud|lost|wrong|glad|worried|excited|angry|upset|exhausted)\s*\?$",re.I)
ANSWER=re.compile(r"^(?:(?:yes|no|yeah|actually)[, ]+)?i(?: am\b|['’]m\b| was\b)",re.I)
def reply(prev,cur,hint):
    s,ar=prev
    if TWO.search(cur[1]) or not ASK.fullmatch(s) or not ANSWER.match(cur[0]) or TWO.search(cur[0]) or TWO.search(ar) or not Q.search(ar):return False
    pred=PRED.match(re.sub(r'^(?:هل أنت |هل |أنت |أأنت )','',ar))
    return bool(pred and bool(pred[1])!=(hint=='F'))

# Preserve the break in interrupted dialogue. Trailing pauses alone aren't sufficient.
CUT=re.compile(r"[^\W\d_](?:—|--|-)$")



HEAD=re.compile('[ء-ي0-9]')
def drift(rows,targets,issues,size=160,cuts=()):
    """A window is suggested for inspection, not a request to translate it again."""
    key=[];words=[];signals=[];strong={};early=False
    def add(j,reason):
        f=issues.setdefault(rows[j][0],[])
        if reason not in f:f.append(reason)
    for j,(src,ar) in enumerate(targets):
        if j in cuts:early=False
        key.append(ar)
        words.append(src)
        sig=0
        if not ar:signals.append(0);early=False;continue
        if ('?' in src and ('أ' in ar or 'لا ' in ar) and DECL.search(src)) or (j and ',' in targets[j-1][0] and COMMAND_START.match(src) and IMPERATIVE.search(ar)):
            def nearby(k):
                if k<0 or k>=len(rows):return None
                def tick(x):
                    a,b,c,d=map(int,re.split('[:,.]',x))
                    return ((a*60+b)*60+c)*1000+d
                first,last=rows[min(k,j)][1],rows[max(k,j)][1]
                gap=tick(last.split('-->')[0].strip())-tick(first.split('-->')[1].strip().split()[0])
                return targets[k] if 0<=gap<=1800 else None
            isq='?' in src
            exchange(nearby(j-1) if not isq else None,(src,ar),nearby(j+1) if isq and DECL.search(src) else None,add,j)
        if ('?' in src or '؟' in ar or '?' in ar) and bool(Q.search(src))!=bool(Q.search(ar)):sig+=2
        src_end=src[-1:] in '.!?؟…' or bool(END.search(src))
        ar_end=ar[-1:] in '.!?؟…' or bool(END.search(ar))
        if src_end!=ar_end:sig+=1
        if 'turns?' in issues.get(rows[j][0],[]):sig+=2
        if early and (src[:1].islower() or LINK.search(src.lower())):
            add(j-1,'early-end?');sig+=1
            if echo(targets[j-1][1],ar,targets[j-1][0],src):
                add(j-1,'split-echo');strong[j-1]=(j-1,j)
        if j and j not in cuts and signals[-1]>=2 and sig>=2 and Q.search(ar) and Q.search(targets[j-1][0]):
            add(j,'question-offset?')
        early=ar_end and not src_end and not (src.endswith(('-', '—')) and ar.endswith(('…','...')))
        signals.append(sig)
    for j,(src,ar) in enumerate(targets):
        if not ar:continue
        if j and j%size==0 and any(signals[j-1:j+1]):
            add(j,'boundary?')
        if j and j not in cuts and len(ar)>=7 and key[j-1] and (h:=HEAD.search(ar)) and (prev:=HEAD.search(key[j-1])) and h[0]==prev[0] and len(norm:=ARKEY.sub('',ar))>=7 and norm==ARKEY.sub('',key[j-1]):
            a,b=set(LATIN.findall(words[j-1].lower())),set(LATIN.findall(words[j].lower()))
            if a and b and len(a|b)>=4 and len(a&b)*2<len(a|b):
                left=max(0,j-10)
                for k in range(j-1,left-1,-1):
                    if k+1 in cuts or not key[k]:left=k+1;break
                hits=[k for k in range(left,j) if signals[k]>=2 or 'early-end?' in issues.get(rows[k][0],[])]
                lo=hits[0] if hits else max(left,j-1)
                add(j,'repeated-target')
                strong[j]=(lo,j)
        if j+1<len(rows) and j+1 not in cuts and signals[j]>=2 and signals[j+1]>=2 and 'turns?' in issues.get(rows[j][0],[]) and 'turns?' in issues.get(rows[j+1][0],[]):
            add(j,'turn-shift');strong[j]=(j if j in cuts else max(0,j-1),j+1)
    return strong
BLOCK={'rank?','kin-age?','kin-type?','office?','direction?','unit-role?','qualifier?','beneficiary?','vocative','turn-labels','address-check','image?','frame?','stance?','stance-reply?','redundancy?','order?','calque','curse-order','owner','speaker-check','literal?','dual','plural','grammar','case','gender','agreement','spelling','name-gender'}
def review(rows,targets,issues,size=160,cuts=(),generic=False):
    if not generic:names(targets,rows,issues)
    windows={} if generic else drift(rows,targets,issues,size,cuts)
    asks={}
    if not issues:return asks
    # Only group lower-confidence suspects with an already required retry.
    group=bool(windows) or any(not BLOCK.isdisjoint(f) for f in issues.values())
    secondary={'detail?','relation?','address-chain?','listener?','cutoff?','early-end?','polarity?'}
    secondary.update({'filler?','continuity?','es-check?','term?','negation?','agreement?'})
    for j,(i,ts,src,duration) in enumerate(rows):
        f=issues.get(i)
        if not f:continue
        if j not in windows and BLOCK.isdisjoint(f):
            if not group or secondary.isdisjoint(f):continue
        lo,hi=windows.get(j,(j,j))
        left=lo if lo in cuts else max(0,lo-1);right=hi+1 if hi+1 in cuts else hi+2
        raw=repr((rows[left:right],targets[left:right],f)).encode('utf8')
        token=str(i)+'@'+hashlib.sha256(raw).hexdigest()[:10]
        def loc(k):return '%03d:%d'%(1+k//size,1+k%size)
        span=loc(lo) if lo==hi else loc(lo)+'-'+loc(hi)
        asks[token]=span+' '+','.join(f)
    return asks

FIGURATIVE=re.compile(r"\b(?:bet|wager|stake|bust|work|drag|haul|kick|save|cover|move|get|kiss|hand|chew|freeze|laugh|scare|beat|whip|tear|rip)\w*\s+(?:(?:my|his|our|her|your|their|the|a|that|some|sweet|sorry|lazy|damn|own|precious|little|big|pretty|fucking|fat|royal|stupid|off|on|back|out|of)\s+){0,5}(?:asses|ass|butts?|necks?|skins?)\b")
BODY_LITERAL=re.compile('مؤخر(?:ة|ت)|رقب(?:ة|ت)|جلد')
ADDRESS=re.compile(r'(?:^|[،؟! ]+)(?:أتعلم|أتدري|أتعرف|تعلم|تدري|تعرف)(ين)?[؟،! ]')
DIRECT=re.compile(r"^(?:hey[, ]+|well[, ]+)?(?:you know what|do you know|you know,|you see,|do you see|can you|will you|would you|could you)",re.I)
def listeners(rows,targets,hints,issues,ms):
    # Review only. Require a short exchange with distinct, corroborated turns.
    if not hints:return
    for j,(en,ar) in enumerate(targets):
        if not j or not DIRECT.match(en) or not (m:=ADDRESS.search(ar)):continue
        mine=hints.get(str(rows[j][0]))
        if mine not in ('M','F') or TWO.search(en) or TWO.search(ar):continue
        for k in (j-1,j-2):
            if k<0 or TWO.search(targets[k][0]) or not targets[k][1]:break
            prev=hints.get(str(rows[k][0]))
            if not prev and k==j-1 and len(targets[k][0])<=10:continue
            if prev in ('M','F') and prev!=mine and bool(m[1])!=(prev=='F'):
                gap=ms(rows[j][1].split()[0])-ms(rows[k][1].split('-->')[1].strip().split()[0])
                if 0<=gap<=2800:issues.setdefault(rows[j][0],[]).append('address-check')
            break

# Pattern pairs need both source and target evidence. Never rewrite a speaker or an idiom.
BET=re.compile(r"\b(?:you (?:can |could |may |better )?bet (?:yours? |yourself )?(?:(?:\w+ ){0,3}(?:life|boots|bottom dollar|house|neck|last penny|ass|hide|skin|shirt|money)\b|on it\b)|you bet[!.]?$|i(?:'d| would) (?:bet|stake) my (?:life|last dollar|neck)\b)")
WAGER=re.compile(r'\b(?:أ?تراهن|تراهنين|نراهن|يراهن|راهن|راهني|رهانك|تقامر|تجازف|تخاطر)\b')
STAKE=re.compile(r'\b(?:odds|wagers?|stakes?|races?|horses?|poker|casinos?|bookie|gambl\w*|dollars? on|betting|on (?:red|black))\b')
INTRUSION=re.compile(r'(?:\b(?:أريد|يريد|تريد|نريد|سوف|قد|لن|لم|إنني|كان|كانت|أظن|علي|يجب|يمكن|أفضل|نفضل|أتمنى|بإمكاني|ينبغي|أحتاج|أن|في|من|إلى|على|عن|لا|هو|هي|أنت|نحن|كل|هذا|هذه|تلك|ذلك|يا|أي|أيها|أيتها)\s+اللعنة\b|\b[ء-ي]{2,}\s+اللعنة\s+(?:أن|حتى|كي|التي|الذي|الذين|على|إلى|في|من|بأن|لن|لم|هو|هي|منذ|أكثر|هنا|هناك|يا)\b)')
IS_CURSE=re.compile(r'\b(?:curs(?:e|es|ed)|hex|spell|jinx|damnation)\b')
CUT_AR=re.compile(r'(?:^|[ ،])(?:ال|أل|الـ|لل|بال|كال|وال|فال|هل س|أأ|سـ|أستـ)(?:…|\.{2,})(?:[؟!.، ]|$)')
TAG_BREAK=re.compile(r"(?:,| )\s*(?:weren't|isn't|don't|did|does|do|would|could|can|will|was|have|are|is|had|has|didn't|won't|wouldn't|haven't)(?:\s+\w+)?\s*[-—]{1,3}\s*\?(?=\s|$)",re.I)
ELLIPSIS_AR=re.compile(r'(?:^|\s)(?:أل|أ|هل س|ال|لـ|ألمـ|لمـ)(?:…|\.\.\.)\s*؟(?=\s|$)')
def intent(en,ar,found):
    if 'اللعنة' in ar and CURSE.search(en) and not IS_CURSE.search(en):
        if INTRUSION.search(ar) and 'curse-order' not in found:found.append('curse-order')
    if ('hand' in en or 'leg' in en or 'mind' in en or 'eye' in en or 'breath' in en or 'head' in en) and PARTIAL.search(en) and IMAGERY.search(ar) and ABSTRACTED.search(ar):
        found.append('idiom-residue')
    if ('bet' in en or 'stake' in en) and BET.search(en) and WAGER.search(ar) and not STAKE.search(en):
        found.append('idiom-residue')
    if ('…' in ar or '..' in ar) and CUT_AR.search(ar) and ('--' in en or '—' in en or '...' in en):
        found.append('broken-fragment')

# Validate a repair against the original source and the rejected draft.
LEXEME=re.compile(r'[ء-ي]+')
NUMBER=re.compile(r'\d+(?:[.,]\d+)?')
DANGER=re.compile(r'\b(?:اللعنة|تبا|الملعون|اللعين|لعين|لعينة|اللعينة|اللعينين|اللعناء)\b')
NEGWORD=re.compile(r'\b(?:لا|لن|لم|ليس|ليست|لست|لسنا|أبدا|غير|بلا|ممنوع|مستحيل|محال|إياك|كلا)\b')
STRICT_NEG=re.compile(r"\b(?:never|cannot|can't|mustn't|don't|didn't|won't|isn't|aren't|not|no longer)\b")
def repair(en,old,new,found):
    if old==new:return
    if DANGER.search(new) and CURSE.search(en) and DANGER.search(old) and not IS_CURSE.search(en):
        if LEXEME.findall(old)!=LEXEME.findall(new) and sorted(LEXEME.findall(old))==sorted(LEXEME.findall(new)) and 'curse-order' not in found and not re.search(r'(?:^|[،!.؟] )(?:تبا|اللعنة)[،!.؟]',new):
            found.append('moved-curse')
    if STRICT_NEG.search(en) and '?' not in en and NEGWORD.search(old) and not NEGWORD.search(new):found.append('patch-negation')
    if any(c.isdigit() for c in en) and (set(NUMBER.findall(en)) & set(NUMBER.findall(old))) - set(NUMBER.findall(new)):found.append('patch-number')
    if MISSING.search(en) and CAUSE.search(old) and not CAUSE.search(new) and len(new)<len(old)*.75:found.append('patch-link')
    if len(old)>=20 and len(new)*4<len(old) and len(en)>28:found.append('patch-loss?')

# No gender propagation across a question, a new turn, a missing cue or a conflicting vote.
FOLLOW=re.compile(r"^(?:and |but |because |so |that |which |who |to |with |when |while |for |if |i['’]m |i am |[a-z])")
def continuity(rows,hints,labels,ms):
    inferred={}
    if not hints:return inferred
    for j in range(1,len(rows)):
        i,ts,s,_=rows[j];key=str(i)
        if key in hints or hints.get(str(rows[j-1][0])) not in ('M','F') or NOTE_CHAR.search(s) or s.startswith(('-', '–','—','"')):continue
        z,t,p,_=rows[j-1];prev=str(z);h=hints.get(prev)
        if h not in ('M','F') or i!=z+1 or p.rstrip().endswith(('?', '!', '…','—')) or TWO.search(p) or NOTE_CHAR.search(p):continue
        same=labels.get(key) and labels.get(key)==labels.get(prev) and '|' not in labels[key] and labels[key] not in {'MAN','WOMAN','VOICE','BOY','GIRL','SPEAKER','CHILD','GUARD','OFFICER','CROWD'}
        if not same and (key in labels or not p.rstrip().endswith((',', ';')) or not FOLLOW.match(s)):continue
        if not 0<=ms(ts.split()[0])-ms(t.split('-->')[1].strip().split()[0])<=650:continue
        if not same:
            if j+1>=len(rows):continue
            n,nt,ns,_=rows[j+1]
            if n!=i+1 or hints.get(str(n))!=h or not s.rstrip().endswith((',', ';')) or not FOLLOW.match(ns) or TWO.search(ns) or str(n) in labels:continue
            if not 0<=ms(nt.split()[0])-ms(ts.split('-->')[1].strip().split()[0])<=650:continue
        inferred[key]=h
    return inferred
NOTE_CHAR=re.compile('[♪♫♬♩🎵🎶]')
BLOCK.update({'moved-curse','idiom-residue','broken-fragment','patch-negation','patch-number','patch-link','patch-loss?'})


PARTIAL=re.compile(r"\b(?:costs? (?:me |you )?an arm and a leg|lend (?:me|him|her|us|them) a hand|lost (?:my|his|your|her) head|lose (?:my|his|your|her) head|hold (?:my|his|your|her) breath|pull\w* (?:my|his|your|her) leg|keep an eye on|blow\w* (?:my|his|your|her) mind)\b")
IMAGERY=re.compile(r'\b(?:يد[يكه]?|بيدك|ذراع\w*|ساق\w*|بعين\w*|نفاس\w*|أنفاس\w*|رأس\w*|عقل\w*)\b')
ABSTRACTED=re.compile(r'(?:ساعد|مساعد|غالي|باهظ|مكلف|انتظر|راقب|أذهل|مذهل|مازح|مزح|أعصاب|صواب)')

FILLER=re.compile(r'(?:[,!?.]\s*you know(?:[?.!,]|$)|^you know,\s)',re.I)
ACTUAL=re.compile(r'\b(?:as you know|already|well aware|aware of|do you know|what you know|you know (?:what|that|how|where|when|why|who|if))\b',re.I)
SUFFIX=re.compile(r'،\s*كما (?:تعلم|تعلمين|تعلمون)\s*([.؟!]?)$')
def tighten(src,text):
    # Only a trailing discourse tag, never a question about knowledge or quoted speech.
    if any(c in text for c in '<>{}«»"♪♫') or TWO.search(src) or TWO.search(text) or ACTUAL.search(src):return text
    if not re.search(r',\s*you know[.!]?\s*$',src,re.I):return text
    m=SUFFIX.search(text)
    if not m or m[1]=='؟':return text
    core=text[:m.start()].strip()
    if len(core.split())<3 or core.endswith(('،','؟',':','…')):return text
    return core+(m[1] or '.')

def fit(src,t):
    if 'كما تعلم' in t:return tighten(src,t)
    # Compact discourse markers only when supported by matching English.
    if any(c in t for c in '<>{}«»"♪♫') or TWO.search(src) or TWO.search(t):return t
    if t.startswith(('حسنًا، ','حسناً، ')):
        en=src.lstrip().lower()
        if en.startswith('well,'):
            rest=t.split('،',1)[1].strip()
            if len(rest.split())>=3 and not rest.startswith(('لكن','بل','غير أن','لا،')):return rest
    return t

# Only edits get this extra check. A warning must be reviewed, never auto-rewrite dialogue.
BLOCK.update({'patch-syntax','patch-repeat'})
ORPHAN=re.compile(r'(?:^|[،.!؟]\s*)(?:طبعا|بالتأكيد|قطعا|حسنا|حتما|ربما|بلى|أجل|نعم|كلا|بالطبع|بالتحديد|بالفعل|فقط)\s+(?:اللعين|اللعينة|الملعون|الملعونة|البغيض|البغيضة|الحقير|الحقيرة|الأحمق|الحمقاء)\s+(?:س[أن]\w{2,}|سوف [أن]\w+|لن [أن]\w+|أنا|نحن)\b')
REPEAT=re.compile(r'\b(الذي|التي|الذين|سوف|ولكن|لأن|إنني|أنني|ربما|يجب|يمكنني|بسبب|نحن|عليهم|لديهم|إليك|إلى|حتى|ثم|لكن|هذا|هذه)\s+\1\b')
def patch_quality(old,new,f):
    if old==new:return
    if ORPHAN.search(new) and not any(k in f for k in ('curse-order','moved-curse')):f.append('patch-syntax')
    if REPEAT.search(new) and not REPEAT.search(old):f.append('patch-repeat')

NEG_FLAGS={'negation?','polarity?','patch-negation'}
NEG_END=re.compile(r'(?:^|\s)(?:[وف]?(?:لم|لن|ليس(?:ت|وا|ا)?|لست|لسنا|لماذا لم|لا يمكن(?:ني|نا|ك|ه|ها|هم)?|(?:إن|إذا|أن|كي) (?:لا|لم|لن)|(?:إن|إذا|أن) لم (?:يكن|تكن|أكن|نكن)|لم (?:يكن|تكن|أكن|نكن)|ألا|لن يكون))$')
NEG_BEGIN=re.compile(r'^(?:[وف]?(?:لم|لن|لست|لسنا|ليس(?:ت|وا|ا)?|لا)\s+\S)')
LINK_END=re.compile(r'\b(?:if|whether|that|to|and|or|but|because|can|could|did|does|do|would|will|is|are|was|were|the|a|an|my|your|their|he|she|we|they|I|you|bir|eğer|ve|ama|ki)$',re.I)
CLOSED=re.compile(r'[.?!؟…:;؛]["»”’\x27)]*$')
def sentence_negation(rows,targets,issues,cuts,hints,labels,ms):
    # Re-evaluate after all edits; never cache cross-cue decisions.
    suspects={i for i,v in issues.items() if not NEG_FLAGS.isdisjoint(v)}
    if not suspects:return
    def joined(k):
        if k<0 or k+1>=len(rows) or k+1 in cuts:return False
        i,t,_,_=rows[k];j,u,_,_=rows[k+1]
        if j!=i+1 or str(j) in labels:return False
        x=hints.get(str(i));y=hints.get(str(j))
        if x and y and x!=y:return False
        src,ar=targets[k];nxt,tar=targets[k+1]
        if not ar or not tar or CLOSED.search(src) or CLOSED.search(ar):return False
        if any(v.startswith(('-','–','—','♪')) or TWO.search(v) for v in (src,nxt,ar,tar)):return False
        if not (LINK_END.search(src) or nxt[:1].islower()):return False
        gap=ms(u.split('-->')[0].strip())-ms(t.split('-->')[1].strip().split()[0])
        return 0<=gap<=1250
    for k,(i,_,_,_) in enumerate(rows):
        if i not in suspects:continue
        src,ar=targets[k]
        if len(NEG.findall(src.lower().replace('’',"'")))>1:continue
        for step in (-1,1):
            n=k+step
            if not joined(min(k,n)):continue
            other,adj=targets[n]
            if NEG.search(other.lower().replace('’',"'")) or re.search(r'\b(?:değil\w*|yok|asla)\b',other,re.I):continue
            if step<0:
                if not NEG_END.search(adj):continue
            elif not NEG_BEGIN.match(adj) or not (re.search(r'\b(?:أن|إن|بأن|إذا|الذي|التي|لكن|لأنه|كان|كانت|هو|هي|نحن|أنا)$',ar) or re.search(r"(?:n't|not|never|cannot)$",src,re.I)):continue
            left=[x for x in issues[i] if x not in NEG_FLAGS]
            if left:issues[i]=left
            else:del issues[i]
            break

# Only accept a missing source delimiter with independent evidence of a reply.
BOUNDARY=re.compile(r'(?<=[?!.])\s+(?=[^\s])')
ANSWER_EN=re.compile(r"^(?:yes|no|yep|nope|yeah|sure|ok(?:ay)?|right|fine|correct|absolutely|of course|me too|aye|never|thanks|thank you|sorry|what|who|where|when|why|how|really|huh|pardon|i (?:am|did|do|will|can)|it(?: is|'s))\b",re.I)
ANSWER_AR=re.compile(r'^(?:نعم|لا|أجل|بلى|كلا|حسنا|أمرك|صحيح|تماما|بالتأكيد|بالطبع|شكرا|آسف|عفوا|أنا|وأنا|ماذا|من|أين|متى|كيف|لماذا|ما|حقا|أحقا|مفهوم|أفندم|إنه|إنها)\b')
def implicit_exchange(src,ar):
    if TWO.search(src) or not TWO.search(ar):return False
    if any(ch in src for ch in ('"', '“','”','♪', '...')):return False
    turns=re.split(r'\s+[-–—]\s+',ar.lstrip('-–— '))
    if len(turns)!=2 or not all(turns):return False
    a,b=turns
    if a[-1] not in '؟?!.':return False
    for m in BOUNDARY.finditer(src):
        left,right=src[:m.start()],src[m.end():]
        if left.lower().endswith(('mr.','ms.','mrs.','dr.','prof.')):continue
        if left.count('?')!=a.count('؟') or right.count('?')!=b.count('؟'):continue
        if ANSWER_EN.match(right) and ANSWER_AR.match(b):return True
        if ANSWER_EN.match(left) and ANSWER_AR.match(a) and right.endswith('?'):return True
    return False
