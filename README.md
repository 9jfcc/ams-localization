# AMS V2.1 — تعريب ترجمات الأنمي والأفلام والمسلسلات (`ams-localization`)

مهارة لمساعدات الذكاء الاصطناعي لترجمة ملفات الترجمة `.srt` و`.ass` والمسارات النصية المدمجة داخل `MKV/MP4` إلى العربية الفصحى السينمائية المبسّطة، مع وضعين: **Lite** (الافتراضي، بدون نماذج صوتية) و**Voice** (اختياري، محلي أوفلاين لتمييز جنس المتحدث من الصوت). الترجمة نفسها يقوم بها نموذج الذكاء الاصطناعي باتباع `SKILL.md`، بينما تتولى السكربتات التحضير والاستخراج والذاكرة والفحوص والإنهاء.

> **English summary:** AMS V2.1 is an AI-assistant skill for Arabic subtitle localization from SRT, ASS, and embedded MKV/MP4 text tracks. **Lite** is the default (Python 3.10+, no model deps); **Voice** is optional and runs fully offline on local ROCm audio assets. Optional v1 helpers are included for SubDL/SubSource fetching, TMDB/AniList character lookup, and video sync (`lapse`/`ffsubsync`/`alass`/`AutoSubSync`). Start with `python scripts/selftest81.py`.

---

## 1. المتطلبات

| الأداة | ضرورية؟ | لماذا |
| :--- | :--- | :--- |
| **Python 3.10+** | ضرورية | كل السكربتات الأساسية (Lite بدون مكتبات خارجية) |
| **MKVToolNix** و/أو **FFmpeg + FFprobe** | عند التعامل مع الفيديو | فحص المسارات واستخراج الترجمة النصية من `MKV/MP4` (يفضّل MKVToolNix للـ MKV وFFmpeg للـ MP4) |
| **بيئة Voice المحلية (ROCm)** | اختيارية (`--voice`) | تمييز جنس المتحدث (`M`/`F`) من الصوت محلياً أوفلاين |
| **محرك مزامنة:** `lapse` أو `ffsubsync` أو `alass` أو `AutoSubSync` | اختيارية | فقط عند استخدام أداة المزامنة `ams_sync.py` |
| **مفاتيح API:** `SubDL`، `SubSource`، `TMDB` | اختيارية | فقط عند استخدام `ams_subtitle_fetcher.py` أو `TMDB` في `metadata_fetcher.py`. **AniList لا يحتاج مفتاحاً** |
| **خط عربي مثبت** | لملفات `.ass` | لعرض العربية بشكل صحيح في المشغّل (بدون تثبيت خطوط خارجية) |

---

## 2. التثبيت والتحقق

1. انسخ مجلد `ams-localization` إلى مجلد المهارات عند مساعدك الذكي.
2. شغّل الاختبار الذاتي:
   ```powershell
   python scripts/selftest81.py
   ```
   النتيجة المتوقعة: `selftest ok`.
3. *(اختياري — للأدوات المساعدة من v1 فقط):*
   - انسخ `ams_config.example.json` إلى `ams_config.json` لضبط مسارات الأدوات الخارجية (`tools`) إن لم تكن على `PATH`.
   - للمفاتيح الاختيارية (`SubDL`، `SubSource`، `TMDB`): انسخ `api_keys.example.json` إلى `~/.ams/api_keys.json` (خارج مجلد المهارة حتى لا يُنشر)، أو استخدم متغيرات البيئة:
     `SUBDL_API_KEY`، `SUBSOURCE_API_KEY`، `TMDB_API_KEY`، `TMDB_BEARER_TOKEN`.

---

## 3. سير العمل الأساسي (`AMS V2.1`)

| # | الخطوة | الأمر |
| :--- | :--- | :--- |
| 1 | *(عند الغموض في مسارات الفيديو)* عرض المسارات | `python scripts/ams81.py tracks <VIDEO>` |
| 2 | التحضير (Lite) | `python scripts/ams81.py prepare <SRC> <CHAT> --watch` |
| 2ب | التحضير (Voice محلي أوفلاين) | `python scripts/ams81.py prepare <SRC> <CHAT> --watch --voice <VIDEO> [--track N]` |
| 2ج | *(إن بقي التحضير معلّقاً)* انتظار الجاهزية | `python scripts/ams81.py ready <W>` |
| 3 | قراءة الدخل وترجمة الدفعات | المساعد يقرأ `W/input.txt` ويكتب `W/batch_001.txt`… (`ID\|Arabic` مع `\n` بين الأدوار، 320 سطراً افتراضياً) |
| 4 | *(عند الانقطاع)* متابعة الحالة | `python scripts/ams81.py status <W>` |
| 5 | الإنهاء وفحص الجودة | `python scripts/ams81.py finish <W> --out <NEW.ar.srt\|ass>` (أو `--both`) |
| 6 | *(عند وجود تعديلات QA)* إعادة المحاولة بـ patch | `python scripts/ams81.py finish <W> --out <NEW> --patch W/fixes.ndjson` (مع `--keep ID@hash` للأسطر المتحقَّق منها) |
| 7 | اعتماد ملف مراجَع لذاكرة المسلسل | `python scripts/ams81.py approve <SRC> <FINAL.ar.ass\|srt> [--series NAME]` |
| 8 | استخراج مقترحات معجم من ملف معتمد | `python scripts/ams81.py learn <SRC.srt> <APPROVED.ar.srt> <CANDIDATES.json>` |

