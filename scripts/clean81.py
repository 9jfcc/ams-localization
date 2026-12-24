"""Conservative English accessibility cleanup. Original times and IDs never change."""
import re
from collections import Counter
NOTE=re.compile(r'[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞]')
AD=re.compile(r'^(?:(?:downloaded from|subtitles? (?:by|from|downloaded from)|official [\w -]+ site|sync(?:ed)? (?:and corrected )?by)\s*:?\s*)(?:https?://)?(?:www\.)?[\w.-]+\.[a-z]{2,}(?:/\S*)?$',re.I)
ANNOT=re.compile(r'\[([^\[\]]{1,160})\]|\(([^()]{1,100})\)')
FX=re.compile(r"""\b(?:music|theme|siren|wailing|drum machine|engine|door closes|door opens|thunderclap|thunder rumbling|glass breaking|applauding|clapping|sobbing|sobb|rustling|gasping|sighing|sniffling|buzzing|coughing|roaring|growling|pounding|clanging|snoring|raining|yelping|laughs|loud bang|door shuts|brakes|water running|car starts|bell tolls|silently|shrieking|grunting|thud|crickets|wind blowing|suspenseful score|footsteps?|silence|inaudible|unintelligible|indistinct(?:ly)?|softly|quietly|loudly|angrily|sarcastically|whispers?|whispering|sings?|singing|playing|screams?|screaming|yell(?:s|ing)?|shout(?:s|ing)?|crying|cries|chatter(?:ing)?|rain|thunder|applause|laughter|cheering|phone rings|doorbell|gunshots?|explosion|alarm|bells?|static|offscreen|voice.over|on (?:the )?(?:radio|phone|tv)|(?:sigh|gasp|laugh|chuckl|giggl|groan|grunt|sniff|sob|moan|cough|vomit|urinat|cheer|howl|bark|bang|knock|clatter|shatter|creak|slam|screech|honk|buzz|beep|ring|whistl|pant|breath|sobb|runn|rustl|hiss|growl|whimper|squeak|snort|sneez|squeal|clap|mutter|murmur|speak|rumbl|splash|crash|rattl|wheez|ding|squawk|flushe)(?:es|s|e|ing)?)\b""",re.I)
SPEECH=re.compile(r"\b(?:i|we|i'm|we're|you|my|your|this|that|they|he|she|don't|please|love|let's|want|like|hear|is|was|not)\b|[?!]",re.I)
LABEL=re.compile(r"(?:(?<=^)|(?<=[.!?])|(?<=\n))[\t ]*(?:[-–—]\s*)?([A-Z][A-Z.'’-]*(?: [A-Z][A-Z.'’-]*){0,3}(?: #?\d{1,2})?)\s*:\s*")
PROTECT={'NOTE','WARNING','DANGER','CHAPTER','CAUTION','ATTENTION','TIME','DATE','LOCATION','NEWS','EXIT','RULE','TITLE','ERROR','CODE','BREAKING NEWS','WANTED','NOTICE','ADDRESS','SUBJECT','MESSAGE','ALERT','PASSWORD','SIGN'}
ROLE={'F':'WOMAN GIRL LADY FEMALE MOTHER MOM MUM DAUGHTER SISTER WIFE MRS MISS MS QUEEN'.split(),'M':'MAN BOY MALE FATHER DAD SON BROTHER HUSBAND MR KING'.split()}
GENERIC=set('NARRATOR SPEAKER VOICE BOTH CROWD ALL EVERYONE CHILD KID OFFICER DRIVER DOCTOR POLICE GUARD SINGER UNKNOWN'.split()+ROLE['F']+ROLE['M'])
CAMEL=re.compile(r"(?<=[a-z])(?=[A-Z][a-z])|(?<=[a-z])(?=I(?:['’]|\b))")
JOIN=re.compile(r"(?<=[!?,;])(?=[a-zA-Z])|(?<=[a-z])\.(?=[A-Z](?:[a-z]|\b))")
CALL=re.compile(r"(?:^|[,.!?] )([A-Z][a-z'-]{2,20})(?=[,!])|,\s*([A-Z][a-z'-]{2,20})(?=[.!?]|$)")
STOP=set('Yes No Hey Now Well Oh Wait Hello Okay Yeah Please Listen What Why Look Sorry Really Thanks Right Sure Come Stop Good God Fine See Maybe Here There All Damn Great Nice Wow Hi Honey Baby Dear Darling Dad Mom Dad Mom Sir Ma’am Madam Brother Sister Baby Babe Guys Everyone Buddy Pal Kid Dude Folks Darling Honey Guys Miss Mister Mrs Miss Man Lady Boy Girl Children Sweetheart'.split())
EMPTY=re.compile(r'(?:</?i>|[\s:♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞\ufe0f–—-])+',re.I)
def annotate(m):
    body=' '.join((m[1] or m[2]).split())
    if not m[1] and re.fullmatch(r'(?:the |a |some )?(?:music|rain|theme|wind|alarm|bells?|phone|radio)',body,re.I):return m[0]
    if re.search(r'\b(?:my|your|our|their|his|her|we|us|me|are|were|will|shall|can|could|would|should|want|need|must|never|always)\b',body,re.I):return m[0]
    if FX.search(body) and not SPEECH.search(body) and not re.search(r'\b(?:play|turn|stop|start|listen|give|bring|make|keep|leave|take|love|hate|like|come|go|help|look)\b',body,re.I):return ' '
    return m[0]
