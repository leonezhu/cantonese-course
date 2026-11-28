#!/usr/bin/env python3
"""Align each lesson block to the start of its utterance in audio/LessonNN_1.mp3.

  python3 tools/align.py 7 /tmp/asr/L07_1_small.json [...]     # writes "start" into data/intermediate/chNN.json
  python3 tools/align.py --course advanced 1 /tmp/asr/A01_1.json # another course from data/courses.json
  python3 tools/align.py lists /tmp/asr 7 8                      # list sections (vocab/difficult/extra/phonetic)

ASR segments (any engine, with start/end/text) are aligned to the known script by character-level
sequence matching; a block start is then snapped to the nearest speech onset (end of a pause)
detected with ffmpeg silencedetect. Match ratios are printed so weak blocks can be reviewed.
"""
import difflib
import json
import os
import re
import subprocess
import sys

from opencc import OpenCC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import default_course, load_courses, normalize_data  # noqa: E402
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
s2hk = OpenCC("s2hk")


def silences(path, noise="-35dB", min_dur=0.3):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"silencedetect=noise={noise}:d={min_dur}", "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    return list(zip(starts, ends))


def align(data, asr, wav):
    blocks = [b["cn"] for b in data["blocks"]]
    script, bstart = "", []
    for cn in blocks:
        bstart.append(len(script))
        script += "".join(CJK.findall(cn))
    asr_text, asr_time = "", []
    for seg in asr["segments"]:
        t = "".join(CJK.findall(s2hk.convert(seg["text"])))
        n = max(len(t), 1)
        for k, ch in enumerate(t):
            asr_text += ch
            asr_time.append(seg["start"] + (seg["end"] - seg["start"]) * k / n)
    sm = difflib.SequenceMatcher(None, script, asr_text, autojunk=False)
    blocks_matched = [b for b in sm.get_matching_blocks() if b.size]
    # map script index -> asr index (interpolating across gaps)
    amap = [None] * len(script)
    for mb in blocks_matched:
        for k in range(mb.size):
            amap[mb.a + k] = mb.b + k
    known = [i for i, v in enumerate(amap) if v is not None]
    for a, b in zip(known, known[1:]):
        for i in range(a + 1, b):
            amap[i] = amap[a] + (amap[b] - amap[a]) * (i - a) / (b - a)
    if known:
        for i in range(known[0]):
            amap[i] = amap[known[0]]
        for i in range(known[-1] + 1, len(script)):
            amap[i] = amap[known[-1]]
    if not known:
        amap = [0] * len(script)
    onsets = [e for _, e in silences(wav)]
    rows = []
    for i, (b, s) in enumerate(zip(data["blocks"], bstart)):
        t = asr_time[max(0, min(int(round(amap[s])), len(asr_time) - 1))] if asr_time else 0.0
        snapped = t
        cands = [o for o in onsets if abs(o - t) <= 1.5]
        if cands:
            snapped = min(cands, key=lambda o: abs(o - t)) + 0.05
        end = bstart[i + 1] if i + 1 < len(bstart) else len(script)
        seg_s, seg_e = s, end
        matched = sum(1 for mb in blocks_matched for k in range(mb.size) if seg_s <= mb.a + k < seg_e)
        ratio = matched / max(seg_e - seg_s, 1)
        rows.append({"i": i, "speaker": b["speaker"], "ratio": round(ratio, 2), "raw": round(t, 2), "start": round(snapped, 2), "cn": b["cn"][:28]})
        b["start"] = round(max(snapped, 0), 2)
    # enforce monotonic, non-decreasing starts
    for i in range(1, len(rows)):
        if rows[i]["start"] < rows[i - 1]["start"]:
            rows[i]["start"] = rows[i - 1]["start"] = round((rows[i]["start"] + rows[i - 1]["start"]) / 2, 2)
            data["blocks"][i]["start"] = rows[i]["start"]
            data["blocks"][i - 1]["start"] = rows[i - 1]["start"]
    return rows


# ---------------------------------------------------------------- list-style sections (vocab / difficult / extra / phonetic)
SECTION_FILE = {"vocab": 2, "difficult": 3, "extra": 4, "phonetic": 5}
NUMERAL = re.compile(r"^[一二三四五六七八九十百0-9.]+$")


