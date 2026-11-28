#!/usr/bin/env python3
"""Extract 《粵語速成 高級教材》 lesson data from the Vision OCR pages (data/advanced/ocr/pNNN.json).

The lesson layout (same family as the intermediate book): 課文 (two columns: Yale | Cantonese) →
語義文化註釋 → 2.1 生詞 / 2.2 難讀字詞 → 3.x 附加詞彙 → 4.x 語音練習 → 5 情景說話練習 (skipped).
Tables are [# | 粵拼 | 廣東話 | 普通話] (3.x: no number). Yale cells are dropped; the site regenerates
readings from Jyutping. Raw OCR stays in data/advanced/ocr for audit.

Usage: python3 tools/extract_advanced.py 1 [2 ...]   -> data/advanced/chNN.raw.json
"""
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
BOOKS = {
    "advanced": {"ocr": "advanced/ocr", "out": "advanced", "start": {1: 15, 2: 31, 3: 46, 4: 61, 5: 76, 6: 91, 7: 105, 8: 121, 9: 135, 10: 150}, "end": 165,
                 "titles": {1: "關注年青一代", 2: "計劃多彩假期", 3: "漫談本地娛圈", 4: "參與體育活動", 5: "討論香港政策",
                            6: "分享投資心得", 7: "細說香港樓市", 8: "暢談科技世界", 9: "招聘理想人才", 10: "探討道德價值"}},
    "beginner": {"ocr": "beginner/ocr", "out": "beginner", "start": {1: 24, 2: 36, 3: 51, 4: 66, 5: 87, 6: 99, 7: 110, 8: 121, 9: 133, 10: 146}, "end": 161, "extra_grid": True,
                 "titles": {1: "介紹自己", 2: "談校園活動", 3: "去飯堂食晏", 4: "出街買嘢", 5: "談娛樂消遣",
                            6: "談香港天氣", 7: "介紹我嘅屋企", 8: "去睇醫生", 9: "介紹香港", 10: "論香港民生"}},
}
BOOK = "advanced"
OCR = os.path.join(DATA, BOOKS[BOOK]["ocr"])
CJK = re.compile(r"[\u3400-\u9fff]")
CJK_ALL = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0003ffff]")
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
NUM = re.compile(r"^\d{1,2}$")
SPLIT = re.compile(r"(?<=[。！？])")
LESSON_START = BOOKS[BOOK]["start"]
BOOK_END = BOOKS[BOOK]["end"]
TITLES = BOOKS[BOOK]["titles"]
SECTION_NAME = {"詩語": "詞語", "附加詞量": "附加詞彙", "債景說語練習": "情景說話練習", "短語及句子練習": "短語及句子練習"}


def use_book(name):
    """Switch the module-level paths / page ranges / titles to a book declared in BOOKS."""
    global BOOK, OCR, LESSON_START, BOOK_END, TITLES, FIXES_PATH
    BOOK = name
    OCR = os.path.join(DATA, BOOKS[name]["ocr"])
    LESSON_START, BOOK_END, TITLES = BOOKS[name]["start"], BOOKS[name]["end"], BOOKS[name]["titles"]
    FIXES_PATH = os.path.join(DATA, BOOKS[name]["out"], "fixes.json")


def out_dir():
    return os.path.join(DATA, BOOKS[BOOK]["out"])


