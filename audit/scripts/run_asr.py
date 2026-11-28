#!/usr/bin/env python3
"""Transcribe lesson audio with word timestamps (faster-whisper), save JSON to /tmp/asr."""
import json, os, sys, time
from faster_whisper import WhisperModel

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "/tmp/asr"
os.makedirs(OUT, exist_ok=True)
model_name = sys.argv[1]           # label e.g. small
model_path = sys.argv[2]           # local snapshot dir (no network)
lessons = [int(x) for x in sys.argv[3:]]

t0 = time.time()
model = WhisperModel(model_path, device="cpu", compute_type="int8", cpu_threads=8, local_files_only=True)
print(f"model {model_name} loaded in {time.time()-t0:.1f}s", flush=True)
for n in lessons:
    wav = f"{ROOT}/audio/intermediate/Lesson{n:02d}_1.mp3"
    out = f"{OUT}/L{n:02d}_1_{model_name}.json"
    t1 = time.time()
    segments, info = model.transcribe(
        wav, language="zh", beam_size=1, word_timestamps=False, vad_filter=True, condition_on_previous_text=False,
        vad_parameters=dict(min_silence_duration_ms=300),
        initial_prompt="以下是香港粵語日常對話的逐字稿，使用繁體中文書寫。",
    )
    segs = []
    for s in segments:
        segs.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text,
                     "words": [{"w": w.word, "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)} for w in (s.words or [])]})
    json.dump({"model": model_name, "lesson": n, "duration": info.duration, "segments": segs}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"L{n:02d} done: {len(segs)} segs, audio {info.duration:.0f}s, took {time.time()-t1:.0f}s -> {out}", flush=True)
print("ALL DONE", flush=True)
