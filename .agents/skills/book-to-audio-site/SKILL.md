---
name: book-to-audio-site
description: Build data-driven, point-reading textbook websites from a PDF plus segmented audio. Use when converting scanned books or language textbooks with LessonNN_K.mp3 files into lesson pages with aligned source/translation/romanization, click-to-seek sentences or vocabulary, hidden audio players, continuous playback, global single-audio behavior, tables, and automated QA. Triggers include PDF+audio教材数字化, 点读课本, 三语对照, 逐句/逐词锚定, 音频时间戳对齐.
---

# Book to Audio Site

Turn a PDF and segmented audio into a static, data-driven point-reading textbook site. Keep content in JSON, render every lesson from one template, and treat audio alignment as a measurable pipeline rather than manual guessing.

## Input contract

Confirm these before extraction:

- Source PDF and page-to-lesson mapping.
- Audio files and section mapping, e.g. `LessonNN_1.mp3` = lesson text, `_2` = vocabulary, `_3` = difficult words, `_4` = extra vocabulary, `_5` = phonetic drills.
- Source language, translation language, script, and romanization profile.
- Whether the recording reads reference tables, notes, or only the main entries.

If mapping is ambiguous, ask once. Do not invent timestamps for audio that does not exist.

## Workflow

### 1. Scaffold or adopt the project

```bash
python3 scripts/init_book.py /path/to/new-book --title "教材名" --language zh-Hant
```

Use this layout:

```text
book.json
source/                 # PDF and OCR intermediates
audio/LessonNN_K.mp3
lessons/chNN.json       # single content source
asr/LNN_K.json          # optional, usually gitignored
work/                   # archived ASR/OCR/patches/logs for audit
site/                   # generated output
```

For an existing project, migrate content into the schema in `references/schema.md` before fixing styles. Do not maintain a legacy HTML path and a new JSON path indefinitely.

### 2. Extract and normalize content

- Extract PDF text/OCR into per-lesson JSON. Preserve raw OCR separately for audit.
- Treat OCR as untrusted: fix garbled characters, duplicated lines, broken speaker labels, and impossible punctuation against the audio and page images.
- Store `blocks[].source` and `blocks[].translation` separately. Never copy the source into the translation field.
- Generate readings deterministically. For Cantonese, run:

```bash
python3 scripts/romanize_yale.py --book . --lesson 1 --write
```

For another language, implement the same contract: produce `blocks[].reading` as `[[text, reading], ...]` and fill table reading overrides. Keep pronunciation context-sensitive; single-character overrides must not hijack unrelated words.

### 3. Transcribe audio with prompt bias

Use `scripts/asr_transcribe.py`. Prefer a local model path in proxy-restricted environments.

```bash
python3 scripts/asr_transcribe.py \
  --audio audio/Lesson01_2.mp3 --output asr/L01_2.json \
  --model-path /path/to/faster-whisper-small --language zh \
  --prompt-file asr/prompt_L01_2.txt --vad

# Long or repetitive list audio: chunk it.
python3 scripts/asr_transcribe.py \
  --audio audio/Lesson01_5.mp3 --output asr/L01_5.json \
  --model-path /path/to/faster-whisper-small --language zh \
  --prompt-items-file asr/items_L01_5.txt --chunk-seconds 28
```

Rules learned from production:

- Do not assume `language="yue"` works. A small model returned zero segments for Cantonese with `yue`; `zh` plus a Cantonese prompt worked.
- Feed the entry list as the prompt so proper names and textbook wording survive ASR.
- Use `repetition_penalty=1.2` and `compression_ratio_threshold=2.0` for list audio.
- Chunk long phonetic/vocabulary audio into 28-second windows with a local prompt window.
- Keep word timestamps; sentence-only timestamps are too coarse for word-level point reading.

See `references/asr-alignment.md` for ordinal, silence, and fallback details.

### 4. Align sentences and list entries

