#!/usr/bin/env python3
"""Scaffold a data-driven audio textbook project.

Usage:
  python3 init_book.py <target-dir> --title "教材名" --language zh-Hant
"""
import argparse
import datetime
import json
import os
import shutil
import sys

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--title", default="示例教材")
    ap.add_argument("--subtitle", default="音文對照點讀版")
    ap.add_argument("--language", default="zh-Hant")
    args = ap.parse_args()
    root = os.path.abspath(args.target)
    if os.path.exists(root) and os.listdir(root):
        print(f"ERROR: target is not empty: {root}")
        return 1
    for d in ("audio", "lessons", "source", "site", "build", "work"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    book = json.load(open(os.path.join(ASSETS, "book.example.json"), encoding="utf-8"))
    book.update(title=args.title, subtitle=args.subtitle, language=args.language,
                audio_pattern="Lesson{lesson:02d}_{index}.mp3")
    with open(os.path.join(root, "book.json"), "w", encoding="utf-8") as f:
        json.dump(book, f, ensure_ascii=False, indent=2)
    shutil.copy2(os.path.join(ASSETS, "lesson.example.json"), os.path.join(root, "lessons", "ch01.json"))
    with open(os.path.join(root, "requirements.txt"), "w", encoding="utf-8") as f:
        f.write("# optional, only for ASR and Yale romanization\nfaster-whisper>=1.2\npycantonese>=0.4\nopencc-python-reimplemented>=0.1\n")
    with open(os.path.join(root, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("site/\n__pycache__/\n*.pyc\n")
    manifest = {"purpose": "Audit artifacts for PDF/OCR cleanup, ASR, alignment, patches, and rendering.",
                "book": args.title, "created": datetime.date.today().isoformat(), "source_pdf": None, "asr": None,
                "legacy_snapshots": None, "patches": None, "logs": None, "scripts": None,
                "current_source_of_truth": "lessons/chNN.json"}
    with open(os.path.join(root, "work", "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Created book project: {root}")
    print("Next:")
    print("  1. Put the source PDF in source/ and audio in audio/ using book.json audio_pattern.")
    print("  2. Replace lessons/ch01.json with extracted content (see references/schema.md).")
    print("  3. Run: python3 scripts/render_site.py .")
    print("  4. Run: python3 scripts/validate_book.py . --html site --strict")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