def char_stream(words):
    """[(char, time)] from word-timestamped transcript; each character gets a time within its word."""
    out = []
    for w in words:
        t = "".join(ch for ch in w["w"] if CJK.match(ch) or ch.isalnum())
        n = max(len(t), 1)
        for k, ch in enumerate(t):
            out.append((ch, w["s"] + (w["e"] - w["s"]) * k / n))
    return out


def match_text(entry):
    """Plain text used for matching an entry (parentheses/slashes removed)."""
    return "".join(ch for ch in entry if CJK.match(ch) or ch.isalnum())


def match_candidates(entry):
    """Alternative match texts for entries with parentheses, slashes, or a latin word."""
    full = match_text(entry)
    cjk = "".join(CJK.findall(entry))
    parts = [p for p in re.split(r"[／/、]", entry) if p]
    cands = [full, cjk] + [match_text(p) for p in parts]
    return list(dict.fromkeys(c for c in cands if c))


def best_span(stream, target, used):
    """Highest-similarity window of the char stream for target; returns (score, i, j)."""
    L = len(target)
    best = (0.0, 0, 0)
    for i in range(len(stream)):
        for j in range(i + max(1, L - 1), min(len(stream), i + L + 2) + 1):
            if any(k in used for k in range(i, j)):
                continue
            sc = difflib.SequenceMatcher(None, target, "".join(c for c, _ in stream[i:j])).ratio()
            if sc > best[0]:
                best = (sc, i, j)
    return best


def snap(t, bursts, tol=0.8):
    for s, e in bursts:
        if s - 0.05 <= t <= (e if e is not None else 1e9):
            return round(s + 0.05, 2)
    cands = [s for s, _ in bursts if abs(s - t) <= tol]
    return round(min(cands, key=lambda s: abs(s - t)) + 0.05, 2) if cands else round(t, 2)


def ordinal_value(tok):
    """一 -> 1, 十一 -> 11, 二十 -> 20, 二十一 -> 21, digits pass through; tolerates ASR merges like 十一八."""
    if tok.isdigit():
        return int(tok)
    digits = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    units = {"十": 10, "百": 100, "千": 1000}
    total = section = number = 0
    for ch in tok:
        if ch in digits:
            number = digits[ch]
        elif ch in units:
            section += (number or 1) * units[ch]
            number = 0
    return total + section + number


def ordinals_from_words(words, min_gap=1.2):
    """Ordinal labels with their start time. Merges 十+一 -> 十一 and 二十二+點+一 -> 二十二點一.
    A numeral whose next word starts within min_gap of the numeral's start is the start of a word (一日), not an ordinal."""
    toks, i = [], 0
    while i < len(words):
        t = words[i]["w"]
        if not (t and all(NUMERAL.match(c) for c in t)):
            i += 1
            continue
        start = words[i]["s"]
        while i + 1 < len(words) and words[i + 1]["w"] and all(NUMERAL.match(c) for c in words[i + 1]["w"]) and words[i + 1]["s"] - words[i]["e"] < 0.6:
            i += 1
            t += words[i]["w"]
        if i + 2 < len(words) and words[i + 1]["w"] in ("點", "点") and words[i + 2]["w"] and all(NUMERAL.match(c) for c in words[i + 2]["w"]) and words[i + 2]["s"] - words[i]["e"] < 1.2:
            t += "." + words[i + 2]["w"]
            i += 2
        if i + 1 < len(words) and words[i + 1]["s"] - start < min_gap:
            i += 1  # numeral glued to its word (一日): not an ordinal
            continue
        toks.append((t, start))
        i += 1
    filtered, last = [], -1.0
    for t, start in toks:
        if "." in t:
            a, b = t.split(".", 1)
            key = float(ordinal_value(a)) + (float(b) if b.isdigit() else (ordinal_value(b) or 1) / 10.0)
        else:
            key = float(ordinal_value(t))
        if key > last:  # drop misheard ordinals that break the increasing sequence
            filtered.append((t, start))
            last = key
    return filtered


