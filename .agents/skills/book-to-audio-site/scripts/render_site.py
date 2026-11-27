#!/usr/bin/env python3
"""Render a data-driven audio textbook website from book.json + lessons/chNN.json.

Usage:
  python3 render_site.py <book-dir> [--output <dir>]
"""
import argparse
import html
import json
import os
import shutil
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")


def esc(s):
    return html.escape(str(s), quote=False)


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def time_attrs(audio, t, focusable=True):
    if not t or t[0] is None:
        return ""
    return f' data-audio="{audio}" data-start="{t[0]:.2f}"' + (' tabindex="0"' if focusable else "")


def table(headers, rows, labelledby, audio=None, times=None, split=False):
    cls = f"tbl-{len(headers)}"
    out = [f'<div class="table-wrap" role="region" aria-labelledby="{labelledby}">', f'<table class="{cls}">',
           "<colgroup>" + "<col>" * len(headers) + "</colgroup>", "  <thead>  <tr>" + "".join(f'<th scope="col">{h}</th>' for h in headers) + "</tr>  </thead>", "  <tbody>"]
    for k, r in enumerate(rows):
        cells = []
        for i, (c, v) in enumerate(r):
            tag = "th" if i == 0 else "td"
            attrs = f' class="{c}"' + (' scope="row"' if i == 0 else f" style='--label:\"{headers[i]}\"'")
            if split and audio:
                t = times[k] if times and k < len(times) else None
                target = [t[1] if t else None] if i >= 2 else [t[0] if t else None]
                attrs += time_attrs(audio, target, focusable=(i in (0, 2)))
            cells.append(f'<{tag}{attrs}>{v}</{tag}>' if v else f'<{tag}{attrs}></{tag}>')
        t = times[k] if times and k < len(times) else None
        out.append("    <tr" + (time_attrs(audio, t) if audio and not split else "") + ">" + "".join(cells) + "</tr>")
    out += ["  </tbody>", "</table>", "</div>"]
    return "\n".join(out)


def ruby_html(block):
    reading = block.get("reading")
    if isinstance(reading, list):
        return "".join(f"<ruby>{esc(t)}<rt>{esc(nfc(y))}</rt></ruby>" if y else esc(t) for t, y in reading)
    if block.get("ruby"):
        return block["ruby"]
    return esc(block.get("source", block.get("cn", block.get("text", ""))))


def h3(title, id_):
    return f'<h3 id="{id_}">{esc(title)}</h3>'


def render_section(book, data, sec, lesson_no):
    key = sec["key"]
    times = data.get("times", {})
    if key == "lesson":
        blocks = []
        for b in data.get("blocks", []):
            start = b.get("start")
            attrs = time_attrs("lesson", [start] if isinstance(start, (int, float)) else None)
            md = f'\n    <p class="md" lang="zh">{esc(b.get("translation", b.get("md", "")))}</p>' if b.get("translation", b.get("md", "")) else ""
            blocks.append(f'  <article class="line-block"{attrs}>\n    <div class="line-head"><span class="speaker">{esc(b.get("speaker", ""))}</span></div>\n    <p class="cn">{ruby_html(b)}</p>{md}\n  </article>')
        inner = '<div class="dialogue">\n' + "\n".join(blocks) + "\n</div>"
        if data.get("notes_html"):
            inner += '\n<div class="notes">\n' + data["notes_html"] + "\n</div>"
        return inner
    if key == "vocab":
        rows = [[("word", esc(v[0])), ("jyutping", esc(nfc(v[2])) if len(v) > 2 and v[2] else ""), ("meaning", esc(v[1]) if len(v) > 1 else "")] for v in data.get("vocab", [])]
        return table(["詞語", "粵拼", "釋義"], rows, "vocab", "vocab", times.get("vocab"))
    if key == "difficult":
        entries = data.get("difficult", [])
        rows = [[("word", esc(v[0] if isinstance(v, list) else v)), ("jyutping", esc(nfc(v[1])) if isinstance(v, list) and len(v) > 1 and v[1] else "")] for v in entries]
        return table(["字詞", "粵拼"], rows, "difficult", "difficult", times.get("difficult"))
    if key == "extra":
        parts, ex_times = [], times.get("extra", [])
        for i, (title, items) in enumerate(data.get("extra", []), 1):
            has_meaning = any(len(r) > 1 and r[1] for r in items)
            rows = [[("word", esc(r[0])), ("jyutping", esc(nfc(r[2])) if len(r) > 2 and r[2] else "")] + ([("meaning", esc(r[1]))] if has_meaning else []) for r in items]
            parts.append(h3(title, f"extra-{i}") + "\n" + table(["詞語", "粵拼", "釋義"] if has_meaning else ["詞語", "粵拼"], rows, f"extra-{i}", "extra", ex_times[i - 1] if i <= len(ex_times) else None))
        return "\n\n".join(parts)
    if key == "phonetic":
        parts, ph_times = [], times.get("phonetic", [])
        for i, (title, items) in enumerate(data.get("phonetic", []), 1):
            rows = [[("word", esc(it[0])), ("jyutping", esc(nfc(it[2])) if len(it) > 2 and it[2] else ""), ("word", esc(it[1]) if len(it) > 1 else ""),
                     ("jyutping", esc(nfc(it[3])) if len(it) > 3 and it[3] else "")] for it in items]
            parts.append(h3(title, f"phon-{i}") + "\n" + table(["字", "粵拼", "詞例", "粵拼"], rows, f"phon-{i}", "phonetic", ph_times[i - 1] if i <= len(ph_times) else None, split=True))
        return "\n\n".join(parts)
    return ""