TR_FX=re.compile(r'(?i)(?:müzik(?: çalıyor)?|gülüşmeler|güler|kahkaha(?:lar)?|alkış(?:lar)?|kapı (?:çal[ıi]yor|açılır|kapanır)|telefon çalıyor|ağlar|ağlama sesi|iç çeker|fısıldar|öksürür|sessizlik|ayak sesleri|gürültü|anlaşılmıyor|bağırır)')
TR_LABEL=re.compile(LABEL.pattern.replace('A-Z','A-ZİŞÇÜĞÖ'))
def clean_line(s,tr=False):
    if tr and ('[' in s or '(' in s):
        s=ANNOT.sub(lambda m:' ' if TR_FX.fullmatch((m[1] or m[2]).strip()) else m[0],s).strip()
        s=re.sub(r'<i>\s*</i>','',s,flags=re.I)

    if '[' in s or '(' in s:
        s=re.sub(r'(?m)^\[([A-Z][A-Z .-]{1,30})\]\s*:\s*',lambda m:m[0] if FX.search(m[1]) else m[1]+': ',s)
        s=ANNOT.sub(annotate,s)
        s=re.sub(r'(?m)^([A-Z][A-Z .-]{1,30})\s*:\s*$',r'\1:',s) if '\n' not in s else s
        s=re.sub(r'<i>\s*</i>','',s,flags=re.I)
        s=re.sub(r'(?m)^[ \t]*: *','',s)
        s=re.sub(r'[ \t]{2,}',' ',s).strip()
    if not s or (s[0] in "<:-–—♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞" and EMPTY.fullmatch(s)):return '',[]
    if '\n' in s and any(x.strip() in ('-','–','—') for x in s.splitlines()):
        s='\n'.join(x for x in s.splitlines() if x.strip() not in ('-','–','—')).strip()
    if '.' in s and s.lower().startswith(('download','subtitles','subtitle ','official ','sync','<i>')) and AD.fullmatch(' '.join(re.sub('</?i>','',s).split())):return '',[]
    labels=[]
    if ':' in s and '://' not in s:
        s=re.sub(r'^<i>([A-Z][A-Z .-]+:)\s*</i>',r'\1 ',s)
        s=re.sub(r'^<i>([A-Z][A-Z .-]+:)\s*(?=.)',r'\1 <i>',s)
        matches=[m for m in (TR_LABEL if tr else LABEL).finditer(s) if m[1] not in PROTECT and len(m[1])>=2]
        if matches:
            parts=[s[:matches[0].start()].strip()]
            for k,m in enumerate(matches):
                body=s[m.end():matches[k+1].start() if k+1<len(matches) else None].strip()
                if body and not EMPTY.fullmatch(body):
                    labels.append(m[1]);parts.append(body)
            parts=[p for p in parts if p and not EMPTY.fullmatch(p)]
            s='\n'.join(('- '+re.sub(r'^[-–—] +(?=\D)','',p) if len(parts)>=2 else p) for p in parts)
    if not s or (s[0] in "<:-–—♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞" and EMPTY.fullmatch(s)):return '',[]
    if tr:return s,labels
    if '?' in s and not labels and '\n' not in s and s.count('?')==1 and re.fullmatch(r"(?:Are|Can|Could|Do|Does|Did|Have|Will|Would|Is|Was|Were|Should|Has|Had) [^?]{1,80}\?(?:Yes|No|Of course|Sure|Absolutely|Never|Maybe|Not yet|I do|I did|I have|I will)[.!]?",s):
        s='- '+s.replace('?','?\n- ',1)
    if '://' not in s and '@' not in s and not s.startswith(('www.','WWW.')):
        s=JOIN.sub(lambda m:m[0]+' ',s)
        s=CAMEL.sub(lambda m:'' if re.search(r'\b[A-Z][a-z]+$|\b[ie]$',s[:m.start()]) else ' ',s)
    return s,labels