def by_ordinals(entries, asr):
    """Numbered lists: prefer sequence labels (decimal sub-labels supported), otherwise anchor by value.
    Returns per-entry [start, end, score] with None for missing ordinals."""
    bursts = asr["bursts"]
    toks = ordinals_from_words(asr["words"])
    n = len(entries)
    if not toks:
        return None
    last_end = max((e for _, e in bursts if e is not None), default=None)
    if any("." in t for t, _ in toks):
        if len(toks) not in (n, n + 1):
            return None
        if len(toks) == n + 1:
            toks = toks[1:]
        out = []
        for k, (_, t) in enumerate(toks):
            start = snap(t, bursts)
            end = toks[k + 1][1] - 0.05 if k + 1 < n else (last_end if last_end is not None else start + 1.0) + 0.3
            out.append([round(start, 2), round(max(end, start + 0.3), 2), 2.0])
        return out
    by_val = {}
    for t, start in toks:
        by_val.setdefault(ordinal_value(t), start)
    if not any(k in by_val for k in range(1, n + 1)):
        return None
    known = [k for k in range(1, n + 1) if k in by_val]
    out = []
    for k in range(1, n + 1):
        if k not in by_val:
            out.append(None)
            continue
        start = snap(by_val[k], bursts)
        nxt = next((by_val[j] for j in known if j > k), None)
        end = nxt - 0.05 if nxt is not None else (last_end if last_end is not None else start + 1.0) + 0.3
        out.append([round(start, 2), round(max(end, start + 0.3), 2), 2.0])
    return out