```bash
# Lesson dialogue blocks.
python3 scripts/align_audio.py --book . --lesson 1 \
  --asr asr/L01_1.json --section lesson

# Vocabulary / difficult / extra / phonetic.
python3 scripts/align_audio.py --book . --lesson 1 \
  --asr-dir asr --section all
```

The aligner:

- Matches the known script against the ASR character stream.
- Snaps starts to silence onsets.
- Uses ordinal labels, including decimal sub-labels such as `22.1`.
- Claims silence bursts per entry and gives unmatched entries the unclaimed bursts between matched neighbours.
- Rejects low-confidence matches that are far from the section median.
- Supports two independent phonetic anchors per row: character and example word.

Persist exceptions:

```json
{
  "no_audio": {"extra": [5], "phonetic": []},
  "time_overrides": {
    "vocab": {"31": null},
    "extra": {"1": {"5": [70.77, 72.9]}}
  }
}
```

Never force an anchor for a reference table or entry the recording does not read.

### 5. Render one template

```bash
python3 scripts/render_site.py . --output site
```

The bundled template provides:

- Rem-based type scale, ruby annotations, semantic tables, container-query stacked layout.
- Hidden audio elements; no visible player or play buttons.
- Click/keyboard point reading with continuous playback; Space pauses/resumes the focused target without losing its position.
- Global single-audio behavior and a persistent SVG play/pause button that resumes the last clip.
- Active sentence/row/cell highlight with auto-scroll, a manual-scroll guard, and a floating locate-current-playback button.

Change `assets/site.css`, `assets/site.js`, or `assets/site-template.html` once; re-render all lessons.

### 6. Validate and browser-test

```bash
python3 scripts/validate_book.py . --html site --strict
```

Then verify in a real browser:

- Click a sentence, a vocabulary row, and both cells of a phonetic row.
- Confirm continuous playback and that starting another clip pauses the previous one.
- Confirm the active item highlights and scrolls into view.
- Test narrow width, keyboard Tab/Enter, and 200% zoom.
- Use a Range-capable server for seek testing; Python's basic `http.server` is not sufficient.
- Do not treat background-tab muted-media auto-pause as an application failure.

Run the full checklist in `references/qa-checklist.md` before delivery.

### 7. Archive audit artifacts

Preserve the files future maintainers need to check the work:

- Final ASR JSON with word timestamps and silence bursts.
- OCR/transcript sources and pre-fix content snapshots.
- Content patches, alignment reports, and reproduction scripts.
- A `work/manifest.json` describing provenance, model, language, file patterns, and the current source of truth.

Do not archive temporary WAV chunks, duplicate test outputs, or failed experiments unless they document a non-obvious failure. Keep large source PDFs in an ignored source directory and reference them from the manifest instead of duplicating them.

## Non-negotiable rules

- Do not hand-edit generated lesson HTML as the source of truth.
- Do not render three languages as independent full-width lines; align readings with ruby or an equivalent per-token mechanism.
- Do not index a string as if it were a `[word, reading]` list.
- Do not hardcode table headers independently of row shape.
- Do not auto-stop after each entry unless the user explicitly asks.
- Do not fabricate timestamps for unread audio.
- Do not claim browser success from static checks alone.

## Resources

- `scripts/init_book.py` — scaffold a book project.
- `scripts/romanize_yale.py` — Cantonese Yale profile; replace for other languages.
- `scripts/asr_transcribe.py` — prompt-biased, chunked ASR with word timestamps.
- `scripts/align_audio.py` — sentence/list/phonetic alignment engine.
- `scripts/render_site.py` — single-template static site renderer.
- `scripts/validate_book.py` — data/audio/timing/HTML validator.
- `assets/site.css`, `assets/site.js`, `assets/site-template.html` — proven site template.
- `references/case-study.md` — real golden cases and failure modes.
- `references/schema.md` — data model and field rules.
- `references/asr-alignment.md` — ASR and alignment recipes.
- `references/qa-checklist.md` — release gates.