def cleanup(rows,hints,tr=False):
    vocab=None if tr else Counter(WORD.findall(' '.join(r[2] for r in rows)))
    kept=[];removed=[];labels={};calls=Counter();names=Counter();votes={};active={}
    for i,ts,src,d in rows:
        s,labs=clean_line(src,tr)
        if not s:
            removed.append(i);continue
        if not tr and '://' not in s and '@' not in s:
            s=LONG.sub(lambda m:unglue(m[0],vocab),s)
        kept.append((i,ts,s,d))
        if labs:
            labels[str(i)]='|'.join(labs)
            for lab in labs:
                if lab.split()[0] not in GENERIC:names[lab.title()]+=1
        if ',' in s or '!' in s:
            for pair in CALL.findall(s):
                name=pair[0] or pair[1]
                if name not in STOP and name.upper() not in GENERIC and s.rstrip('.!?').endswith(', '+name):calls[name]+=1
        h=hints.get(str(i))
        if len(labs)==1 and not s.startswith(('-', '–','—')):
            role=labs[0].split()[0].rstrip('.')
            sex=next((g for g,words in ROLE.items() if role in words),None)
            if sex:votes[str(i)]=sex
        if h and s.count("\n")<2 and (not s.startswith(('-', '–','—')) or len(h)==2 and s.count('\n')<=1) and (not labs or len(labs)==len(h)):
            active[str(i)]=h
    names.update({n:c for n,c in calls.items() if c>=2 and len(n)>2})
    return kept,removed,labels,[n for n,_ in names.most_common(16)],votes,active


CUTS=re.compile(r'(?<=[ء-ي\u064b-\u065fـ])--+(?=\s|[!؟،.…]|</i>|$)')
def format_target(src,t):
    if '--' in t:t=CUTS.sub('…',t).replace('ـ…','…')
    if NOTE.search(src) and not re.search(r'[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞].*?[a-zA-Z].*?[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞].*?[a-zA-Z]',src,re.S):
        a=re.sub('</?i>','',src).strip()
        if NOTE.match(a) or NOTE.search(a[-1:]):
            prefix=re.match(r'^[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞]+',a)
            suffix=re.search(r'[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞]+$',a)
            if NOTE.findall(t)!=NOTE.findall(a) and (prefix or suffix):
                bare=NOTE.sub('',t).strip()
                if bare and not re.search(r'[\w]\s*[♪♫♬♩🎵🎶𝅘𝅥𝅮𝄞]\s*[\w]',t):
                    t=(prefix[0]+' ' if prefix else '')+bare+(' '+suffix[0] if suffix else '')
    return t

WORD=re.compile(r'\b[a-z]{2,}\b')
LONG=re.compile(r'\b[a-z]{7,}\b')
# Require independent word evidence, unambiguous segmentation and a function word.
LEFT=set('your you my his her their our just really very never always even should would could will must have know with from that these those some'.split())
RIGHT=set('the you your him them where when what why how about into with from this that their here there who which because while than before after now again today'.split())
SAFE=set('although another anybody anyhow anymore anyone anything anyway anywhere between everyday everyone everyones everything everywhere herself himself however itself meanwhile nobody nothing nowhere ourselves outside somebody somehow someone something sometime sometimes somewhat somewhere themselves therefore throughout together towards upon whatever whenever wherever within without yourself yourselves'.split())
def unglue(w,v):
    if w in SAFE or v[w]>1:return w
    choices=[]
    for k in range(3,min(len(w)-2,13)):
        x,y=w[:k],w[k:]
        if (x in LEFT or y in RIGHT) and v[x] and v[y] and max(v[x],v[y])>1:choices.append(x+' '+y)
    if len(choices)!=1:return w
    for k in range(2,len(w)-1):
        if v[w[:k]] and v[w[k:]] and k!=choices[0].index(' '):return w
    return choices[0]
