#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Arabic verb forms, dual agreement, stray letters and needless لقد. Ported from the author's SubSyncer
addon (src/ai/arabic-qa.ts), where each rule was measured on stored AI translations.
A false alarm costs the model a scene review, so every rule is a closed list or shape-checked, and
stays silent when it is not sure.

form_issues(arabic, source="", exchange=False) -> [(key, reason)]     Modern Standard Arabic only
  grammar_mood     the verb after أن / لن / لم / كي keeps its ن or its long vowel:
                   «أن تستخفين» -> «تستخفي»، «لم يذهبون» -> «يذهبوا»، «لم يعود» -> «يعد»
                   (not لِمَ = why, not أنّ + noun, not the feminine plural «لن ينجون» about women)
  grammar_command  commands that do not exist: «انجيا» -> «انجوا»، «اذهبان» -> «اذهبا»
  grammar_pair     a pair of body parts with a singular adjective: «يداك باردة» -> «باردتان»
  grammar_dual_you "you two" answered with the plural («أنتم الاثنان»), or both numbers in one line

foreign_letters(source, arabic)  -> a run of Cyrillic / Hebrew / Japanese ... letters, or None
drop_laqad(source, arabic)       -> the line without a needless لقد
"""
import re

HARAKAT = "\u064b-\u0652"
UNVOWEL_RE = re.compile("[\u064b-\u0670\u0640]")
WORD_RE = re.compile("[\u0621-\u063a\u0641-\u064a][\u0621-\u0670]*")


def _set(words):
    return set(words.split())


def _words(plain):
    """[(as written, without tashkeel, joined to the word before by white space only)]. Hamza and ى are
    kept: here they tell a verb from a noun (normalize_ar would drop them)."""
    out, end = [], 0
    for m in WORD_RE.finditer(plain):
        out.append((m.group(0), UNVOWEL_RE.sub("", m.group(0)), bool(re.fullmatch(r"\s+", plain[end:m.start()]))))
        end = m.end()
    return out


# ---------------------------------------------------------------- the verb after أن / لن / لم

WOMEN = re.compile(r"\b(?:women|girls|ladies|sisters|daughters|mothers|wives|moms|nuns)\b", re.I)
WOMEN_AR = re.compile(r"(?:^|[^ء-ي])(?:[وف]?(?:هن|[أا]نتن)|\S{0,3}(?:نساء|فتيات|بنات|سيدات|[أا]خوات|[أا]مهات))(?![ء-ي])")
# Two-letter stems of weak verbs: تبقين is "you stay", while تخمين، تأمين، تشرين are nouns
DEFECTIVE = _set("بق نس مش عط أت كف بك حك رم خش رض عن بن قض جر نه خف دع رج خل نج شف غن حم قع صل جد ضع قف ثق هب رث")
HOLLOW_A = _set("نام خاف غار هاب حار شائ")
FIVE_RE = re.compile(r"^([يت])([ء-ي]+?)(ون|ين|ان)(ني|هما|هم|هن|ها|ه|كما|كم|ك)?$")
# a name written like such a verb (Tyson تايسون، Trenton ترينتون) after أنّ
NAME_LIKE_VERB = re.compile(r"\b(?!Then\b|Than\b|Children\b|Again\b)(?:T|Y|Ch|J)[a-z]*(?:n|ns|ne|nes)\b")
ASKS_WHY = re.compile(r"\b(?:why|what|how come)\b", re.I)
NEGATIVE = re.compile(r"n['’]t\b|\b(?:not|never|no|nobody|nothing|none|neither|nor|without|cannot)\b", re.I)
PARTICLES = _set("أن لن لم ألم أولم كي لكي لئلا كيلا لكيلا")

# Hollow verbs whose long vowel goes after لم. Only those without a common form II twin: «لم يغيّر»،
# «لم يصوّر» are right and look the same without the shadda.
HOLLOW = _set("قول كون عود موت فوز زور قود دوم توب صوم سود ثور ذوق جوز بوح لوم قوم صون خون روق لوذ دوس جول حوم فوق "
              "عيش بيع صير غيب زيد عيد ريد جيب صيب ضيف ثير دير فيد طيع بيت ميل شير خيف هين دين حيط "
              "نام خاف شاء كاد زال نال غار هاب قال نهار نقاد نحاز نساب حتاج ختار رتاح شتاق زداد عتاد غتال جتاز متاز "
              "صطاد رتاب حتال رتاد قتاد")
FINAL_WAW = _set("نج دع شك رج بد خل سم عل غز عف مح تل صح ند حب جث غد نم دن صب هف")
FINAL_ALEF = _set("ر نس لق تلق خش رض رع نه سع تخط تحد تمن تول تبن")
# ت… verbs that really end in ى (a woman's ترجعي is often typed ترجعى)
FEM_ALEF = _set("ر نس لق تلق خش رض رع بق تبق حظ شف تخل تغط تحد تسن تول تأذ سع نه قو تعاف تمش")
SUFFIX = "(ني|نا|هما|هم|هن|ها|ه|كما|كم|ك)?"
HOLLOW_RE = re.compile(f"^([يتنأ])([ء-ي]+?){SUFFIX}$")


def _five_verb(word, noun):
    """(stem, ending, suffix) of تفعلين / يفعلون / يفعلان still holding its ن, or None. noun: a noun could
    stand here too (أن is also أنّ), so the stem must look like a verb. A ن of the root is no ending."""
    m = FIVE_RE.match(word)
    if not m:
        return None
    prefix, body, ending, suffix = m.group(1), m.group(2), m.group(3), m.group(4) or ""
    if ending == "ين" and prefix == "ي":
        return None
    if re.match(r"^(?:ت|ست)?.$", body) and not (body == "ر" and ending != "ان"):
        return None  # يخون، يتبين، يستعين; but يرون is "they see"
    if body.endswith("ا") or (ending != "ان" and body.endswith("ي")) or (ending == "ان" and len(body) < 3):
        return None  # يعاون، تونسيين، يهان
    if noun:
        if re.match(r"^(?:ا|ي(?!أس)|وأم|هودي|لفز|مثال|ذكار|ركم|رجما|لميذ)", body) or re.match(r"^..ي.$", body):
            return None  # تاجرين، تيتان، تقريرين
        if prefix == "ت" and ending != "ان" and len(body) == 2 and body not in DEFECTIVE:
            return None
        if re.match(r"^.ا.$", body) and body not in HOLLOW_A:
            return None  # تمارين
        if re.match(r"^..ا.$", body) and not re.match(r"^(?:.[تطد]|ن)", body):
            return None  # تمثالين; but تحتاجين
        if prefix == "ت" and body.endswith("ت") and not re.match(r"^(?:أت|صمت|ثبت|سكت|لتفت|كبت)$", body):
            return None  # تذكرتين
    return prefix + body, ending, suffix


def _hollow_splits(word):
    if not re.match(r"^[يتنأ]", word):
        return
    yield word[0], word[1:], ""
    m = HOLLOW_RE.match(word)
    if m and m.group(3):
        yield m.group(1), m.group(2), m.group(3)


def _shortened(raw, word, nxt, source):
    """The short form of a verb left long after لم (ينهار -> ينهر، يبقى -> يبق), or None when right or unsure."""
    if "\u0651" not in raw:
        for prefix, body, suffix in _hollow_splits(word):
            if not (body in HOLLOW or re.match(r"^ست.ي.$", body)) or (suffix and body in ("عود", "قوم", "كون")):
                continue
            # form II twins that do occur: لم يكوّن صداقات، لم أزوّر التوقيع، لم أعوّد نفسي، لم يخوّنه
            if body == "كون" and (re.search(r"\b(?:form|ma[dk]e|buil[dt]|creat)", source, re.I)
                                  or re.match(r"(?:صداق|رأي|فكرة|ثروة|فريق|عائل|أسرة|علاق|انطباع)", nxt)):
                return None
            if body == "زور" and re.search(r"\b(?:forg|fak|falsif|counterfeit|rig)", source, re.I):
                return None
            if (body == "عود" and nxt.startswith("نفس")) or (body == "خون" and re.search("traitor", source, re.I)):
                return None
            return prefix + re.sub(r"[اوي](.)$", r"\1", body) + suffix
    # «لم ترجعى، لم يهجرنى»: ى typed for ي (تخبرني، ترجعي), not a long vowel to drop
    m = re.match(r"^([يتنأ])([ء-ي]+)ى$", word)
    if m and not m.group(2).endswith("ن") and (m.group(1) != "ت" or m.group(2) in FEM_ALEF):
        return m.group(1) + m.group(2)
    if m and m.group(2) in ("تمن", "تبن"):
        return m.group(1) + m.group(2)
    m = re.match(r"^([يتنأ])([ء-ي]+)و$", word)
    if m and m.group(2) in FINAL_WAW:
        return m.group(1) + m.group(2)
    # not after ت: تعطي may be a woman's تعطي, which is right; nor ـني (يخبرني) and يحيي -> يحي
    m = re.match(r"^([يأن])([ء-ي]{2,})ي$", word)
    if m and m.group(2)[-1] not in "نحك" and word not in ("نفسي", "أهلي", "أختي"):
        return m.group(1) + m.group(2)
    m = re.match(r"^([يأن])([ء-ي]{2,})ي(هما|هم|ها|ه|كم|ك)$", word)
    if m and not re.search(r"ا$|^(?:ت|ست).$", m.group(2)):
        return m.group(1) + m.group(2) + m.group(3)
    # a listed verb only: «لم يقتلاه» (the two did not kill him) is right
    m = re.match(r"^([يتنأ])([ء-ي]+)ا(ني|هما|هم|ها|ه|كم|ك)$", word)
    if m and m.group(2) in FINAL_ALEF:
        return m.group(1) + m.group(2) + m.group(3)
    return None


def _mood(source, plain, words):
    wrong = []
    women = bool(WOMEN.search(source) or WOMEN_AR.search(UNVOWEL_RE.sub("", plain)))
    question = "؟" in plain or "?" in plain or "?" in source
    maybe_why = bool(ASKS_WHY.search(source)) or (question and not NEGATIVE.search(source))
    for i in range(len(words) - 1):
        raw, word, _ = words[i]
        particle = word[1:] if word[0] in "وف" and word[1:] in PARTICLES else word
        if particle not in PARTICLES or "\u0651" in raw:
            continue
        if particle == "لم" and (maybe_why or re.search("ل\u0650|م\u064e", raw)):
            continue  # لِمَ «why» leaves the verb as it is
        if particle in ("ألم", "أولم") and not question:
            continue  # ألم is also «pain»
        at = i + 2 if particle.endswith("كي") and words[i + 1][1] == "لا" and words[i + 1][2] else i + 1
        if at >= len(words) or not words[at][2]:
            continue
        v_raw, verb, _ = words[at]
        five = None if women or (particle == "أن" and NAME_LIKE_VERB.search(source)) else _five_verb(verb, particle == "أن")
        right = None
        if five:
            stem, ending, suffix = five
            right = stem + {"ون": "و" if suffix else "وا", "ين": "ي", "ان": "ا"}[ending] + suffix
        elif particle.endswith("لم"):
            right = _shortened(v_raw, verb, words[at + 1][1] if at + 1 < len(words) else "", source)
        if right:
            wrong.append(f"«{particle} {verb}» ← «{particle} {right}»")
    return wrong


# ---------------------------------------------------------------- commands, body pairs

BAD_COMMANDS = {"انجيا": "انجوا", "ارجيا": "ارجوا", "اشكيا": "اشكوا", "اتليا": "اتلوا", "اغزيا": "اغزوا"}
COMMAND_NUN = re.compile(r"^(اذهب|اركض|اهرب|اجلس|اسمع|انظر|اخرج|ادخل|انتظر|اصمت)(ان|ون|ين)$")


def _command(words):
    for i, (_raw, word, _j) in enumerate(words):
        nxt = words[i + 1][1] if i + 1 < len(words) else ""
        if word in BAD_COMMANDS and not re.match(r"[أ]?نفس", nxt):
            return word, BAD_COMMANDS[word]
        m = COMMAND_NUN.match(word)
        if m:
            return word, m.group(1) + {"ان": "ا", "ون": "وا", "ين": "ي"}[m.group(2)]
    return None


# Only the subject form (عيناك, not عينيك): after a preposition the adjective may belong to another noun
BODY_PAIR = re.compile(r"^[وف]?(?:ال)?(?:عين|أذن|يد|قدم|ساق|شفت|ذراع|كتف|ركبت|خد|رجل)ا(?:ن|ي|ك|كما|كم|ه|ها|هما|هم)$")
PAIR_ADJECTIVES = {
    "حمراء": "حمراوان", "زرقاء": "زرقاوان", "خضراء": "خضراوان", "سوداء": "سوداوان", "بيضاء": "بيضاوان",
    "أحمر": "حمراوان", "أزرق": "زرقاوان", "أخضر": "خضراوان", "جميلة": "جميلتان", "كبيرة": "كبيرتان",
    "صغيرة": "صغيرتان", "باردة": "باردتان", "دافئة": "دافئتان", "متعبة": "متعبتان", "مفتوحة": "مفتوحتان",
    "مغلقة": "مغلقتان", "قذرة": "قذرتان", "متسخة": "متسختان", "نظيفة": "نظيفتان", "مكسورة": "مكسورتان",
    "متورمة": "متورمتان"}


def _pair(words):
    for i in range(1, len(words)):
        right = PAIR_ADJECTIVES.get(words[i][1])
        # «كل ما لمسته يداك باردة»: the adjective belongs to what the hands touched
        if right and words[i][2] and BODY_PAIR.match(words[i - 1][1]) \
                and not (i > 1 and re.search(r".ت(?:ه|ها|هم)$", words[i - 2][1])):
            return f"{words[i - 1][1]} {words[i][1]}", right
    return None


# ---------------------------------------------------------------- «you two» in the plural

# not «you're both»: «you're both a coward and a liar» is one person
SOURCE_DUAL = re.compile(r"\b(?:you two|both of you|you both|the two of you|you guys both|the pair of you|n?either of you)\b", re.I)
PRONOUN_STEMS = "ل|ب|من|إلي|علي|عن|مع|في|بين|كل|جميع|أنفس|نفس|بعض|رأي|عند|لدي|أرا|أحب|إن|أن|لأن|لعل|ورا|أمام|خلف|أشكر|أخبر|أخبرت"
YOU_TWO = re.compile(f"^[وف]?(?:أنتما|(?:{PRONOUN_STEMS}|كلا|كلي|نفسي)كما)$")
YOU_MANY = re.compile(f"^[وف]?(?:أنتم|(?:{PRONOUN_STEMS})كم)$")
# commands to several people that cannot be a past tense («اختفوا» may be «they hid»)
COMMAND_MANY = re.compile(r"^[وف]?(?:ا[^اتنطويى][^ات][^اتوىي]وا|انظروا|انزلوا|انهضوا|اتركوا|افتحوا|تعالوا|عودوا|كونوا|خذوا|قولوا|قفوا)$")
MORE_THAN_TWO = re.compile(r"\b(?:all|every(?:one|body)|others?|rest|people|folks|men|boys|girls|kids|children|gentlemen|"
                           r"ladies|team|three|four|five|six|seven|eight|nine|ten)\b", re.I)
NOT_OTHERS = re.compile(r"\b(?:all (?:right|day|night|the time|this|that)|(?:at|after|first of) all|each other|"
                        r"the other (?:day|night))\b", re.I)


def _you_many(words):
    for i, (_raw, word, _j) in enumerate(words):
        before = words[i - 1][1] if i else ""
        if YOU_MANY.match(word):
            if word.endswith("عليكم") and before.endswith("سلام"):
                continue  # «السلام عليكم» is said to anyone
            return word
        if COMMAND_MANY.match(word) or (word[0] == "ت" and word.endswith("ون") and _five_verb(word, True)) \
                or (re.match(r"^[وف]?لا$", before) and re.match(r"^ت[ء-ي]{2,}وا$", word)):
            return word
    return None


def _dual_you(source, words):
    if MORE_THAN_TWO.search(NOT_OTHERS.sub(" ", source)):
        return None
    many = _you_many(words)
    if not many:
        return None
    two = SOURCE_DUAL.search(source)
    if two:
        return f"المصدر «{two.group(0)}» و«{many}» جمع: استعمل المثنى (أنتما، لكما، اذهبا)"
    pair = next((w for _r, w, _j in words if YOU_TWO.match(w)), None)
    if pair:
        return f"«{many}» جمع و«{pair}» مثنى للمخاطَبين أنفسهم: وحّد العدد"
    return None


def form_issues(arabic, source="", exchange=False):
    """arabic: the line as written (tags already removed). exchange: two speakers share the line."""
    plain = arabic.replace("\\N", " ")
    words, out = _words(plain), []
    mood = _mood(source, plain, words)
    if mood:
        out.append(("grammar_mood", f"Grammar({'؛ '.join(mood)}: الفعل بعد أن/لن ينصب وبعد لم يجزم)"))
    cmd = _command(words)
    if cmd:
        out.append(("grammar_command", f"Grammar(«{cmd[0]}»: لا توجد صيغة أمر كهذه ← «{cmd[1]}»)"))
    pair = _pair(words)
    if pair:
        out.append(("grammar_pair", f"Grammar(«{pair[0]}»: صفة العضوين مثناة «{pair[1]}»، وبعد كان «{pair[1][:-2]}ين»)"))
    dual = None if exchange else _dual_you(source, words)
    if dual:
        out.append(("grammar_dual_you", f"Grammar({dual})"))
    return out


# ---------------------------------------------------------------- letters of another alphabet

# Greek, Cyrillic, Armenian, Hebrew, Indic ... Georgian ..., Japanese, Chinese, Korean. Arabic (with its supplements)
# and Latin are out, and so are symbols, ♪ and the shared dot ・.
FOREIGN_RE = re.compile("[\u0370-\u037d\u0386-\u052f\u0531-\u0588\u0591-\u05f4\u0700-\u074f\u0780-\u085f"
                        "\u0900-\u1aaf\u1b00-\u1cff\u1f00-\u1fff\u3041-\u3096\u309d-\u309f\u30a1-\u30fa\u30fc-\u30ff"
                        "\u3105-\u318e\u3400-\u4dbf\u4e00-\u9fff\ua000-\ua4cf\uac00-\ud7a3\uff66-\uff9d]+")


def foreign_letters(source, arabic, keep_source=False):
    """The first run of another alphabet in an Arabic line: helper lines (~RU: ~UK: ~JA:) leak their letters.
    A run the source shows beside Latin or Arabic text (a sign, a quoted word) belongs there; a source
    wholly in that alphabet excuses nothing, unless keep_source (typeset signs)."""
    mixed = keep_source or bool(re.search("[A-Za-z\u0621-\u064a]", source or ""))
    for run in FOREIGN_RE.findall(arabic or ""):
        if not (mixed and run in (source or "")):
            return run
    return None


# ---------------------------------------------------------------- لقد

# Only at the start of a sentence and before a verb that cannot be read as an order without it:
# «لقد غادروا» stays («غادروا» = leave!), and so do forms spelled like an order in ـت.
_H = f"[{HARAKAT}]"
LAQAD_RE = re.compile(
    rf"(^|[\n.!؟?،…:\"«⟫]\s*|\\N\s*|-\s*)لقد\s+(?!(?:[أا]ثبت|ثبت|التفت|[أا]نصت|[أا]فلت|[أا]سكت|اصمت)(?![ء-ي{HARAKAT}]))"
    rf"(?=(?:كان|كانا|كانوا|كن|كنا|[ء-ي{HARAKAT}]{{2,}}ت{_H}?(?:ك|كم|كما|ه|ها|هم|هما|ني|نا)?{_H}?)(?![ء-ي{HARAKAT}]))")
STRESSED = re.compile(r"\b(?:did|do|does|really|indeed|truly|certainly)\b", re.I)


def drop_laqad(source, arabic):
    """«لقد وصلت» -> «وصلت» (the English perfect carried over). Kept where the source stresses the fact."""
    return arabic if STRESSED.search(source or "") else LAQAD_RE.sub(r"\1", arabic)