### خيارات مفيدة في `prepare`
- `--src-lang en|pt|ja|tr|...`: تحديد لغة المصدر (لغة الترجمة مستقلة عن لغة الصوت).
- `--sub-index N`: اختيار رقم مسار الترجمة المدمجة من مخرجات `tracks`.
- `--es REF.srt`: مرجع إسباني/برتغالي لفحوص الجنس والعدد (عند تطابق النسخة فقط).
- `--who NAMES.srt|ass`: قراءة أسماء المتحدثين من مسار آخر.
- `--glossary FILE` / `--layout FILE` / `--bundle`: تمرير معجم أو تنسيق ASS (ويُحمّل `Film.glossary.json` و`Film.layout.json` تلقائياً بجانب المصدر).
- `--series "ID"` أو `--series off`: ربط مجلدات المسلسل أو عزل التشغيل.
- `--no-rtl`: تعطيل علامات RTL التلقائية.

---

## 4. الأدوات المساعدة الاختيارية (مضافة من `v1`)

تعمل عند الطلب فقط ولا تتطلب جولة ترجمة إضافية:

| الأداة | الوظيفة | مثال |
| :--- | :--- | :--- |
| **`ams_subtitle_fetcher.py`** | جلب ترجمات من `SubDL` / `SubSource` (يتطلب مفاتيح API) | `python scripts/ams_subtitle_fetcher.py --query "<Title>" --video <Video> [--season N --episode N] --download-top 2 --with-oracle` |
| **`metadata_fetcher.py`** | جلب قائمة الشخصيات وجنسها من `AniList` (بدون مفتاح) أو `TMDB` (يتطلب مفتاحاً) | `python scripts/metadata_fetcher.py "<Title>" --year <Year>` |
| **`ams_sync.py`** | بوابة المزامنة قبل الترجمة عبر `lapse` / `ffsubsync` / `alass` / `AutoSubSync` | `python scripts/ams_sync.py <Video> <Sub.srt> [--oracle <Ref.srt>]` |

---

### مودلات وضع الصوت (`--voice`) — اختيارية

وضع **Lite** (الافتراضي) لا يحتاج أي مودلات أو كرت شاشة. أما إذا أردت تشغيل وضع **`--voice`** لتمييز جنس المتحدث (`M`/`F`) من الصوت محلياً أوفلاين، فيجب توفير **3 مودلات محلية** (بإجمالي **~3.75 GB**) داخل المجلد المحدَّد في متغير البيئة `AMS_MODELS_DIR` (الافتراضي `E:\AI_Models`):

| اسم المجلد | الوظيفة | الحجم التقريبي |
| :--- | :--- | :--- |
| `wav2vec2-age-gender` | النموذج الأساسي لتمييز الجنس/العمر (`female`/`male`/`child`) | **2.37 GB** |
| `common-voice-gender-detection` | نموذج التحقق الثاني للجنس (`female`/`male`) | **1.38 GB** |
| `pyannote-speaker-diarization-3.1` | فصل المتحدثين في وضع `turns` (يتطلب `config_local.yaml`، واختيارياً `pyannote_rocm_libs` ≈ **0.34 GB** لـ ROCm) | **10.4 MB** |

**متطلبات وتنبيهات وضع الصوت:**
- يعمل **أوفلاين بالكامل** (`HF_HUB_OFFLINE=1` و`local_files_only=True`)، ولا يحمّل المودلات من الإنترنت تلقائياً.
- لتحديد مجلد آخر غير الافتراضي، اضبط متغير البيئة قبل التشغيل:
  ```powershell
  $env:AMS_MODELS_DIR = "D:\path\to\AI_Models"
  ```
- يتطلب **GPU** (CUDA أو ROCm)؛ وضع CPU الساقط معطّل عمداً.
- إذا كانت المودلات ناقصة، يعرض `voice.py` رسالة واضحة بأسماء المجلدات المفقودة ويطلب ضبط `AMS_MODELS_DIR` أو استخدام وضع `Lite`.

---

## 5. ما تفعله المهارة في `v2.1`

