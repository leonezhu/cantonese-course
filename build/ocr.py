#!/usr/bin/env python3
"""OCR a scanned PDF with the macOS Vision framework (build/ocr_vision.swift, compiled on demand).

Writes one JSON per page (<out>/pNNN.json: lines with text/conf/box) and <out>/all.txt for review.
Raw OCR is an audit artifact: treat it as untrusted and correct it against the audio and page images.

Usage:
  python3 build/ocr.py assert/cantonese_course_book_3.pdf --out build/advanced/ocr [--pages 1-218] [--zoom 2.2]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin", "ocr_vision")
SRC = os.path.join(HERE, "ocr_vision.swift")


def ensure_binary():
    if os.path.exists(BIN) and os.path.getmtime(BIN) >= os.path.getmtime(SRC):
        return BIN
    os.makedirs(os.path.dirname(BIN), exist_ok=True)
    subprocess.run(["swiftc", "-O", SRC, "-o", BIN], check=True)
    return BIN


def parse_pages(spec, total):
    if not spec:
        return list(range(1, total + 1))
    out = []
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        out.extend(range(int(a), int(b or a) + 1))
    return [p for p in out if 1 <= p <= total]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pages", help="e.g. 1-20,25 (1-based; default all)")
    ap.add_argument("--zoom", type=float, default=2.2, help="raster scale; 2.2 ≈ 160 dpi")
    a = ap.parse_args()

    import fitz
    doc = fitz.open(a.pdf)
    pages = parse_pages(a.pages, len(doc))
    os.makedirs(a.out, exist_ok=True)
    binary = ensure_binary()
    tmp = tempfile.mkdtemp(prefix="ocr-")
    total_lines, low, confs = 0, 0, []
    with open(os.path.join(a.out, "all.txt"), "w", encoding="utf-8") as alltxt:
        for start in range(0, len(pages), 16):
            batch = pages[start:start + 16]
            paths = []
            for n in batch:
                path = os.path.join(tmp, f"p{n:03d}.png")
                doc[n - 1].get_pixmap(matrix=fitz.Matrix(a.zoom, a.zoom)).save(path)
                paths.append(path)
            res = subprocess.run([binary] + paths, capture_output=True, text=True)
            if res.returncode or not res.stdout.strip():
                sys.exit(f"ocr failed: {res.stderr.strip()}")
            for page in json.loads(res.stdout):
                n = int(os.path.basename(page["file"])[1:4])
                json.dump(page, open(os.path.join(a.out, f"p{n:03d}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
                alltxt.write(f"\n===== p{n:03d} =====\n")
                for line in page["lines"]:
                    alltxt.write(line["text"] + "\n")
                    confs.append(line["conf"])
                    low += line["conf"] < 0.5
                total_lines += len(page["lines"])
            for path in paths:
                os.unlink(path)
    os.rmdir(tmp)
    mean = sum(confs) / len(confs) if confs else 0
    print(f"ocr {len(pages)} pages -> {a.out}: lines={total_lines} mean_conf={mean:.3f} low_conf={low}")


if __name__ == "__main__":
    main()
