#!/usr/bin/env python3
"""Chunked, prompt-biased ASR for numbered vocabulary recordings, with word timestamps.

The recording reads '一, 日, 二, 今日, ...' (including decimal sub-items). Word times are the ground truth
for anchors; long-segment interpolation is not. Uses the local faster-whisper base/small snapshot, no network.

Usage:
  python3 tools/asr_lists.py --course beginner --section 2 --out audit/asr-vocab-beginner 1 2 3
  python3 tools/asr_lists.py --course intermediate --section 2 --out /tmp/vocab 1
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from render import default_course, load_courses  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lessons", nargs="+", type=int)
    ap.add_argument("--course")
    ap.add_argument("--section", type=int, default=2)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="base", choices=["base", "small"])
    ap.add_argument("--chunk-seconds", type=int, default=28)
    ap.add_argument("--threads", type=int, default=6)
    a = ap.parse_args()
    course = default_course()
    if a.course:
        course = next(c for c in load_courses()["courses"] if c["id"] == a.course)
    model_path = sorted(glob.glob(os.path.expanduser(f"~/.cache/huggingface/hub/models--Systran--faster-whisper-{a.model}/snapshots/*")))
    if not model_path:
        sys.exit(f"no local faster-whisper-{a.model} snapshot")
    from faster_whisper import WhisperModel
    model = WhisperModel(model_path[-1], device="cpu", compute_type="int8", cpu_threads=a.threads, local_files_only=True)
    os.makedirs(a.out, exist_ok=True)
    for n in a.lessons:
        data = json.load(open(os.path.join(ROOT, course["data_dir"], f"ch{n:02d}.json"), encoding="utf-8"))
        entries = [v[0] if isinstance(v, list) else v for v in data.get("vocab", [])]
        if not entries:
            print(f"L{n:02d}: no vocab entries", flush=True)
            continue
        wav = os.path.join(ROOT, course["audio_dir"], f"Lesson{n:02d}_{a.section}.mp3")
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav],
                                   capture_output=True, text=True).stdout.strip())
        words = []
        t0 = time.time()
        with tempfile.TemporaryDirectory(prefix="asr-list-") as tmp:
            chunk = os.path.join(tmp, "chunk.wav")
            for start in range(0, int(dur), a.chunk_seconds):
                idx = int(start / dur * len(entries))
                prompt = " ".join(entries[max(0, idx - 8):idx + 50])[:220]
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start), "-t", str(a.chunk_seconds),
                                "-i", wav, "-ar", "16000", "-ac", "1", chunk], check=True)
                segs, _ = model.transcribe(chunk, language="zh", beam_size=1, vad_filter=False, word_timestamps=True,
                                           initial_prompt=prompt, condition_on_previous_text=False,
                                           repetition_penalty=1.2, compression_ratio_threshold=2.0)
                for sg in segs:
                    for w in sg.words or []:
                        if w.word.strip():
                            words.append({"w": w.word.strip(), "s": round(start + float(w.start), 2),
                                          "e": round(start + float(w.end), 2), "p": round(float(w.probability), 3)})
        out = os.path.join(a.out, f"L{n:02d}_{a.section}_{a.model}.json")
        json.dump({"model": a.model, "lesson": n, "section": "vocab", "duration": dur, "words": words},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(f"L{n:02d}_{a.section}: {len(words)} words, audio {dur:.0f}s, took {time.time() - t0:.0f}s -> {out}", flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
