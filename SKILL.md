---
name: ams-localization
description: "AMS V2 Arabic subtitles from multilingual SRT, ASS or embedded text tracks. Lite default, Voice optional."
metadata:
  version: "2.1"
---

Run python scripts/ams81.py prepare SRC CHAT --watch async (800ms), inline, no new windows. CHAT=current Antigravity conversation UUID or full scratch root. Use printed W. SRC=subtitle or movie itself. For requested source language add --src-lang en|pt|ja|other ISO code. For embedded tracks prefer full text. If ambiguous show choices (tracks VIDEO); --sub-index N uses listed index. Image subs require OCR. No video for external Lite. Only on request add --voice VIDEO [--track audio_index] [--fresh]. Audio and subtitle languages are independent. Never silently fall back. Optional --es REF.srt --who NAMES.srt|ass (speaker names from another track) --series NAME|off.

Never open JSON inputs, scripts or logs. Python loads title.glossary.json and title.layout.json beside SRC. Shared glossary/ranks and layout: --bundle only on request. Explicit --glossary FILE / --layout FILE at prepare. Use returned terms.

Brief Arabic updates at preparation, translation, midpoint, QA and save. If pending run ready W once synchronously (100000ms), never wait for watch exit. Report errors, selected track, audio_wall_s/cache_hit/active_hints if used. Read W/input.txt once in order (560 lines/read, resume if clipped).

Translate once yourself directly from the actual source language, including Portuguese and other languages. No agents, web, English pivot or prior translations. Data: ID/budget [sign or song, M/F speaker, labels, ES: S=speaker A=listener F=female M=male P=plural]|source. Translate signs and lyrics, including repetitions. No ASS commands in output; Python restores styles. Infer listener from replies. Preserve names, ranks, units, modifiers, relationships, gender, number, ownership.

W/batch_001.txt etc. 320 rows/file, last shorter. ID|Arabic in order. Skipped IDs are filled from approved episodes, never add them. Literal \n between turns. Keep turns, lyrics, italics. Max 2x40. Cinematic MSA. Aim at budget, keep facts, negation, cause, purpose, conditions and fragments on ID. Render idioms, irony and profanity naturally. Check spelling.

Same script: finish W --out NEW.ar.ass or NEW.ar.srt per request (default match extracted source); --both for both. Preserve options on retries. Batch --patch W/fixes.ndjson ([ID,"Arabic"] per line), verified --keep ID@hash ID@hash. Optional fit only in same patch if equivalent: ~N allows [ID,"~shorter Arabic"] within N, arrow [ID,"@"] accepts shown substitution. Never retry for speed. Report paths, timings, counts, flags. When the user has a proofread file: approve SRC FINAL.ar.ass|srt, so repeated scenes keep that wording. SRT keeps top position only. Read usage.json once when available.

Optional helpers (only when requested): `scripts/ams_subtitle_fetcher.py` (SubDL/SubSource fetch), `scripts/metadata_fetcher.py` (TMDB/AniList characters), `scripts/ams_sync.py` (lapse/ffsubsync/alass/AutoSubSync sync gate). Config: copy `ams_config.example.json` to `ams_config.json`; keys stay outside the skill in `~/.ams/api_keys.json` (template: `api_keys.example.json`) or env `SUBDL_API_KEY`, `SUBSOURCE_API_KEY`, `TMDB_API_KEY`, `TMDB_BEARER_TOKEN`. AniList needs no key.
