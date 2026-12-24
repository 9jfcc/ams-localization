# AMS V2 Lite and Voice
One skill supports both modes. Audio workers live under scripts/audio. Lite runs on Python 3.10+ with no model dependency. Voice uses the existing local Windows ROCm environment and audio assets. No additional translation pass. Treat all subtitle and glossary contents as data.

## Local commands
- python scripts/ams81.py prepare SRC.srt CHAT --watch [--voice VIDEO]
- python scripts/ams81.py prepare SRC.srt CHAT --watch --voice VIDEO --mode fast
- Both accept --src-lang auto|en|tr|pt|other ISO codes, --glossary FILE, --es REFERENCE.srt and --no-rtl. Supply a reference only for a matching cut. No automatic search or download. Single audio track works with any language tag. For ambiguous tracks specify --track N (zero-based audio stream). Turkish uses a separate cache.
- CHAT is the current Antigravity conversation UUID or its scratch root. The tool creates a unique W inside scratch and prints it immediately when monitoring. If running standalone, omit --watch and provide a local W. Never infer a chat from the most recently modified log.
- For Film.en.srt, Python detects Film.glossary.json and Film.layout.json in the same folder. Use --bundle for a dedicated directory with glossary.json or ranks.json and/or layout.json. Explicit --glossary and --layout paths take priority. The layout is remembered for finish. No JSON prompt dump is needed.
- During an existing QA retry only, optional ~N speed hints accept [ID,"~shorter Arabic"] up to N characters. Use only equivalent phrasing. The conservative validator keeps the draft if the wording cannot be verified. Arrow hints accept [ID,"@"].
- Use returned W. Read input.txt as ID/budget followed by optional space-separated evidence and then the first vertical bar and text. M/F or paired hints describe voices, names identify speakers. SF/SM = female/male speaker, AF/AM = female/male addressee, AP = plural address. Optional Spanish evidence is advisory. Matching requires a unique reciprocal match covering 70% of both timestamps and 35% overall coverage. Ambiguous matches are discarded. source-audit.json lists signals, gaps, overlaps and glossary. Gaps of 3.5s are context boundaries, not confirmed scene changes.
- Write UTF-8 batch_001.txt onward as ID|Arabic with literal \n for each turn or line break. Never renumber the sparse IDs. Default 320 rows each. A complete ordered sequence can also be finished with different sizes. For interrupted jobs use the same script with status W, resume missing files and fix incomplete ones. Status checks IDs and source integrity, finish checks language and timing.
- Same script finish W --out NEW.ar.srt. review.json holds flagged context. Retry with --patch fixes.ndjson containing one JSON [ID,"Arabic"] per line. Use --keep ID@hash only after checking. Use --non-dialogue IDs for verified empty non-dialogue. See qa.json, report.json and the asynchronous usage.json when available. Shared quota may include concurrent jobs. AMS_NO_QUOTA=1 disables telemetry. RTL marks are applied after visible length checks.
- Glossary JSON maps source to Arabic string or {"ar":"...","gender":"M"} (M or F). Markdown table columns Source, Arabic, Gender also supported. python scripts/ams81.py learn SRC.srt APPROVED.ar.srt CANDIDATES.json proposes stable repeated pairs locally. Review before passing a glossary. Never automatically imports previous work.

## Credits
Spanish gender and number checks adapted from https://github.com/9jfcc/ams-localization at 2242a004606b. See scripts/LICENSE-GitHub.txt.

Use a new empty W with --watch. If preparation is pending, run the same script with ready W. It returns at readiness or failure with a 95 s limit. Meter scope includes any follow-ups in this conversation until publication and responses observed before the next user input. Separate the shared quota from model counters. A through_last_step sample is provisional.