def render_page(book, data, css, js, template):
    n = data["lesson"]
    nav = '<nav class="nav" aria-label="課文章節">\n  <a href="../index.html">目錄</a>\n' + "\n".join(f'  <a href="#{s["key"]}">{esc(s["title"].split(" ", 1)[-1])}</a>' for s in book["sections"]) + "\n</nav>"
    parts = []
    for sec in book["sections"]:
        key = sec["key"]
        title = data.get("phonetic_title", sec["title"]) if key == "phonetic" else sec["title"]
        inner = render_section(book, data, sec, n)
        audio_name = book.get("audio_pattern", "Lesson{lesson:02d}_{index}.mp3").format(lesson=n, index=sec["audio_index"])
        parts.append(f'<section class="section" id="{key}">\n  <h2 class="section-title" id="{key}-title">{esc(title)}</h2>\n  <audio data-section="{key}" preload="none" src="../audio/{esc(audio_name)}"></audio>\n{inner}\n</section>')
    values = {
        "LANG": esc(book.get("language", "zh-Hant")),
        "TITLE": esc(f'第{n}課 {data["title"]} — {book["title"]}'),
        "H1": esc(f'第{n}課 {data["title"]}'),
        "SUBTITLE": esc(book.get("subtitle", "")),
        "NAV": nav,
        "BODY": "\n".join(parts),
        "FOOTER": esc(f'{book["title"]} · 第{n}課'),
        "CSS": css,
        "JS": js,
    }
    out = template
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def render_index(book, lessons, css, template):
    items = "\n".join(f'<li><a href="lessons/ch{d["lesson"]:02d}.html"><span class="no">第{d["lesson"]}課</span><span>{esc(d["title"])}</span></a></li>' for d in lessons)
    body = f'<nav class="toc" aria-label="課程目錄">\n<ul>\n{items}\n</ul>\n</nav>'
    values = {"LANG": esc(book.get("language", "zh-Hant")), "TITLE": esc(book["title"]), "H1": esc(book["title"]),
              "SUBTITLE": esc(book.get("subtitle", "")), "NAV": "", "BODY": body, "FOOTER": esc(book["title"]), "CSS": css, "JS": ""}
    out = template
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book_dir")
    ap.add_argument("--output")
    args = ap.parse_args()
    root = os.path.abspath(args.book_dir)
    book = json.load(open(os.path.join(root, "book.json"), encoding="utf-8"))
    out = os.path.abspath(args.output or os.path.join(root, book.get("output_dir", "site")))
    os.makedirs(os.path.join(out, "lessons"), exist_ok=True)
    os.makedirs(os.path.join(out, "audio"), exist_ok=True)
    css = open(os.path.join(ASSETS, "site.css"), encoding="utf-8").read()
    js = open(os.path.join(ASSETS, "site.js"), encoding="utf-8").read()
    template = open(os.path.join(ASSETS, "site-template.html"), encoding="utf-8").read()
    lessons = []
    for name in sorted(os.listdir(os.path.join(root, book.get("lessons_dir", "lessons")))):
        if not re_match(name):
            continue
        data = json.load(open(os.path.join(root, book.get("lessons_dir", "lessons"), name), encoding="utf-8"))
        lessons.append(data)
        page = render_page(book, data, css, js, template)
        with open(os.path.join(out, "lessons", f'ch{data["lesson"]:02d}.html'), "w", encoding="utf-8") as f:
            f.write(page)
        for sec in book["sections"]:
            audio_name = book.get("audio_pattern", "Lesson{lesson:02d}_{index}.mp3").format(lesson=data["lesson"], index=sec["audio_index"])
            src = os.path.join(root, book.get("audio_dir", "audio"), audio_name)
            if os.path.exists(src):
                dst = os.path.join(out, "audio", audio_name)
                if os.path.abspath(src) != os.path.abspath(dst):
                    shutil.copy2(src, dst)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_index(book, lessons, css, template))
    print(f"Rendered {len(lessons)} lessons -> {out}")


def re_match(name):
    return name.endswith(".json") and name.startswith("ch")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
