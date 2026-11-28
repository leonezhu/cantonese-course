#!/usr/bin/env python3
"""Transcribe lesson recordings with faster-whisper (local model, no network) for ASR alignment.

Same settings as the archived intermediate run (audit/scripts/run_asr.py): language zh with a Cantonese
prompt, beam 1, VAD, segment-level timestamps. Output JSON is consumed by tools/align.py.

Usage:
  python3 tools/asr.py --course advanced 1 2 3            # audio-advanced/Lesson01_1.mp3 -> audit/asr-advanced/L01_1_small.json
  python3 tools/asr.py --section 2 --out /tmp/asr 7 8     # vocab track of lessons 7-8 (default course)
"""
import argparse
import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from render import default_course, load_courses  # noqa: E402

MODEL_GLOB = "~/.cache/huggingface/hub/models--Systran--faster-whisper-small/snapshots/*"
PROMPT = "以下是香港粵語日常對話的逐字稿，使用繁體中文書寫。"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lessons", nargs="+", type=int)
    ap.add_argument("--course", help="course id from data/courses.json (default: first course)")
    ap.add_argument("--section", type=int, default=1, help="audio track index K in LessonNN_K.mp3 (default 1 = 課文)")
    ap.add_argument("--out", help="output dir (default audit/asr for the default course, else audit/asr-<course id>)")
    ap.add_argument("--model-path", help="local faster-whisper snapshot dir (default: cached Systran/small)")
    ap.add_argument("--model-name", default="small")
    ap.add_argument("--prompt", default=PROMPT)
    ap.add_argument("--words", action="store_true", help="word-level timestamps (needed for accurate list anchors)")
    a = ap.parse_args()

    course = default_course()
    if a.course:
        course = next(c for c in load_courses()["courses"] if c["id"] == a.course)
    out_dir = a.out or os.path.join(ROOT, "audit", "asr" if course["id"] == "intermediate" else f"asr-{course['id']}")
    os.makedirs(out_dir, exist_ok=True)
    model_path = a.model_path or sorted(glob.glob(os.path.expanduser(MODEL_GLOB)))
    if not model_path:
        sys.exit("no local faster-whisper model; pass --model-path")
    model_path = model_path[-1]

    from faster_whisper import WhisperModel
    t0 = time.time()
    model = WhisperModel(model_path, device="cpu", compute_type="int8", cpu_threads=8, local_files_only=True)
    print(f"model {a.model_name} loaded in {time.time() - t0:.1f}s -> {out_dir}", flush=True)
    for n in a.lessons:
        src = os.path.join(ROOT, course["audio_dir"], f"Lesson{n:02d}_{a.section}.mp3")
        if not os.path.exists(src):
            print(f"L{n:02d}_{a.section}: missing {src}", flush=True)
            continue
        out = os.path.join(out_dir, f"L{n:02d}_{a.section}_{a.model_name}.json")
        t1 = time.time()
        segments, info = model.transcribe(
            src, language="zh", beam_size=1, word_timestamps=a.words, vad_filter=True, condition_on_previous_text=False,
            vad_parameters=dict(min_silence_duration_ms=300), initial_prompt=a.prompt,
        )
        segs = [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text,
                 "words": [{"w": w.word, "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)} for w in (s.words or [])]}
                for s in segments]
        json.dump({"model": a.model_name, "lesson": n, "duration": info.duration, "segments": segs}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(f"L{n:02d}_{a.section} done: {len(segs)} segs, audio {info.duration:.0f}s, took {time.time() - t1:.0f}s -> {out}", flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
