"""Conservative Arabic reading-speed edits. No source IDs or title-specific vocabulary."""
import re

# Equivalent constructions only; never drop bare adjectives, names or negation.
AUTO = [
 (r'في الوقت الحالي','الآن'),
 (r'في هذه اللحظة','الآن'),
 (r'في تلك اللحظة','لحظتها'),
 (r'في هذه الأثناء','في الأثناء'),
 (r'على الرغم من أن','رغم أن'),
 (r'على الرغم من ذلك','رغم ذلك'),
 (r'على الرغم من','رغم'),
 (r'في حقيقة الأمر','في الحقيقة'),
 (r'^بإمكاننا','يمكننا'), (r'^بإمكاني','يمكنني'),
 (r'^من المستحيل أن','يستحيل أن'),
 (r'^من الممكن أن','يمكن أن'),
 (r'في نهاية المطاف','في النهاية'),
 (r'من ناحية أخرى','من جهة أخرى'),
 (r'في ذلك الحين','حينها'),
 (r'بشكل مفاجئ','فجأة'),
 (r'بشكل مباشر','مباشرةً'),
 (r'في معظم الأحيان','غالبًا'),
 (r'كيلومتر(?:ًا|اً)? في الساعة','كم/ساعة'),
 (r'كيلومتر(?:ًا|اً)? في الثانية','كم/ث'),
]
# Require translator approval for stylistic choices, only in an existing review.
ASK = [
 ('في الوقت الراهن','الآن'),
 ('في نهاية الأمر','أخيرًا'),
 ('من دون','دون'), ('بعد ذلك','بعدها'), ('بسبب أن','لأن'),
 ('وهذا يعني','أي'), ('ما الذي','ماذا'),
 ('في يوم من الأيام','يومًا ما'), ('في أسرع وقت ممكن','بأقصى سرعة'),
 ('لم يكن بإمكاني','لم أستطع'), ('لم يكن بإمكاننا','لم نستطع'),
 ('هل تستطيع','أتستطيع'), ('هل تريد','أتريد'), ('هل يمكن','أيمكن'),
 ('هل أنت','أأنت'), ('هل تعرف','أتعرف'), ('هل تظن','أتظن'),
 ('من ناحية أخرى','بالمقابل'), ('في هذه الحالة','عندئذ'), ('من جهة أخرى','بالمقابل'),
 ('على أي حال','عمومًا'), ('على كل حال','عمومًا'),
 ('إلى هذا الحد','لهذا الحد'), ('ذاك هو','ذاك'), ('هذا هو','هذا'), ('من أجل','لأجل'),
 ('في الوقت نفسه','في آن واحد'), ('في نفس الوقت','في آن واحد'),
 ('في حاجة إلى','بحاجة إلى'),
 ('بأكمله','كله'), ('بأكملها','كلها'),
 ('جميع','كل'), ('الجميع','الكل'),
 ('إلى الأعلى','لأعلى'), ('إلى الأمام','للأمام'),
 ('أليس كذلك؟','صحيح؟'),
]
BLOCK=re.compile(r'[<>{}«»"♪♫]|(?:^|\s)[–—-]\s')
def choose(src,text,budget,terms):
    if BLOCK.search(src) or BLOCK.search(text):return text,None
    base=' '.join(text.split())
    def allowed(m):
        return not any(base.count(term)>m.count(term) for term in terms)
    for key,repl in AUTO:
        if key.lstrip('^').split('(')[0] not in base:continue
        shorter=re.sub(r'(?<!\w)(?:'+key+r')(?!\w)',repl,base)
        if len(shorter)<len(base) and allowed(shorter):
            base=shorter
            if len(base)<=budget:break
    result=base if len(base)<len(text.replace('\n','')) else text
    if len(base)<=budget or result!=text:return result,None
    for key,repl in ASK:
        if key not in base or len(base)-len(key)+len(repl)>budget:continue
        short=re.sub(r'(?<!\w)'+re.escape(key)+r'(?!\w)',repl,base,count=1)
        if len(short)<=budget and allowed(short):
            return result,(short,key+'→'+repl)
    return result,None

# Speed-only edits must conserve every token after equivalent expressions
# are canonicalized. Do not accept arbitrary deletions or a similarity score.
EQUIV=(
 ('في الوقت الراهن','الآن'),('في الوقت الحاضر','الآن'),
 ('في ذلك الوقت','حينها'),
 ('في وقت لاحق','لاحقًا'),('قبل وقت قصير','قبل قليل'),
 ('في أقرب وقت ممكن','بأسرع ما يمكن'),
 ('في أثناء','أثناء'),
 ('في حاجة إلى','بحاجة إلى'),('من دون','دون'),
 ('بسبب أن','لأن'),('من أجل','لأجل'),('بعد ذلك','بعدها'),
 ('ليس بوسعي','لا أستطيع'),('ليس بوسعنا','لا نستطيع'),
 ('لم يكن بإمكاني','لم أستطع'),('لم يكن بإمكاننا','لم نستطع'),
 ('هل تستطيع','أتستطيع'),('هل تريد','أتريد'),('هل تعرف','أتعرف'),
 ('هل يمكن','أيمكن'),('هل تظن','أتظن'),('ما الذي','ماذا'),
 ('بالنسبة إليّ','بالنسبة لي'),('في كل مرة','كل مرة'),
 ('ما من أحد','لا أحد'),
 ('على وجه التحديد','تحديدًا'),('بوجه عام','عمومًا'),
 ('في جميع أنحاء','في كل أنحاء'),('في غضون','خلال'),
 ('بأكملها','كلها'),('بأكمله','كله'),
)
def canonical(text):
    text=re.sub(r'(?<!\w)سوف (?=[أنتي][ء-ي]{2,}(?!\w))','س',text)
    for a,b in EQUIV:
        if a in text:text=re.sub(r'(?<!\w)'+re.escape(a)+r'(?!\w)',b,text)
    return text

def rephrase(src,text,budget,terms):
    if BLOCK.search(src) or BLOCK.search(text) or budget<10:return None
    flat=' '.join(text.split())
    if len(flat)>budget+14 or len(flat)<=budget:return None
    if 'سوف ' not in flat and not any(a in flat for a,b in EQUIV):return None
    shorter=canonical(flat)
    if len(shorter)>budget or any(flat.count(t)>shorter.count(t) for t in terms):return None
    return shorter


def validate(src,text,new,budget,terms,option):
    if not new or BLOCK.search(src) or BLOCK.search(text) or BLOCK.search(new):return
    old=' '.join(text.split())
    new=' '.join(new.split())
    if len(new)>budget or len(new)>=len(old) or any(old.count(t)>new.count(t) for t in terms):return
    if option and new==option[0]:return new
    if canonical(new)==canonical(old):return new