def align_list(entries, asr, numbered=False, split_chars=None):
    """entries: flat list of matching texts for one section; returns [start, end, score] per entry
    (None when no burst is available).

    Every speech burst is assigned to one entry. Matched entries claim the bursts covered by their
    transcript span (plus the preceding ordinal for numbered lists); entries whose transcript is a
    homophone (single characters, place names) inherit the *unclaimed* bursts lying between their
    matched neighbours in list order.
    """
    anchored = by_ordinals(entries, asr) if numbered else None
    stream = char_stream(asr["words"])
    bursts = asr["bursts"]
    used, spans, span_idx = set(), [None] * len(entries), [None] * len(entries)
    for k in sorted(range(len(entries)), key=lambda k: (-len(match_text(entries[k])), k)):
        score, i, j = 0.0, 0, 0
        for target in match_candidates(entries[k]):
            sc, a, b = best_span(stream, target, used)
            if sc > score:
                score, i, j = sc, a, b
        if score < 0.5:
            continue
        used.update(range(i, j))
        spans[k] = [stream[i][1], stream[j - 1][1], score]
        span_idx[k] = (i, j)
    matched_times = sorted(sp[0] for sp in spans if sp)
    if matched_times:
        median = matched_times[len(matched_times) // 2]
        for k, sp in enumerate(spans):
            if sp and sp[2] < 0.9 and abs(sp[0] - median) > 45.0:
                spans[k] = None
    if anchored:
        for k, t in enumerate(anchored):
            if t and (not spans[k] or abs(spans[k][0] - t[0]) <= 5.0):
                spans[k] = [t[0], t[1], 2.0]
    ordered = sorted((sp[0], k) for k, sp in enumerate(spans) if sp)
    for (_, k), (nxt, _) in zip(ordered, ordered[1:]):
        if spans[k][1] > nxt - 0.05:
            spans[k][1] = max(spans[k][0] + 0.3, nxt - 0.05)

    def claim():
        owner = {}
        for k in sorted((k for k in range(len(entries)) if spans[k]), key=lambda k: (0 if spans[k][2] > 0 else 1, k)):
            sp = spans[k]
            for bi, (s, e) in enumerate(bursts):
                if bi not in owner and s <= sp[1] + 0.3 and (e if e is not None else 1e9) >= sp[0] - 0.3:
                    owner[bi] = k
        return owner
    owner = claim()
    for k in range(len(entries)):
        if spans[k] and k not in owner.values():
            spans[k] = None
    owner = claim()
    runs, cur = [], []
    for k in range(len(entries)):
        if spans[k]:
            if cur:
                runs.append(cur)
            cur = []
        else:
            cur.append(k)
    if cur:
        runs.append(cur)
    for run in runs:
        prev = next((j for j in range(run[0] - 1, -1, -1) if spans[j] and owner and j in owner.values()), None)
        nxt = next((j for j in range(run[-1] + 1, len(entries)) if spans[j] and owner and j in owner.values()), None)
        pb = sorted(bi for bi, o in owner.items() if o == prev) if prev is not None else []
        nb = sorted(bi for bi, o in owner.items() if o == nxt) if nxt is not None else []
        lo = (bursts[pb[-1]][1] or bursts[pb[-1]][0] + 1.0) + 0.05 if pb else None
        hi = bursts[nb[0]][0] - 0.05 if nb else None
        if lo is not None and hi is not None and lo >= hi:  # recording order differs from list order: go by the previous entry
            hi = None
        cands = [bi for bi, b in enumerate(bursts) if bi not in owner and (lo is None or b[0] > lo) and (hi is None or b[0] < hi)]
        u = len(run)
        if lo is None and hi is not None and len(cands) > u:  # list starts here: bursts just before the next entry
            cands = cands[-u:]
        m = len(cands)
        for j, k in enumerate(run):
            seg = cands[j * m // u:(j + 1) * m // u][:1] if m > u else cands[j * m // u:(j + 1) * m // u]
            if seg:
                b_end = bursts[seg[-1]][1] if bursts[seg[-1]][1] is not None else bursts[seg[0]][0] + 1.5
                spans[k] = [bursts[seg[0]][0], b_end, 0.0]
            elif lo is not None and hi is not None and hi - lo >= 0.3:  # no burst detected for a very short word: use the gap itself
                a = lo + (hi - lo) * j / u
                spans[k] = [a, a + (hi - lo) / u - 0.05, 0.0]
        owner = claim()
    out = [None] * len(entries)
    for k in range(len(entries)):
        mine = sorted(bi for bi, o in owner.items() if o == k)
        if not mine:
            if spans[k] and spans[k][2] == 0.0:
                out[k] = [round(spans[k][0], 2), round(spans[k][1], 2), 0.0]
            continue
        start = bursts[mine[0]][0] + 0.05
        last_end = bursts[mine[-1]][1]
        out[k] = [round(start, 2), round(last_end + 0.25 if last_end is not None else start + 1.0, 2), spans[k][2]]
    if split_chars is not None:
        for k, sp in enumerate(out):
            if not sp:
                continue
            i, j = span_idx[k] if span_idx[k] else (None, None)
            if i is not None:
                c = split_chars[k]
                wi = min(i + c, j - 1) if c and j > i else i
                sp[0] = snap(stream[i][1], bursts)
                sp[1] = snap(stream[wi][1], bursts)
            else:
                mine = sorted(bi for bi, o in owner.items() if o == k)
                if not mine:
                    sp[0] = round(spans[k][0], 2)
                    dur = max(spans[k][1] - spans[k][0], 0.3)
                    c = split_chars[k]
                    sp[1] = round(sp[0] + dur * c / max(c + 1, 1), 2)
                else:
                    sp[0] = round(bursts[mine[0]][0] + 0.05, 2)
                    if len(mine) > 1:
                        sp[1] = round(bursts[mine[1]][0] + 0.05, 2)
                    else:
                        dur = (bursts[mine[0]][1] or bursts[mine[0]][0] + 1.5) - bursts[mine[0]][0]
                        c = split_chars[k]
                        sp[1] = round(sp[0] + dur * c / max(c + 1, 1), 2)
        return out
    # never run into the next entry
    timed = sorted((t[0], k) for k, t in enumerate(out) if t)
    for pos in range(len(timed) - 1):
        k = timed[pos][1]
        out[k][1] = round(min(out[k][1], timed[pos + 1][0] - 0.05), 2)
    return out


ORDINAL_TOK = re.compile(r"^(?:[一二三四五六七八九十百零〇两兩0-9]{1,4})(?:[.．][0-9]{1,2})?$")


def cn_num(t):
    """'12' / '十二' / '7.1' -> float ordinal, else None."""
    if re.fullmatch(r"[0-9]{1,3}(?:[.．][0-9]{1,2})?", t):
        return float(t.replace("．", "."))
    m = re.fullmatch(r"([一二三四五六七八九十]{1,3})(?:[.．]([0-9]{1,2}))?", t)
    if not m:
        return None
    digs = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if "十" in m.group(1):
        a, _, b = m.group(1).partition("十")
        val = (digs.get(a, 1) if a else 1) * 10 + (digs.get(b, 0) if b else 0)
    else:
        val = digs.get(m.group(1), 0)
    return float(val) + (float("0." + m.group(2)) if m.group(2) else 0)


def align_words_monotonic(entries, asr):
    """Match each entry to whole ASR word tokens (never inside a longer word such as 今日), in order.
    Candidate text is the entry itself plus its Mandarin gloss. The earliest best window after the
    previous entry wins; unmatched entries stay None, so a wrong anchor is never invented."""
    s2t = OpenCC("s2t")
    def norm(x):
        return "".join(CJK.findall(s2t.convert(x)))
    toks = []
    for w in asr.get("words", []):
        t = norm(w["w"])
        if t:
            toks.append((t, float(w["s"]), float(w["e"])))
    times, pos = [], 0
    for ent in entries:
        raw = " ".join(str(x) for x in ent) if isinstance(ent, list) else ent
        cands = match_candidates(raw) + [x for x in re.split(r"[\s、／/]+", raw) if x]
        targets = [norm(c) for c in cands if norm(c)]
        best, bi, bj = 0.0, None, None
        for i in range(pos, len(toks)):
            for j in range(i + 1, min(len(toks), i + 4) + 1):
                text = "".join(t[0] for t in toks[i:j])
                for target in targets:
                    if len(text) != len(target):
                        continue  # never anchor 日 inside 今日, or a short entry inside a longer phrase
                    sc = 1.0 if target == text else difflib.SequenceMatcher(None, target, text).ratio()
                    if sc > best + 1e-9:
                        best, bi, bj = sc, i, j
                if best >= 0.999:
                    break
            if best >= 0.999:
                break
        if bi is None or best < 0.6:
            times.append(None)
            continue
        times.append([round(toks[bi][1], 2), round(toks[bj - 1][2], 2), round(best, 3)])
        pos = bj
    return times


def align_vocab_segments(entries, asr):
    """Segment-level fallback for vocabulary recordings read item by item ('三, 同, 四, 我哋, 4.1, 我們 ...').
    Every spoken word token is matched (Cantonese or Mandarin gloss) to the nearest entry at or after a
    monotonic pointer; ordinal tokens are skipped. Start times are interpolated inside the segment."""
    toks = []
    for seg in asr["segments"]:
        parts = [t.strip() for t in re.split(r"[^\u3400-\u9fff\w.．]+", seg["text"]) if t.strip()]
        total = max(sum(len(t) for t in parts), 1)
        off = 0
        for t in parts:
            toks.append((seg["start"] + (seg["end"] - seg["start"]) * off / total, t))
            off += len(t)
    times = [None] * len(entries)
    ptr = 0
    for t, tok in toks:
        if cn_num(tok) is not None or not CJK.search(tok) or len(tok) > 12:
            continue
        w = "".join(CJK.findall(tok))
        best, bi = 0.0, None
        for i in range(ptr, min(len(entries), ptr + 8)):
            cand = "".join(CJK.findall("".join(str(x) for x in entries[i])))
            r = 1.0 if w in cand else difflib.SequenceMatcher(None, w, cand).ratio()
            if r > best:
                best, bi = r, i
        if bi is not None and best >= 0.5 and times[bi] is None:
            times[bi] = [round(t, 2), None]
            ptr = bi
    # the recording reads every entry in order: entries the ASR lost between two timed neighbours get an
    # evenly spaced estimate (flagged by a negative end so the report can list them)
    timed = [i for i, x in enumerate(times) if x]
    for a, b in zip(timed, timed[1:]):
        if b - a > 1:
            t0, t1 = times[a][0], times[b][0]
            for k, i in enumerate(range(a + 1, b), 1):
                times[i] = [round(t0 + (t1 - t0) * k / (b - a), 2), None]
    nxt = None
    for i in range(len(times) - 1, -1, -1):
        if times[i]:
            times[i][1] = nxt
            nxt = times[i][0]
    return times


def align_lists(data, n, asr_dir, section_file=None):
    section_file = section_file or SECTION_FILE
    times, report = {}, []
    def load(key):
        if key not in section_file:
            return None
        p = os.path.join(asr_dir, f"L{n:02d}_{section_file[key]}.json")
        if not os.path.exists(p):
            for suffix in ("_small", "_base"):
                q = os.path.join(asr_dir, f"L{n:02d}_{section_file[key]}{suffix}.json")
                if os.path.exists(q):
                    p = q
                    break
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    asr = load("vocab")
    if asr:
        if asr.get("words") and not asr.get("bursts"):
            times["vocab"] = align_words_monotonic(data["vocab"], asr)
        elif asr.get("words"):
            times["vocab"] = align_list([v[0] for v in data["vocab"]], asr, numbered=True)
        else:
            times["vocab"] = align_vocab_segments([(v if isinstance(v, list) else [v]) for v in data["vocab"]], asr)
        report += [("vocab", v[0], t) for v, t in zip(data["vocab"], times["vocab"])]
    asr = load("difficult")
    if asr:
        times["difficult"] = align_list([(v[0] if isinstance(v, list) else v) for v in data["difficult"]], asr, numbered=True)
        report += [("difficult", (v[0] if isinstance(v, list) else v), t) for v, t in zip(data["difficult"], times["difficult"])]
    asr = load("extra")
    if asr:
        skip = set(data.get("no_audio", {}).get("extra", []))
        flat = [(si, r[0]) for si, (_, rows) in enumerate(data["extra"]) if si not in skip for r in rows]
        res = align_list([w for _, w in flat], asr)
        report += [("extra", w, t) for (_, w), t in zip(flat, res)]
        pos = 0
        times["extra"] = []
        for si, (_, rows) in enumerate(data["extra"]):
            times["extra"].append([None] * len(rows) if si in skip else res[pos:pos + len(rows)])
            pos += 0 if si in skip else len(rows)
    asr = load("phonetic")
    if asr and not any(isinstance(items, dict) for _, items in data["phonetic"]):
        skip_ph = set(data.get("no_audio", {}).get("phonetic", []))
        flat = [(si, (it[0] + " " + (it[1] if len(it) > 1 else "")).strip(), len(match_text(it[0]))) for si, (_, rows) in enumerate(data["phonetic"]) if si not in skip_ph for it in rows]
        res = align_list([w for _, w, _ in flat], asr, split_chars=[c for _, _, c in flat])
        report += [("phonetic", w, t) for (_, w, _), t in zip(flat, res)]
        pos = 0
        times["phonetic"] = []
        for si, (_, rows) in enumerate(data["phonetic"]):
            times["phonetic"].append([None] * len(rows) if si in skip_ph else res[pos:pos + len(rows)])
            pos += 0 if si in skip_ph else len(rows)
    data.setdefault("times", {}).update(times)
    for sec, entries in data.get("time_overrides", {}).items():
        if sec in ("vocab", "difficult"):
            for k, v in entries.items():
                if 1 <= int(k) <= len(times.get(sec, [])):
                    times[sec][int(k) - 1] = v
        else:
            for si, rows in entries.items():
                si = int(si)
                if si < len(times.get(sec, [])):
                    for k, v in rows.items():
                        if 1 <= int(k) <= len(times[sec][si]):
                            times[sec][si][int(k) - 1] = v
    return report


def audio_duration(path):
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                    capture_output=True, text=True).stdout.strip())
    except Exception:
        return None


