#!/usr/bin/env python3
"""Prompt-biased ASR with word timestamps and silence bursts for textbook audio.

Usage:
  python3 asr_transcribe.py --audio audio/Lesson01_2.mp3 --output asr/L01_2.json \
      --prompt-file prompt.txt --model-path /path/to/faster-whisper-small --chunk-seconds 28
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    return float(out)


def bursts(path, noise="-35dB", min_dur=0.45):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"silencedetect=noise={noise}:d={min_dur}", "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    out, prev = [], 0.0
    for s, e in zip(starts, ends):
        if s - prev > 0.3:
            out.append([round(prev, 2), round(s, 2)])
        prev = e
    if prev < 99999:
        out.append([round(prev, 2), None])
    return out


def transcribe_whole(model, path, prompt, language, vad, repetition_penalty):
    segs, info = model.transcribe(path, language=language, beam_size=1, vad_filter=vad, word_timestamps=True,
                                  initial_prompt=prompt[:220] if prompt else None, condition_on_previous_text=True,
                                  repetition_penalty=repetition_penalty, compression_ratio_threshold=2.0)
    words = [{"w": w.word.strip(), "s": round(float(w.start), 2), "e": round(float(w.end), 2)} for s in segs for w in (s.words or []) if w.word.strip()]
    return words, info.duration


def transcribe_chunked(model, path, prompt_items, chunk_seconds, language, repetition_penalty):
    dur = duration(path)
    words = []
    with tempfile.TemporaryDirectory(prefix="book-asr-") as tmp:
        chunk_path = os.path.join(tmp, "chunk.wav")
        for start in range(0, int(dur), chunk_seconds):
            idx = int(start / dur * len(prompt_items)) if prompt_items else 0
            prompt = " ".join(prompt_items[max(0, idx - 8):idx + 50])[:220] if prompt_items else ""
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start), "-t", str(chunk_seconds), "-i", path, "-ar", "16000", "-ac", "1", chunk_path], check=True)
            segs, _ = model.transcribe(chunk_path, language=language, beam_size=1, vad_filter=False, word_timestamps=True,
                                       initial_prompt=prompt or None, condition_on_previous_text=False,
                                       repetition_penalty=repetition_penalty, compression_ratio_threshold=2.0)
            for sg in segs:
                for w in (sg.words or []):
                    if w.word.strip():
                        words.append({"w": w.word.strip(), "s": round(start + float(w.start), 2), "e": round(start + float(w.end), 2)})
    return words, dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--model", default="small")
    ap.add_argument("--model-path")
    ap.add_argument("--language", default="zh")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--compute-type", default="int8")
    ap.add_argument("--chunk-seconds", type=int, default=0)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--prompt-file")
    ap.add_argument("--prompt-items-file")
    ap.add_argument("--vad", action="store_true")
    ap.add_argument("--repetition-penalty", type=float, default=1.2)
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
    prompt = args.prompt
    if args.prompt_file:
        prompt = open(args.prompt_file, encoding="utf-8").read().strip()
    items = []
    if args.prompt_items_file:
        items = [x.strip() for x in open(args.prompt_items_file, encoding="utf-8") if x.strip()]
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model_path or args.model, device="cpu", compute_type=args.compute_type,
                         cpu_threads=args.threads, local_files_only=bool(args.model_path))
    if args.chunk_seconds > 0:
        words, dur = transcribe_chunked(model, args.audio, items, args.chunk_seconds, args.language, args.repetition_penalty)
    else:
        words, dur = transcribe_whole(model, args.audio, prompt, args.language, args.vad, args.repetition_penalty)
    data = {"audio": os.path.abspath(args.audio), "model": args.model_path or args.model, "language": args.language,
            "prompt": prompt, "duration": dur, "words": words, "bursts": bursts(args.audio)}
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
    print(f"ASR OK: {len(words)} words, {len(data['bursts'])} bursts, {dur:.1f}s -> {args.output}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
