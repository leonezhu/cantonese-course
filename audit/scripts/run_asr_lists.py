#!/usr/bin/env python3
"""Transcribe the list-style section audio (vocab / difficult / extra / phonetic) with the entry list as a
prompt so the transcript follows the book's wording, then align entries to speech bursts.

  python3 /tmp/asr/run_asr_lists.py 7 1 2 ...        # writes /tmp/asr/L07_2.json ... and prints alignment stats
"""
import difflib
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from render import normalize_data  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "/tmp/asr"
MODEL = os.path.expanduser("~/.cache/huggingface/hub/models--Systran--faster-whisper-small/snapshots/536b0662742c02347bc0e980a01041f333bce120")
NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def load(n):
    return normalize_data(json.load(open(f"{ROOT}/data/intermediate/ch{n:02d}.json", encoding="utf-8")))


def prompt_for(data, key):
    if key == "vocab":
        return " ".join(v[0] for v in data["vocab"])
    if key == "difficult":
        return " ".join(v[0] if isinstance(v, list) else v for v in data["difficult"])
    if key == "extra":
        return " ".join(t + " " + " ".join(r[0] for r in rows) for t, rows in data["extra"])
    return " ".join(t + " " + " ".join((it[0] + " " + (it[1] if len(it) > 1 else "")) for it in rows) for t, rows in data["phonetic"])


def bursts(path, noise="-35dB", d=0.45):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"], capture_output=True, text=True).stderr
    ss = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    se = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    out, prev = [], 0.0
    for s, e in zip(ss, se):
        if s - prev > 0.3:
            out.append([round(prev, 2), round(s, 2)])
        prev = e
    if prev < 99999:
        out.append([round(prev, 2), None])
    return out


def transcribe_chunked(model, wav, prompt_items, chunk_sec=28):
    """Transcribe long list audio in independent chunks with a local prompt (avoids repetition loops)."""
    dur = float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",wav],capture_output=True,text=True).stdout.strip())
    words=[]
    for start in range(0, int(dur), chunk_sec):
        idx=int(start/dur*len(prompt_items))
        prompt=" ".join(prompt_items[max(0,idx-8):idx+50])[:220]
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-ss",str(start),"-t",str(chunk_sec),"-i",wav,"-ar","16000","-ac","1","/tmp/asr/_chunk.wav"],check=True)
        segs,_=model.transcribe("/tmp/asr/_chunk.wav", language="zh", beam_size=1, vad_filter=False, word_timestamps=True,
                                initial_prompt=prompt, condition_on_previous_text=False, repetition_penalty=1.2, compression_ratio_threshold=2.0)
        for sg in segs:
            for w in (sg.words or []):
                if w.word.strip(): words.append({"w":w.word.strip(),"s":round(start+float(w.start),2),"e":round(start+float(w.end),2)})
    return words, dur


def main(argv):
    lessons = [int(x) for x in argv]
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=int(os.environ.get("ASR_THREADS", "4")), local_files_only=True)
    for n in lessons:
        data = load(n)
        for key, idx in (("vocab", 2), ("difficult", 3), ("extra", 4), ("phonetic", 5)):
            out = f"{OUT}/L{n:02d}_{idx}.json"
            if os.path.exists(out):
                print(f"skip {out}", flush=True)
                continue
            wav = f"{ROOT}/audio/Lesson{n:02d}_{idx}.mp3"
            prompt = prompt_for(data, key)
            t0 = time.time()
            if key == "phonetic":
                items = [t + " " + " ".join((it[0] + " " + (it[1] if len(it) > 1 else "")) for it in rows) for t, rows in data["phonetic"]]
                words, dur = transcribe_chunked(model, wav, items)
            else:
                segs, info = model.transcribe(wav, language="zh", beam_size=1, vad_filter=True, word_timestamps=True, initial_prompt=prompt[:220],
                                              condition_on_previous_text=True, repetition_penalty=1.2)
                words = [{"w": w.word.strip(), "s": round(float(w.start), 2), "e": round(float(w.end), 2)} for s in segs for w in (s.words or []) if w.word.strip()]
                dur = info.duration
            b = bursts(wav)
            json.dump({"lesson": n, "section": key, "prompt": prompt, "words": words, "bursts": b},
                      open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"L{n:02d}_{key}: {len(words)} words, {len(b)} bursts, audio {dur:.0f}s, took {time.time() - t0:.0f}s", flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