- **الطول والسرعة:** تفرض حد **سطرين × 40 حرفاً مرئياً**، وتنبّه للأسطر الطويلة/السريعة مع إمكانية إعادة الصياغة عبر `--patch` (وتلميحات `~N` و`@`).
- **الاتجاه والتنسيق (`RTL` و`ASS`):**
  - تغليف كل سطر بعلامة اتجاه RTL واحدة في `SRT` و`ASS` (قابل للتعطيل عبر `--no-rtl`).
  - حفظ طبقات ASS، الرؤوس، الأنماط، التوقيتات، الأوسمة، وتكرار الطبقات المؤثرة، مع الحفاظ على موضع `{\an7-9}` وتحويله في SRT إلى `{\an8}`.
  - كسر الأسطر يتم عند فواصل العربية بدون قطع الكلمات أو إنتاج أسطر فارغة.
- **المشاهد المكررة وذاكرة المسلسلات:**
  - تُحفظ محلياً في `~/.gemini/ams-series/<key>.sqlite` (أو عبر `AMS_SERIES_HOME`).
  - في الحلقات التالية، تُعبّأ المشاهد المكررة (3 أسطر متتالية أو سطران ≥ 50 حرفاً أو جملة ≥ 45 حرفاً) تلقائياً من الذاكرة وتُحذف من `input.txt` لتوفير التوكنز.
  - أمر `approve` يحفظ النسخة المراجَعة ويجعلها أولوية فوق المسودات.
- **المعجم والمتحدثون:**
  - يدعم JSON وMarkdown table، ويعمل مع الإنجليزية واليابانية والصينية والكورية والتايلاندية والأسماء اللاتينية.
  - يقرأ أسماء المتحدثين من عمود `Name` في ASS، أو من الأقواس اليابانية مثل `（伊角）`، أو من مسار آخر عبر `--who`.
- **فحوص الجنس والعدد بالمرجع الإسباني:** مقتبسة من `v1` (`2242a004606b`) في `scripts/oracle81.py` (انظر `scripts/LICENSE-GitHub.txt`).
- **الاستهلاك والكاش:** `AMS_NO_QUOTA=1` لتعطيل قراءة الكوتا. كاش وضع Voice محلي في `~/.gemini/ams-voice-cache`.

---

## 6. ما لا تفعله المهارة (عمداً)

- لا تجري مراجعة ثانية تلقائية كاملة للمشاهد (أُزيلت لأنها تضاعف الاستهلاك).
- لا تنفّذ OCR للترجمات الصورية (مثل PGS/VobSub).
- لا تبحث أو تحمّل ترجمات تلقائياً إلا عند تشغيل `ams_subtitle_fetcher.py` صراحةً.
- لا تثبّت خطوطاً خارجية، ولا تتضمن `qa_contact_sheet.py` أو `wire_packer.py` أو `scene_review.py`.

---

## 7. محتويات المجلد

```text
SKILL.md                     تعليمات المساعد (مختصرة لتوفير التوكنز)
README.md                    هذا الملف
ams_config.example.json      قالب الإعداد للأدوات المساعدة الاختيارية
api_keys.example.json        قالب المفاتيح (يُنسخ خارج مجلد المهارة)
scripts/
  ams81.py                   المحرك الرئيسي (tracks / prepare / ready / status / finish / approve / learn)
  bridge81.py                توليد دفعات الدخل والربط
  clean81.py                 تنظيف النصوص والوسوم
  context81.py               إدارة سياق المحادثة والمراقبة
  continuity81.py            ذاكرة المسلسلات والمشاهد المكررة (SQLite)
  fit81.py                   ضبط الطول وتلميحات ~N
  guard81.py                 فحوص الجودة العربية والإملاء والقيود
  layout81.py                قراءة وحفظ تنسيق ASS
  media81.py                 فحص واستخراج المسارات عبر MKVToolNix/FFmpeg
  meter81.py                 قياس الكوتا المحلي
  oracle81.py                فحوص الجنس والعدد بالمرجع الإسباني (MIT)
  selftest81.py              الاختبار الذاتي
  sense81.py                 إشارات السياق والأسماء والمتحدثين
  LICENSE-GitHub.txt         رخصة MIT للأجزاء المقتبسة
  audio/                     عامل وضع Voice المحلي أوفلاين
    audio81.py, backend.py, job.py, voice.py
  ams_common.py              مكتبة مشتركة للأدوات الاختيارية من v1
  ams_subtitle_fetcher.py    جلب الترجمات من SubDL/SubSource (اختياري)
  metadata_fetcher.py        جلب الشخصيات من AniList/TMDB (اختياري)
  ams_sync.py                بوابة المزامنة lapse/ffsubsync/alass/AutoSubSync (اختياري)
```

---

## 8. بعد أي تعديل

شغّل دائماً:
```powershell
python scripts/selftest81.py
```
إذا ظهر غير `selftest ok`، فالتعديل كسر سلوكاً أساسياً.

---

## الحقوق

أجزاء فحص الجنس والعدد الإسبانية مقتبسة من [9jfcc/ams-localization](https://github.com/9jfcc/ams-localization) عند الكوميت `2242a004606b` (رخصة MIT — انظر `scripts/LICENSE-GitHub.txt`). النسخة القديمة `v1` ما زالت محفوظة في سجل Git عند الكوميت نفسه.
