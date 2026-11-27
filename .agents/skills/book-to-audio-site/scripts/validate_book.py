#!/usr/bin/env python3
"""Validate a book project's data, timings, audio files, and optionally rendered HTML.

Usage:
  python3 validate_book.py <book-dir> [--html site] [--strict]
"""
import argparse
import glob
import json
import os
import re
import sys

REQUIRED_SECTIONS = ("lesson", "vocab", "difficult", "extra", "phonetic")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def source_of(block):
    return block.get("source", block.get("cn", block.get("text", "")))


def translation_of(block):
    return block.get("translation", block.get("md", ""))


def check_times(name, times, count, errors, warnings, no_audio=False):
    if no_audio:
        return
    if not isinstance(times, list) or len(times) != count:
        errors.append(f"{name}: times length {len(times) if isinstance(times, list) else 'n/a'} != {count}")
        return
    last = -1.0
    for i, t in enumerate(times):
        if t is None:
            warnings.append(f"{name}[{i}]: untimed")
            continue
        if not isinstance(t, list) or not t or not isinstance(t[0], (int, float)):
            errors.append(f"{name}[{i}]: invalid timing {t!r}")
            continue
        if t[0] < last - 0.01:
            errors.append(f"{name}[{i}]: start {t[0]} goes backwards from {last}")
        last = max(last, t[0])


def validate(book_dir, html_dir=None):
    errors, warnings = [], []
    book_path = os.path.join(book_dir, "book.json")
    if not os.path.exists(book_path):
        return ["book.json not found"], warnings, {}
    book = load(book_path)
    for key in ("title", "language", "sections"):
        if key not in book:
            errors.append(f"book.json: missing {key}")
    sections = book.get("sections", [])
    keys = [s.get("key") for s in sections]
    if keys != list(REQUIRED_SECTIONS):
        errors.append(f"book.json: section order must be {list(REQUIRED_SECTIONS)}, got {keys}")
    pattern = book.get("audio_pattern", "Lesson{lesson:02d}_{index}.mp3")
    lesson_paths = sorted(glob.glob(os.path.join(book_dir, "lessons", "ch*.json")))
    if not lesson_paths:
        errors.append("no lessons/ch*.json files")
    summary = {}
    for path in lesson_paths:
        name = os.path.basename(path)
        d = load(path)
        n = d.get("lesson")
        if not isinstance(n, int):
            errors.append(f"{name}: lesson must be int")
            continue
        for key in ("title", "blocks", "vocab", "difficult", "extra", "phonetic"):
            if key not in d:
                errors.append(f"{name}: missing {key}")
        blocks = d.get("blocks", [])
        starts = []
        for i, b in enumerate(blocks):
            if not source_of(b):
                errors.append(f"{name} block[{i}]: empty source")
            if not translation_of(b):
                warnings.append(f"{name} block[{i}]: no translation")
            if isinstance(b.get("start"), (int, float)):
                starts.append(b["start"])
        if starts != sorted(starts):
            errors.append(f"{name}: block starts not monotonic")
        for sec in sections:
            key = sec["key"]
            idx = sec.get("audio_index")
            if not isinstance(idx, int):
                errors.append(f"{name}: section {key} missing audio_index")
                continue
            try:
                audio_name = pattern.format(lesson=n, index=idx)
            except Exception as exc:
                errors.append(f"{name}: invalid audio_pattern: {exc}")
                continue
            if not os.path.exists(os.path.join(book_dir, book.get("audio_dir", "audio"), audio_name)):
                errors.append(f"{name}: missing audio {audio_name}")
        times = d.get("times", {})
        check_times(f"{name} vocab", times.get("vocab"), len(d.get("vocab", [])), errors, warnings)
        check_times(f"{name} difficult", times.get("difficult"), len(d.get("difficult", [])), errors, warnings)
        for sec in ("extra", "phonetic"):
            skip = set(d.get("no_audio", {}).get(sec, []))
            for si, (_, rows) in enumerate(d.get(sec, [])):
                check_times(f"{name} {sec}[{si}]", times.get(sec, [[None] * len(rows) for _ in d.get(sec, [])])[si] if si < len(times.get(sec, [])) else [], len(rows), errors, warnings, no_audio=si in skip)
        text = json.dumps(d, ensure_ascii=False)
        for bad in ("?]", "TODO", "□□□□"):
            if bad in text:
                errors.append(f"{name}: placeholder {bad!r} found")
        summary[name] = {"blocks": len(blocks), "vocab": len(d.get("vocab", [])), "timed_rows": sum(1 for x in times.get("vocab", []) if x) + sum(1 for x in times.get("difficult", []) if x) + sum(len(sub) for sec in ("extra", "phonetic") for sub in times.get(sec, []) if sub)}
    if html_dir:
        for path in sorted(glob.glob(os.path.join(html_dir, "lessons", "ch*.html"))):
            s = open(path, encoding="utf-8").read()
            if "<audio controls" in s or 'class="audio-bar"' in s:
                errors.append(f"{os.path.basename(path)}: visible player markup remains")
            if s.count("<audio data-section=") != len(sections):
                errors.append(f"{os.path.basename(path)}: hidden audio count mismatch")
            if "[data-start][data-audio]" not in s:
                errors.append(f"{os.path.basename(path)}: click-to-seek script missing")
    return errors, warnings, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book_dir")
    ap.add_argument("--html")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    errors, warnings, summary = validate(args.book_dir, args.html)
    for name, stats in summary.items():
        print(f"{name}: blocks={stats['blocks']} vocab={stats['vocab']} timed_rows={stats['timed_rows']}")
    for w in warnings:
        print("WARN:", w)
    for e in errors:
        print("ERROR:", e)
    if errors or (args.strict and warnings):
        print("FAILED")
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