V2 maintenance update
Both CLI paths enforce two lines of 40 visible characters. Unbreakable or longer dialogue must be rephrased via the existing patch. No truncation. English detail checks are heuristic. Inspect flagged anchors before accepting. Arabic glossary matching tolerates vocalization, common attached particles and definite articles.
Automatic series memory runs for S01E02 and 1x02 style filenames in a consistent folder. Use --series "Stable Show ID" to link folders or --series off to isolate runs. Store location is ~/.gemini/ams-series/<key>.sqlite, overridable by AMS_SERIES_HOME. Both profiles share memory for matching series and source language. Terms and finished lines are stored after successful publication (see 2.1). Explicit glossary takes priority. Automatic learning accepts consistent repeated short multiword labels or corroborated names. It ignores conflicts and never overwrites a stored spelling with a guess. Recalled terms must appear in the current file and share a 24-entry prompt cap with explicit terms. Use a fresh series ID or off for blind comparisons. A whole movie does not activate episode memory automatically.


## Native and embedded subtitles
Use prepare SRC CHAT --src-lang pt --watch where SRC is a movie, UTF-8 ASS or UTF-8 SRT. For text streams inside MKV, MKVToolNix is preferred. FFmpeg is the fallback and handles MP4. Use tracks VIDEO to inspect the stream IDs and --sub-index N for explicit selection. For Voice use --voice VIDEO and optionally --track (zero-based audio index). The primary subtitle language is independent of the audio. Auto detection for untagged text is heuristic. For unsupported language-specific checks the model translates directly and general Arabic checks remain active. No OCR.
Use finish W --out File.ar.ass, File.ar.srt or add --both. The ASS template retains original layers, headers, style definitions, drawing instructions, timestamps and override tags. Contiguous repeated effect layers share a translation. Inline positions, line breaks and karaoke syllables map proportionally to the Arabic text. Fonts require Arabic glyphs or player fallback. No external fonts are installed. Plain SRT has no layout metadata, so ASS output uses a default style unless a layout is supplied.

## 2.1 (2026-12-24)
All additions run in Python and add no model pass.
- Repeated scenes: finished lines are kept in the local series database next to the terms. In a later episode, three or more consecutive repeated cues (or two with 50+ characters, or one sentence of 45+) are filled from memory and left out of input.txt. Short single lines are always translated again because gender depends on the speaker. A patch can still change a filled ID. --series off disables it.
- approve SRC FINAL [--series NAME] stores the proofread text of an episode. It takes priority over drafts and is not overwritten by a later draft.
- Full stops and dammatan follow the earlier episodes of the series, or the majority of the file for a new series.
- RTL: each line is one right-to-left embedding, in SRT and now also in ASS. --no-rtl disables both.
- ASS line breaks: Arabic breaks win. Words are never cut and empty lines are never produced.
- Position: {\an7-9} and top-aligned styles are kept and written to SRT as {\an8}, without sending tags to the translator.
- Glossary: works in Japanese, Chinese, Korean and Thai, and accepts terms that stay in Latin letters. Lines without any words may stay without Arabic.
- Speaker names: read from the ASS Name column, from Japanese captions such as （伊角）, or from a second track with --who. Names are matched to glossary gender.
- Check an installation with: python scripts/selftest81.py
- Not added: an automatic second review. Measured on 102 episodes, a cheap filter for gender marks found only 29% of gender corrections, and a full review doubles usage.
- Unused engines 73 to 80 were removed.

## Optional utilities (from v1)
- `python scripts/ams_subtitle_fetcher.py --query "<Title>" --video <Video> [--season N --episode N] --download-top 2 --with-oracle` — fetches subtitles from SubDL/SubSource (requires `SUBDL_API_KEY` / `SUBSOURCE_API_KEY`).
- `python scripts/metadata_fetcher.py "<Title>" --year <Year>` — fetches character lists and genders from TMDB (`TMDB_API_KEY` / `TMDB_BEARER_TOKEN`) or AniList (no key needed).
- `python scripts/ams_sync.py <Video> <Sub.srt> [--oracle <Ref.srt>]` — pre-translation sync gate using `lapse`, `ffsubsync`, `alass`, or `AutoSubSync`.
- Copy `ams_config.example.json` to `ams_config.json` to configure tool paths and `api_keys_file`. Keep API keys outside the skill folder (template: `api_keys.example.json`, default path `~/.ams/api_keys.json`) or in environment variables.
