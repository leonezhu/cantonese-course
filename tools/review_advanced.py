#!/usr/bin/env python3
"""Review aid for the advanced course: flag OCR-garbled characters and weak ASR matches per lesson.

Writes data/advanced/review_chNN.md: one line per lesson block (ratio, text, the ASR characters aligned to the
same span, suspicious characters) plus suspicious vocabulary / extra entries. Corrections go into
data/advanced/fixes.json (global or per lesson) and are applied by extract_advanced.to_site().

Usage: python3 tools/review_advanced.py 1 [2 ...]
"""
import difflib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from align import CJK, s2hk  # noqa: E402
import pycantonese as pc  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
ADV = os.path.join(DATA, "advanced")
_NO_READING = {}


def no_reading(ch):
    if ch not in _NO_READING:
        try:
            _NO_READING[ch] = pc.characters_to_jyutping(ch)[0][1] is None
        except Exception:
            _NO_READING[ch] = False
    return _NO_READING[ch]


def suspicious(text):
    return [ch for ch in CJK.findall(text) if no_reading(ch)]


def asr_chars(d):
    text, time = "", []
    for seg in d["segments"]:
        t = "".join(CJK.findall(s2hk.convert(seg["text"])))
        n = max(len(t), 1)
        for k, ch in enumerate(t):
            text += ch
            time.append(seg["start"] + (seg["end"] - seg["start"]) * k / n)
    return text, time


def review(n):
    data = json.load(open(os.path.join(ADV, f"ch{n:02d}.json"), encoding="utf-8"))
    # blocks grouped by 課文一/課文二, each matched against its own recording (L{NN}_1 / L{NN}_2)
    groups, g = [], []
    for b in data["blocks"]:
        if b.get("heading") and g:
            groups.append(g)
            g = []
        g.append(b)
    if g:
        groups.append(g)
    lines = [f"# ch{n:02d} {data['title']} — review", ""]
    lines.append("| # | T | ratio | text | ASR-aligned | suspicious |")
    lines.append("|---|---|---|---|---|---|")
    idx = 0
    for t, grp in enumerate(groups, 1):
        asr_path = os.path.join(HERE, "..", "audit", "asr-advanced", f"L{n:02d}_{t}_small.json")
        asr = json.load(open(asr_path, encoding="utf-8")) if os.path.exists(asr_path) else None
        blocks = ["".join(CJK.findall(b["cn"])) for b in grp]
        bstart, script = [], ""
        for b in blocks:
            bstart.append(len(script))
            script += b
        asr_text = ""
        matched, amap = [], [None] * len(script)
        if asr:
            asr_text, _ = asr_chars(asr)
            sm = difflib.SequenceMatcher(None, script, asr_text, autojunk=False)
            matched = [mb for mb in sm.get_matching_blocks() if mb.size]
            for mb in matched:
                for k in range(mb.size):
                    amap[mb.a + k] = mb.b + k
            lines.append(f"\n文字 {t}: ASR chars {len(asr_text)} vs script {len(script)}; overall ratio {sm.ratio():.2f}\n")
        else:
            lines.append(f"\n文字 {t}: no ASR yet\n")
        for i, (b, s_) in enumerate(zip(grp, bstart)):
            idx += 1
            e = bstart[i + 1] if i + 1 < len(bstart) else len(script)
            hit = sum(1 for mb in matched for k in range(mb.size) if s_ <= mb.a + k < e)
            ratio = hit / max(e - s_, 1)
            lo = min((amap[k] for k in range(s_, e) if amap[k] is not None), default=None)
            hi = max((amap[k] for k in range(s_, e) if amap[k] is not None), default=None)
            asr_span = asr_text[lo:hi + 1] if lo is not None else ""
            sus = "".join(suspicious(b["cn"])) or ""
            flag = " **" if ratio < 0.6 or sus else ""
            lines.append(f"| {idx} | {t} | {ratio:.2f}{flag} | {b['cn']} | {asr_span} | {sus} |")
    lines.append("")
    lines += ["", "## vocabulary / extra entries with suspicious characters", ""]
    for w, m in data["vocab"] + [r for _, rows in data["extra"] for r in rows]:
        sus = "".join(suspicious(w + m))
        if sus:
            lines.append(f"- {w} | {m} | suspicious: {sus}")
    for w, _, m in data["difficult"]:
        sus = "".join(suspicious(w + m))
        if sus:
            lines.append(f"- {w} | {m} | suspicious: {sus}")
    out = os.path.join(ADV, f"review_ch{n:02d}.md")
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    n_flag = sum(1 for l in lines if l.startswith("| ") and "**" in l)
    print(f"ch{n:02d}: {len(data['blocks'])} blocks, {n_flag} flagged; vocab/extra suspicious lines: "
          f"{sum(1 for l in lines if l.startswith('- '))} -> {os.path.relpath(out)}")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        review(int(a))