def clamp_times(times, durations):
    """No anchor may start after its own section recording ends (legacy end-of-file arithmetic can overshoot)."""
    def one(t, duration):
        if not t or not duration:
            return
        t[0] = round(max(0.0, min(float(t[0]), max(0.0, duration - 0.05))), 2)
        if len(t) > 1 and t[1] is not None:
            t[1] = round(max(t[0] + 0.05, min(float(t[1]), duration)), 2)
    for key, val in times.items():
        duration = durations.get(key)
        if key in ("vocab", "difficult"):
            for t in val:
                one(t, duration)
        else:
            for rows_ in val:
                for t in rows_:
                    one(t, duration)


def align_texts(data, asrs, wavs):
    """Blocks grouped by 課文一/課文二 headings; each group is aligned to its own recording (ASR + wav)."""
    groups, g = [], []
    lead = [b for b in data["blocks"] if not b.get("heading")]
    started = not any(b.get("heading") for b in data["blocks"])
    for b in data["blocks"]:
        if b.get("heading") and g and started:
            groups.append(g)
            g = []
        if b.get("heading"):
            started = True
        g.append(b)
    if g:
        groups.append(g)
    rows, offset = [], 0
    for i, grp in enumerate(groups[:len(asrs)]):
        asr = json.load(open(asrs[i], encoding="utf-8"))
        part = align({"blocks": grp}, asr, wavs[i])
        for r in part:
            r["i"] += offset
            r["text"] = i + 1
        rows.extend(part)
        offset += len(grp)
    # weak runs between strong anchors: the global matcher may skip ASR passages that were transcribed with
    # very different wording; re-estimate their starts by character count between the anchors.
    strong = [k for k, r in enumerate(rows) if r["ratio"] >= 0.5]
    for a, b in zip(strong, strong[1:]):
        run = list(range(a + 1, b))
        if not run or sum(1 for k in run if rows[k]["ratio"] < 0.2) < max(1, len(run) - 1):
            continue
        t0, t1 = rows[a]["start"], rows[b]["start"]
        if t1 <= t0:
            continue
        lens = [max(len(CJK.findall(data["blocks"][rows[k]["i"]]["cn"])), 1) for k in run]
        total = sum(lens)
        t = t0
        for k, L in zip(run, lens):
            t += (t1 - t0) * L / total
            rows[k]["start"] = round(t, 2)
            data["blocks"][rows[k]["i"]]["start"] = rows[k]["start"]
            rows[k]["raw"] = rows[k]["start"]
    # starts must never run backwards within a text
    for i in range(1, len(rows)):
        if rows[i]["text"] == rows[i - 1]["text"] and rows[i]["start"] < rows[i - 1]["start"]:
            rows[i]["start"] = rows[i - 1]["start"]
            data["blocks"][rows[i]["i"]]["start"] = rows[i]["start"]
    return rows