def page(n):
    p = os.path.join(OCR, f"p{n:03d}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def is_cjk(s, k=1):
    return len(CJK.findall(s)) >= k


def is_text_line(s):
    """A Chinese text line: common-range CJK dominant, no Yale-like latin words, no rare OCR garbage."""
    common, allc = len(CJK.findall(s)), len(CJK_ALL.findall(s))
    return common >= 2 and common / max(allc, 1) >= 0.8 and not LATIN_WORD.search(s)


def cy(l):
    return l["y"] + l["h"] / 2


def clean(s):
    return re.sub(r"\s+", "", s)


def is_header(l):
    """Running head / page number by text (page margins are handled per page height in lesson_lines)."""
    t = clean(l["text"])
    if not t:
        return True
    return bool(re.match(r"^\d{0,2}[IVX]*粵[語語]速成", t) or re.match(r"^[0-9ivx]{1,4}$", t)
                or (re.match(r"^第[一二三四五六七八九十]+課", t) and NUM.match(t[-1:] or "x")))


COLUMN_HEADERS = {"廣東話", "廣束話", "普通話", "普逋話", "粵拼", "耶魯拼音", "羅馬拼音", "拼音", "廣州話", "釋義", "詞義"}


def split_line(l, mleft=None):
    """Vision may merge two columns into one box; per-character x positions let us cut it into cells.
    A character at x >= mleft (the page's Mandarin column edge) starts a new cell. The line keeps the
    leftmost Chinese cell as text, the following Chinese cell as `md` (Mandarin gloss), and every cell
    (with its x) under `cells` for the table parser."""
    xs, t = l.get("xs"), l["text"]
    if l["h"] >= 28 and len(clean(t)) <= 12 or not xs or len(xs) != len(t) or not is_cjk(t):
        l["cells"], l["md"] = [(clean(t), l["x"])], ""
        return l
    dx = [xs[i + 1] - xs[i] for i in range(len(xs) - 1) if xs[i] >= 0 and xs[i + 1] >= 0]
    med = statistics.median(dx) if dx else 32
    cuts = []
    for i in range(len(xs) - 1):
        if xs[i] < 0 or xs[i + 1] < 0:
            continue
        if xs[i + 1] - xs[i] > max(55, 2.2 * med) or (mleft is not None and xs[i] < mleft - 60 <= xs[i + 1]):
            cuts.append(i + 1)
    cuts.append(len(t))
    cells, start = [], 0
    for c in cuts:
        seg = clean(t[start:c])
        if seg:
            cells.append((seg, xs[start] if xs[start] >= 0 else l["x"]))
        start = c
    if not cells:
        cells = [(clean(t), l["x"])]
    l["cells"] = cells
    cjk = [c for c in cells if is_cjk(c[0])]
    main = cjk[0] if cjk else cells[0]
    l["text"], l["x"] = main[0], main[1]
    l["md"] = "".join(c[0] for c in cjk[1:]) if len(cjk) > 1 else ""
    return l


def mandarin_left(lines):
    """Per page: where a second column starts, from the widest gaps inside merged boxes."""
    cand = []
    for l in lines:
        xs = l.get("xs")
        if not xs or len(xs) != len(l["text"]) or not is_cjk(l["text"]) or l["x"] < 600:
            continue
        dx = [xs[i + 1] - xs[i] for i in range(len(xs) - 1) if xs[i] >= 0 and xs[i + 1] >= 0]
        if not dx:
            continue
        med = statistics.median(dx)
        for i in range(len(xs) - 1):
            if xs[i] >= 0 and xs[i + 1] >= 0 and xs[i + 1] > 900 and xs[i + 1] - xs[i] > max(55, 2.2 * med):
                cand.append(xs[i + 1])
    return statistics.median(cand) if len(cand) >= 2 else None


def lesson_lines(n):
    """Flat [(page, line)] of a lesson without running heads / page numbers / column headers, in reading order."""
    out = []
    for p in range(LESSON_START[n], LESSON_START.get(n + 1, BOOK_END + 1)):
        pg = page(p)
        if not pg:
            continue
        H = pg.get("height") or 1450
        raw = [l for l in pg["lines"] if not is_header(l) and 0.035 * H < l["y"] < 0.965 * H]
        ml = mandarin_left(raw)
        ls = [split_line(l, ml) for l in raw]
        ls = [l for l in ls if clean(l["text"]) not in COLUMN_HEADERS]
        ls.sort(key=lambda l: (cy(l), l["x"]))
        out.extend((p, l) for l in ls)
    return out


def heading(l):
    """('section', name) for 1課文/2詞語/... ; ('text', 課文一) ; ('sub', '2.1', '生詞') ; else None."""
    t = clean(l["text"])
    if l["h"] >= 28:
        if m := re.match(r"^[1-6]?\s*(課文|詩語|詞語|附加詞[彙量]|語[音綀]練習|情景[說説][話語綀]練習|債景說語練習|短語及句子練習)$", t):
            return ("section", SECTION_NAME.get(m.group(1), m.group(1)))
        if m := re.match(r"^[4]?\s*語[音綀]練習[：:](.+)$", t):
            return ("section", "語音練習", m.group(1))
        if t == "語義文化註釋":
            return ("section", "註釋")
        if re.match(r"^課文[一二]$", t):
            return ("text", t)
        if l["h"] >= 24 and re.fullmatch(r"課文[：:．.、]?", t):
            return ("text", "?")  # numeral lost in OCR; named by order in lesson_blocks()
        if m := re.match(r"^([1-5]\.\d)\s*(.+)$", t):
            return ("sub", m.group(1), clean(m.group(2)))
        if 43 <= l["h"] < 90 and 3 <= len(t) <= 16 and is_text_line(t):
            return ("sub", "?", t)  # subsection title whose number was split off / never printed
    if 18 <= l["h"] < 28 and l["x"] < 360 and (m := re.match(r"^([1-5]\.\d)\s+([\u3400-\u9fff].{0,14})$", l["text"].strip())):
        return ("sub", m.group(1), clean(m.group(2)))
    return None


def rows(items, tol=16):
    out = []
    for _, l in items:
        if out and abs(cy(l) - out[-1]["cy"]) <= tol:
            r = out[-1]
            r["items"].append(l)
            r["cy"] = sum(cy(x) for x in r["items"]) / len(r["items"])
        else:
            out.append({"cy": cy(l), "items": [l]})
    return out


def cells(row):
    num = yale = None
    cjk = []
    items = []
    for l in row["items"]:
        for t_, x_ in l.get("cells", [(l["text"], l["x"])]):
            items.append({"text": t_, "x": x_, "y": l["y"], "h": l["h"]})
    for l in sorted(items, key=lambda l: l["x"]):
        t = l["text"].strip()
        if NUM.match(t) or re.fullmatch(r"廣束話|廣東話|普通話|普逋話|釋義|釋药|粵拼|耶魯拼音|拼音", t):
            continue
        elif is_cjk(t):
            cjk.append(l)
        elif re.search(r"[A-Za-z]", t):
            yale = t
    return num, yale, cjk


def word_table(items):
    """[# | Yale | 廣東話 | 普通話] rows -> ([[word, meaning], ...], issues); continuation lines appended."""
    parsed = [cells(r) for r in rows(items)]
    mx = [c[2][1]["x"] for c in parsed if len(c[2]) >= 2]
    thresh = (statistics.median(mx) - 45) if mx else 1e9
    out, issues = [], []
    for num, yale, cjk in parsed:
        if not cjk:
            if yale:
                issues.append(f"yale without word: {yale}")
            continue
        if len(cjk) >= 2:
            out.append([clean(cjk[0]["text"]), clean(cjk[1]["text"])])
        else:
            t = clean(cjk[0]["text"])
            if num or yale:
                out.append([t, ""])
            elif out and cjk[0]["x"] >= thresh:
                out[-1][1] += t
            elif out:
                out[-1][0] += t
            else:
                out.append([t, ""])
    return out, issues


def example_list(items):
    """Non-tabular block: a short word line followed by a long example sentence (Mandarin gloss in parentheses)."""
    out, word = [], None
    for r in rows(items):
        num, yale, cjk = cells(r)
        if not cjk:
            continue
        t = clean(cjk[0]["text"])
        if len(t) <= 5 and not re.search(r"[。，！？]", t):
            word = t
        elif word:
            out.append([word, t])
            word = None
        else:
            out.append(["", t])
    return out, []


def grid_words(items):
    """Word grids (耶魯拼音 | 廣東話 | English, sometimes two groups side by side): every Chinese cell is an entry."""
    rs = [cells(r) for r in rows(items)]
    rs = [c for c in rs if c[2]]
    if not rs:
        return False
    return statistics.median([len(r[2]) for r in rs]) >= 1.5


def tabular(items):
    rs = [cells(r) for r in rows(items)]
    rs = [c for c in rs if c[2]]
    if not rs:
        return True
    good = sum(1 for num, yale, cjk in rs if len(cjk) >= 2 or (yale and cjk))
    return good / len(rs) >= 0.6


def strip_punct(s):
    return re.sub(r"^[•·.,，。．:：\-—]+|[•·.,，。．]+$", "", s)


def difficult_list(items):
    """2.2 難讀字詞: [# | Yale | 廣東話 | 普通話] -> [[word, meaning], ...]."""
    out, issues = [], []
    for r in rows(items):
        num, yale, cjk = cells(r)
        if not cjk:
            continue
        w = strip_punct(clean(cjk[0]["text"]))
        m = strip_punct(clean(cjk[1]["text"])) if len(cjk) >= 2 else ""
        if num or yale or len(cjk) >= 2:
            out.append([w, m])
        elif out:
            out[-1][1] += w
    return out, issues


def paragraphs(items, indent=36, gap=1.6):
    """Chinese lines -> [(page, y, text)] paragraphs; indent is measured against the page's column left."""
    paras, cur, prev, start = [], [], None, None
    by_page = {}
    for p, l in items:
        by_page.setdefault(p, []).append(l["x"])
    lefts = {p: statistics.median(v) for p, v in by_page.items()}
    steps = sorted(b["y"] - a["y"] for (_, a), (_, b) in zip(items, items[1:]) if 0 < b["y"] - a["y"] < 80)
    step = statistics.median(steps) if steps else 32
    for p, l in items:
        t = clean(l["text"])
        if not t:
            continue
        new = prev is None or prev[0] != p or l["x"] - lefts[p] > indent or (l["y"] - prev[1]["y"]) > gap * step
        if new and cur:
            paras.append((start[0], start[1], "".join(cur)))
            cur = []
        if new or start is None:
            start = (p, l["y"])
        cur.append(t)
        prev = (p, l)
    if cur:
        paras.append((start[0], start[1], "".join(cur)))
    return paras


def paragraph_groups(items, indent=36, gap=1.6):
    """Same grouping as paragraphs(), but returning the member lines of every paragraph."""
    paras, cur, prev = [], [], None
    by_page = {}
    for p, l in items:
        by_page.setdefault(p, []).append(l["x"])
    lefts = {p: statistics.median(v) for p, v in by_page.items()}
    steps = sorted(b["y"] - a["y"] for (_, a), (_, b) in zip(items, items[1:]) if 0 < b["y"] - a["y"] < 80)
    step = statistics.median(steps) if steps else 32
    for p, l in items:
        if not clean(l["text"]):
            continue
        new = prev is None or prev[0] != p or l["x"] - lefts[p] > indent or (l["y"] - prev[1]["y"]) > gap * step
        if new and cur:
            paras.append(cur)
            cur = []
        cur.append((p, l))
        prev = (p, l)
    if cur:
        paras.append(cur)
    return paras


def split_sentences(para):
    out = []
    for s in SPLIT.split(para):
        if not s:
            continue
        if not CJK.search(s) and out:
            out[-1] += s
        else:
            out.append(s)
    return out


HEADER_FRAG = re.compile(r"^(?:廣束話|廣東話|普通話|普逋話|羅馬拼音|粵拼|耶魯拼音)+")


def lesson_blocks(items):
    """課文: right (Chinese) column lines -> sentence blocks; 課文一/二 headings attach to the next paragraph.
    Speaker labels ("阿美：") only count at the start of a paragraph."""
    cjk_items = [(p, l) for p, l in items if is_text_line(clean(l["text"])) and not heading(l)]
    heads = sorted((p, l["y"], h[1]) for p, l in items if (h := heading(l)) and h[0] == "text")
    names = ["課文一", "課文二", "課文三"]
    heads = [(p_, y_, n if n != "?" else names[k]) for k, (p_, y_, n) in enumerate(heads)]
    # Mandarin glosses and standalone speaker labels ("子明：") travel with the Chinese lines
    # the Mandarin column's left edge per page: where the 2nd Chinese cell of merged lines starts
    mleft = {}
    for p_, l_ in items:
        if l_.get("md") and len(l_.get("cells", [])) > 1:
            mleft.setdefault(p_, []).append(l_["cells"][1][1])
    mleft = {p_: statistics.median(v) - 60 for p_, v in mleft.items()}
    label = re.compile(r"^[\u3400-\u9fff]{1,6}[：:]$")
    speaker_lines = sorted((p_, l_["y"], re.sub(r"[：:]$", "", clean(l_["text"]))) for p_, l_ in cjk_items if label.match(clean(l_["text"])))
    md_only = [(p_, l_) for p_, l_ in cjk_items if p_ in mleft and l_["x"] >= mleft[p_] and not l_.get("md")]
    cjk_items = [(p_, l_) for p_, l_ in cjk_items if not (p_, l_) in md_only and not label.match(clean(l_["text"]))]
    groups = paragraph_groups(cjk_items)
    paras, md_map = [], {}
    for g in groups:
        p_, y_ = g[0][0], g[0][1]["y"]
        gloss = [(l["y"], l["md"]) for _, l in g if l.get("md")]
        for pm, lm in md_only:
            if pm == p_ and any(abs(lm["y"] - l["y"]) < 75 for _, l in g):
                gloss.append((lm["y"], clean(lm["text"])))
        md_map[(p_, y_)] = "".join(t for _, t in sorted(gloss))
        paras.append((p_, y_, "".join(clean(l["text"]) for _, l in g)))
    blocks = []
    for p, y, para in paras:
        first = len(blocks)
        para = HEADER_FRAG.sub("", para)
        speaker = ""
        if m := re.match(r"^([\u3400-\u9fff]{1,6})[：:]", para):
            speaker, para = m.group(1), para[m.end():]
        while speaker_lines and (speaker_lines[0][0], speaker_lines[0][1]) < (p, y):
            speaker = speaker_lines.pop(0)[2]
        if not para:
            continue
        md_par = md_map.get((p, y), "")
        md_sents = split_sentences(md_par) if md_par else []
        c_sents = split_sentences(para)
        for k, sent in enumerate(c_sents):
            md = md_sents[k] if len(md_sents) == len(c_sents) else (md_par if k == 0 else "")
            blocks.append({"speaker": speaker, "cn": sent, "md": md, "py_book": None, "start": None})
            speaker = ""
        while heads and (heads[0][0], heads[0][1]) < (p, y):
            blocks[first]["heading"] = heads.pop(0)[2]
    return blocks


def extract(n):
    items = lesson_lines(n)
    marks = [(i, p, l, h) for i, (p, l) in enumerate(items) if (h := heading(l))]
    sections = {}
    phonetic_sub = None
    cur_sec, counter = None, 0
    sec_no = {"課文": 1, "詞語": 2, "附加詞彙": 3, "語音練習": 4, "短語及句子練習": 5}
    for k, (i, p, l, h) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else len(items)
        if h[0] == "section":
            cur_sec, counter = h[1], 0
            sections[h[1]] = items[i + 1:end]
            if len(h) > 2:
                phonetic_sub = h[2]
        elif h[0] == "sub":
            num = h[1]
            if num == "?":
                counter += 1
                num = f"{sec_no.get(cur_sec, 9)}.{counter}"
            sections[(num, h[2])] = items[i + 1:end]
    # the lesson text runs until the first section after 課文 (註釋 in the advanced book, 詞語 in the beginner)
    stop = next((m[0] for m in marks if m[3][0] == "section" and m[3][1] != "課文"), len(items))
    text_items = [(p, l) for p, l in items[:stop]
                  if not (l["h"] >= 60 or re.match(r"^[1-5]課文$", clean(l["text"])))]
    blocks = lesson_blocks(text_items)
    notes = [t for _, _, t in paragraphs([(p, l) for p, l in sections.get("註釋", []) if is_text_line(clean(l["text"]))])]
    vocab, vocab_issues = [], []
    for key, val in sections.items():
        if isinstance(key, tuple) and key[0] == "2.1":
            vocab, vocab_issues = word_table(val)
    if not vocab and "詞語" in sections:
        vocab, vocab_issues = word_table(sections["詞語"])
    difficult, diff_issues = [], []
    for key, val in sections.items():
        if isinstance(key, tuple) and key[0] == "2.2":
            difficult, diff_issues = difficult_list(val)
    extra = []
    for key, val in sections.items():
        if isinstance(key, tuple) and key[0].startswith("3."):
            if BOOKS[BOOK].get("extra_grid"):
                tbl = [[clean(c["text"]), ""] for r in rows(val) for _, _, cjk in [cells(r)] for c in cjk]
                iss = []
            else:
                tbl, iss = (word_table(val) if tabular(val) else example_list(val))
            extra.append([key[1], tbl])
    if not extra and "附加詞彙" in sections:
        tbl, iss = (word_table(sections["附加詞彙"]) if tabular(sections["附加詞彙"]) else example_list(sections["附加詞彙"]))
        extra.append(["附加詞彙", tbl])
    phonetic = []
    for key, val in sections.items():
        if isinstance(key, tuple) and key[0].startswith("4."):
            phonetic.append([key[1], val])
    if not phonetic and "語音練習" in sections:
        phonetic.append([phonetic_sub or "語音練習", sections["語音練習"]])
    phrases = [[key[1], val] for key, val in sections.items() if isinstance(key, tuple) and key[0].startswith("5.")]
    if not phrases and "短語及句子練習" in sections:
        phrases = [["短語及句子練習", sections["短語及句子練習"]]]
    return {"lesson": n, "title": TITLES[n], "blocks": blocks, "vocab": vocab, "difficult": difficult,
            "extra": extra, "phonetic_raw": phonetic, "phrases_raw": phrases, "notes": notes,
            "issues": {"vocab": vocab_issues, "difficult": diff_issues},
            "sections": {str(k): len(v) for k, v in sections.items()}}


def generic_table(items):
    """Loose 4.x layout: single long text lines are notes; other rows keep every cell in x order."""
    notes, rest, buf = [], [], []
    for _, l in items:
        t = clean(l["text"])
        if not t:
            continue
        if is_text_line(t) and len(t) >= 12 and not re.search(r"[A-Za-z]", t):
            buf.append(t)
            continue
        if buf:
            notes.append("".join(buf))
            buf = []
        rest.append((_, l))
    if buf:
        notes.append("".join(buf))
    parsed = []
    for r in rows(rest):
        cs = []
        for l in sorted(r["items"], key=lambda l: l["x"]):
            t = clean(l["text"])
            if not t:
                continue
            kind = "num" if NUM.match(t) else ("latin" if re.search(r"[A-Za-z]", t) and not is_cjk(t) else ("cjk" if is_cjk(t) else None))
            if kind:
                cs.append((kind, t))
        cs = [c for c in cs if c[0] != "num" and not (c[0] == "latin" and re.fullmatch(r"[a-z]+-[a-z/]+", c[1]))]
        if len(cs) == 1 and cs[0][0] == "cjk" and len(cs[0][1]) >= 8:
            notes.append(cs[0][1])
        elif any(c[0] == "cjk" for c in cs):
            parsed.append(cs)
    shapes = {}
    for cs in parsed:
        if len(cs) >= 2:
            k = tuple(c[0] for c in cs)
            shapes[k] = shapes.get(k, 0) + 1
    modal = max(shapes, key=shapes.get) if shapes else ()
    names = {("latin", "cjk", "latin", "cjk", "latin"): ["對應", "字", "粵拼", "詞例", "粵拼"],
             ("latin", "cjk", "cjk"): ["讀音", "釋義", "詞例"],
             ("cjk", "latin", "cjk", "latin"): ["字", "粵拼", "詞例", "粵拼"],
             ("cjk", "latin"): ["字詞", "粵拼"], ("latin", "cjk"): ["粵拼", "詞例"],
             ("cjk", "cjk"): ["字詞", "詞例"], ("cjk",): ["字詞"], ("latin",): ["粵拼"]}
    cols = names.get(modal) or [{"latin": "粵拼", "cjk": "字詞"}[k] for k in modal] or ["欄1"]
    width = max([len(cols)] + [len(cs) for cs in parsed])
    cols = (cols + ["欄%d" % (i + 1) for i in range(len(cols), width)])[:width]
    out = []
    for cs in parsed:
        if sum(1 for _, t in cs if t) == 1 and len(cs[0][1]) <= 3:
            continue
        row = [t for _, t in cs][:width]
        out.append(row + [""] * (width - len(row)))
    return {"columns": cols, "rows": out, "notes": notes}


FIXES_PATH = os.path.join(DATA, "advanced", "fixes.json")  # reassigned by use_book()


def load_fixes():
    return json.load(open(FIXES_PATH, encoding="utf-8")) if os.path.exists(FIXES_PATH) else {}


def apply_fixes(text, fixes):
    for a, b in fixes.items():
        if a in text:
            text = text.replace(a, b)
    return text


def apply_mandarin(n, blocks):
    """Fill data/<book>/mandarin/chNN.json ([[cantonese, mandarin], ...]) into the final text blocks.
    Exact text matches survive OCR blocks being dropped or added; position is only a fallback when the
    lesson still has exactly as many blocks as translation pairs (the printed book's Mandarin is kept)."""
    path = os.path.join(DATA, BOOKS[BOOK]["out"], "mandarin", f"ch{n:02d}.json")
    if not os.path.exists(path):
        return
    pairs = json.load(open(path, encoding="utf-8"))
    pools = {}
    for b in blocks:
        pools.setdefault(b["cn"], []).append(b)
    unmatched = []
    for k, (cn, md) in enumerate(pairs):
        if pool := pools.get(cn):
            pool.pop(0)["md"] = md
        else:
            unmatched.append((k, cn, md))
    if unmatched and len(pairs) == len(blocks):
        for k, cn, md in unmatched:
            if not blocks[k].get("md"):
                blocks[k]["md"] = md
                print(f"   mandarin ch{n:02d} #{k + 1}: source text changed; check the translation")
    elif unmatched:
        print(f"   mandarin ch{n:02d}: {len(unmatched)}/{len(pairs)} entries not matched to {len(blocks)} blocks")


EXAMPLE = re.compile(r"^(?:[A-Za-z][A-Za-z .,\-]*)?([\u3400-\u9fff][^（()）]*?)[（(]([^（()）]+)[）)]")


def phrases_section(items):
    """5.x 短語及句子練習: Mandarin explanatory paragraphs plus example lines 'Yale 粵語（普通話）'."""
    notes, rows, buf = [], [], []
    for _, l in items:
        t = clean(l["text"])
        if not t:
            continue
        if l.get("md"):
            t2 = clean(l["md"])
            rows.append([t, t2])
            continue
        m = EXAMPLE.match(l["text"].strip())
        if m:
            rows.append([clean(m.group(1)), clean(m.group(2))])
            continue
        if is_text_line(t) and len(t) >= 10:
            buf.append(t)
    if buf:
        notes.append("".join(buf))
    return {"columns": ["粵語", "普通話"], "rows": rows, "notes": notes}


def to_site(d):
    """Raw extraction -> the site schema used by tools/render.py (OpenCC s2hk, then data/advanced/fixes.json)."""
    from opencc import OpenCC
    cc = OpenCC("s2hk")
    fx = load_fixes()
    fixes = {**fx.get("global", {}), **fx.get("lessons", {}).get(str(d["lesson"]), {})}

    def norm(t):
        return apply_fixes(cc.convert(t), fixes)

    def norm_list(rows):
        return [[strip_punct(norm(c)) if k == 0 else norm(c) for k, c in enumerate(r)] for r in rows if norm(r[0]).strip()]

    def clean_vocab(rows):
        """Drop grammar-explanation rows that the table parser swallowed into the vocabulary list."""
        out = []
        for w, m in rows:
            if len(w) > 8 or re.search(r"[：（()）、，。]|用語|練習", w):
                continue
            out.append([w, m])
        return out

    phonetic = []
    for title, items in d["phonetic_raw"]:
        tb = generic_table(items)
        phonetic.append([norm(title), {"columns": tb["columns"], "rows": norm_list(tb["rows"]), "notes": [norm(t) for t in tb["notes"]]}])
    drop = set(fx.get("drop", {}).get(str(d["lesson"]), []))
    replace = fx.get("blocks", {}).get(str(d["lesson"]), {})
    phrases = []
    for title, items_ in d.get("phrases_raw", []):
        tb = phrases_section(items_)
        if tb["rows"] or tb["notes"]:
            phrases.append([norm(title), {"columns": tb["columns"], "rows": norm_list(tb["rows"]), "notes": [norm(t) for t in tb["notes"]]}])
    blocks = [{**b, "cn": norm(b["cn"]), "md": norm(b.get("md", "")), "speaker": norm(b["speaker"]), "heading": b.get("heading")} for b in d["blocks"]]
    kept, pending_heading = [], None
    for b in blocks:
        if pending_heading and not b.get("heading"):
            b["heading"] = pending_heading
        if b["cn"] in drop or not b["cn"] or re.fullmatch(r".{0,2}課文[一二]?", b["cn"]):
            pending_heading = b.get("heading")
            continue
        kept.append(b)
        pending_heading = None
    blocks = kept
    for k, v in replace.items():  # 1-based index in the post-drop list (= review numbering)
        if 1 <= int(k) <= len(blocks):
            blocks[int(k) - 1]["cn"] = v
    apply_mandarin(d["lesson"], blocks)
    notes_html = ""
    if d["notes"]:
        notes_html = "<h3>語義文化註釋</h3>\n" + "\n".join(f"<p>{norm(t)}</p>" for t in d["notes"])
    return {"lesson": d["lesson"], "title": norm(d["title"]), "blocks": blocks,
            "vocab": clean_vocab(norm_list(d["vocab"])),
            "difficult": [[w, None, m] for w, m in norm_list(d["difficult"])],
            "extra": [[norm(t), norm_list(rows)] for t, rows in d["extra"]],
            "phonetic_title": "4 語音練習", "phonetic": phonetic, "phrases": phrases, "roman_overrides": {}, "notes_html": notes_html}


def main(argv):
    args = argv[1:]
    if "--book" in args:
        k = args.index("--book")
        use_book(args[k + 1])
        del args[k:k + 2]
    for a in args:
        n = int(a)
        d = extract(n)
        json.dump(d, open(os.path.join(out_dir(), f"ch{n:02d}.raw.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(to_site(d), open(os.path.join(out_dir(), f"ch{n:02d}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"== ch{n:02d} {TITLES[n]}: blocks={len(d['blocks'])} vocab={len(d['vocab'])} difficult={len(d['difficult'])} "
              f"extra={[(t, len(r)) for t, r in d['extra']]} phonetic={[(t, len(r)) for t, r in d['phonetic_raw']]} notes={len(d['notes'])}")
        print("   sections:", d["sections"])
        print("   issues:", d["issues"])


if __name__ == "__main__":
    main(sys.argv)