def main(argv):
    args = argv[1:]
    course = default_course()
    if "--course" in args:
        i = args.index("--course")
        course = next(c for c in load_courses()["courses"] if c["id"] == args[i + 1])
        del args[i:i + 2]
    data_dir = os.path.join(ROOT, course["data_dir"])
    audio_dir = os.path.join(ROOT, course["audio_dir"])
    if args[0] == "texts":
        n, asrs = int(args[1]), args[2:]
        jpath = os.path.join(data_dir, f"ch{n:02d}.json")
        data = normalize_data(json.load(open(jpath, encoding="utf-8")))
        wavs = [os.path.join(audio_dir, f"Lesson{n:02d}_{k}.mp3") for k in range(1, len(asrs) + 1)]
        rows = align_texts(data, asrs, wavs)
        json.dump(data, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"== ch{n:02d}: {len(rows)} blocks in {len(asrs)} texts, mean ratio {sum(r['ratio'] for r in rows) / max(len(rows), 1):.2f}")
        for r in rows:
            flag = "  <-- weak" if r["ratio"] < 0.5 else ""
            print(f"  T{r['text']} {r['i'] + 1:3d} {r['start']:7.2f} (raw {r['raw']:7.2f}) ratio {r['ratio']:.2f} {r['cn']}{flag}")
        return
    if args[0] == "lists":
        asr_dir = args[1]
        for a in args[2:]:
            n = int(a)
            jpath = os.path.join(data_dir, f"ch{n:02d}.json")
            data = normalize_data(json.load(open(jpath, encoding="utf-8")))
            report = align_lists(data, n, asr_dir, course.get("section_tracks"))
            tracks = course.get("section_tracks", SECTION_FILE)
            durations = {key: audio_duration(os.path.join(audio_dir, f"Lesson{n:02d}_{k}.mp3")) for key, k in tracks.items()}
            clamp_times(data.get("times", {}), durations)
            json.dump(data, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            ok = sum(1 for _, _, t in report if t)
            print(f"== ch{n:02d}: {ok}/{len(report)} entries timed")
            for sec, w, t in report:
                if not t or t[2] < 0.8:
                    print(f"   {sec:9s} {w:12s} {'-- unmatched --' if not t else f'{t[0]:7.2f}-{t[1]:7.2f} score {t[2]:.2f}'}")
        return
    for k in range(0, len(args), 2):
        n, asr_path = int(args[k]), args[k + 1]
        jpath = os.path.join(data_dir, f"ch{n:02d}.json")
        data = normalize_data(json.load(open(jpath, encoding="utf-8")))
        asr = json.load(open(asr_path, encoding="utf-8"))
        rows = align(data, asr, os.path.join(audio_dir, f"Lesson{n:02d}_1.mp3"))
        json.dump(data, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"== ch{n:02d}: {len(rows)} blocks, audio {asr.get('duration', 0):.0f}s, mean ratio {sum(r['ratio'] for r in rows) / len(rows):.2f}")
        for r in rows:
            flag = "  <-- weak" if r["ratio"] < 0.5 else ""
            print(f"  {r['i'] + 1:2d} {r['start']:7.2f} (raw {r['raw']:7.2f}) ratio {r['ratio']:.2f} [{r['speaker']}] {r['cn']}{flag}")


if __name__ == "__main__":
    main(sys.argv)
