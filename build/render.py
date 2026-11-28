#!/usr/bin/env python3
"""Render every lesson page from build/lessons/chNN.json through one template.

All chapters share the same CSS, sticky nav, audio bars, tables, footer and audio
behaviour (one clip at a time, click a line to seek the lesson recording).

Usage:
  python3 build/render.py data build/lessons/ch01.json [...]   # write lessons/chNN.html
  python3 build/render.py extract lessons/ch01.html [...]      # legacy page -> build/lessons/chNN.json
"""
import html
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CSS = """\
:root{ --fs-xs:.8125rem; --fs-sm:.875rem; --fs-md:.9375rem; --fs-base:1rem; --fs-body:1.0625rem; --fs-lg:1.25rem; --fs-xl:1.5rem; --fs-2xl:2rem;
  --ink:#2a2a2a; --ink-2:#5a5a5a; --ink-3:#8c8c8c; --paper:#fdfcfa; --panel:#f5f4f0; --line:#e4e2dc; --line-2:#c9c7c0;
  --accent:#b23b2e; --accent-soft:#f8ebe8; --nav-h:2.85rem; }
*{ box-sizing:border-box; }
html{ -webkit-text-size-adjust:100%; text-size-adjust:100%; scroll-padding-top:calc(var(--nav-h) + env(safe-area-inset-top,0px) + 1rem); scroll-padding-bottom:calc(4.5rem + env(safe-area-inset-bottom,0px)); }
body{ margin:0; padding-bottom:env(safe-area-inset-bottom,0px); font-family:"Noto Serif TC","Source Han Serif TC","PMingLiu","Songti TC",serif; font-size:var(--fs-body); line-height:1.7; color:var(--ink); background:var(--paper); overflow-wrap:break-word; }
.container{ max-width:50rem; min-inline-size:0; margin:0 auto; padding:0 1.25rem 3rem; }
h1{ font-size:var(--fs-2xl); font-weight:700; line-height:1.3; text-align:center; margin:2.5rem 0 .5rem; text-wrap:balance; }
.subtitle{ margin:0 0 2rem; text-align:center; font-size:var(--fs-sm); color:var(--ink-3); }
.nav{ position:sticky; top:0; z-index:100; display:flex; flex-wrap:wrap; gap:.25rem 1.5rem; margin:0 -1.25rem 1rem; padding:.65rem 1.25rem; background:rgba(253,252,250,.94); backdrop-filter:blur(8px); border-bottom:1px solid var(--line); font-size:var(--fs-sm); }
.nav a{ color:var(--ink-2); text-decoration:none; }
.nav a:hover{ color:var(--accent); }
.section{ min-inline-size:0; margin:3rem 0; scroll-margin-top:calc(var(--nav-h) + env(safe-area-inset-top,0px) + 1rem); }
.section-title{ margin:0 0 .75rem; padding-bottom:.5rem; font-size:var(--fs-xl); font-weight:600; line-height:1.3; border-bottom:2px solid var(--line-2); text-wrap:balance; }
h3{ margin:1.75rem 0 .5rem; font-size:var(--fs-base); font-weight:600; line-height:1.4; color:var(--ink-2); }

audio[data-section]{ display:none; }

.dialogue{ display:grid; grid-template-columns:minmax(0,1fr); gap:.875rem; min-inline-size:0; }
.line-block{ min-inline-size:0; max-inline-size:100%; overflow-wrap:anywhere; margin:0; padding:.8rem 1rem .9rem 1.1rem; background:var(--panel); border-inline-start:3px solid transparent; border-radius:0 .5rem .5rem 0; transition:background-color .2s, border-color .2s; }
.line-block.active{ background:var(--accent-soft); border-inline-start-color:var(--accent); }
.line-head{ margin-bottom:.1rem; }
.speaker{ font-size:var(--fs-base); font-weight:600; color:var(--accent); }
.playable{ cursor:pointer; }
.line-block:focus-visible, tr[data-audio]:focus-visible{ outline:2px solid var(--accent); outline-offset:-2px; }
.cn{ min-inline-size:0; overflow-wrap:anywhere; margin:0; font-size:var(--fs-lg); line-height:1.75; }
.cn ruby{ ruby-position:over; ruby-align:center; margin-inline:.04em; }
.cn rt{ overflow-wrap:anywhere; font-size:.58em; font-family:inherit; font-weight:400; line-height:1.3; letter-spacing:0; color:var(--ink-2); }
.md{ margin:.2rem 0 0; font-size:var(--fs-md); line-height:1.65; color:var(--ink-2); text-wrap:pretty; }
.notes p{ margin:.5rem 0; }

.table-wrap{ min-inline-size:0; max-width:100%; margin:0 0 1.5rem; border:1px solid var(--line); border-radius:.375rem; container-type:inline-size; }
table{ width:100%; min-inline-size:0; border-collapse:separate; border-spacing:0; font-size:var(--fs-md); }
th, td{ overflow-wrap:anywhere; padding:.45rem .8rem; line-height:1.5rem; text-align:start; vertical-align:top; border-bottom:1px solid var(--line); }
thead th{ position:sticky; top:var(--nav-h); z-index:1; background:var(--panel); color:var(--ink-2); font-size:var(--fs-sm); font-weight:600; white-space:nowrap; border-bottom:1px solid var(--line-2); }
tbody th{ font-size:var(--fs-base); font-weight:600; color:var(--ink); white-space:nowrap; }
tbody tr:last-child > *{ border-bottom:0; }
tbody tr:nth-child(even){ background:rgba(0,0,0,.02); }
tbody tr:hover{ background:var(--accent-soft); }
tbody tr.active{ background:var(--accent-soft); box-shadow:inset 3px 0 0 var(--accent); }
tbody th.active, tbody td.active{ background:var(--accent-soft); }
.jyutping{ color:var(--ink-2); font-size:var(--fs-sm); }
.meaning{ color:var(--ink-2); }
.tbl-2 col:nth-child(1){ width:40%; } .tbl-2 col:nth-child(2){ width:60%; }
.tbl-3 col:nth-child(1){ width:30%; } .tbl-3 col:nth-child(2){ width:32%; } .tbl-3 col:nth-child(3){ width:38%; }
.tbl-4 col:nth-child(1){ width:14%; } .tbl-4 col:nth-child(2){ width:30%; } .tbl-4 col:nth-child(3){ width:26%; } .tbl-4 col:nth-child(4){ width:30%; }
@container (width < 30rem){
  thead{ display:none; }
  table, tbody, tr, th, td{ display:block; }
  tr{ padding:.5rem .8rem; border-bottom:1px solid var(--line); }
  tbody tr:last-child{ border-bottom:0; }
  th, td{ padding:.1rem 0; border:0; }
  tbody th{ font-size:var(--fs-body); white-space:normal; }
  td.jyutping, td.meaning{ display:flex; gap:.6rem; }
  td.jyutping::before, td.meaning::before{ content:var(--label, ""); flex:none; min-width:2.6rem; padding-top:.25rem; font-size:var(--fs-xs); font-weight:600; color:var(--ink-3); }
  td:empty{ display:none; }
}

#global-stop{ position:fixed; right:calc(1.25rem + env(safe-area-inset-right,0px)); bottom:calc(1.25rem + env(safe-area-inset-bottom,0px)); display:none; align-items:center; justify-content:center; min-width:2.75rem; min-height:2.75rem; aspect-ratio:1; padding:0; border:0; border-radius:50%; background:var(--accent); color:#fff; font-size:1.25rem; line-height:1; cursor:pointer; z-index:9999; box-shadow:0 .25rem .75rem rgba(0,0,0,.25); }
#global-stop:hover{ background:#9a3025; }
#global-locate{ position:fixed; right:calc(1.25rem + env(safe-area-inset-right,0px)); bottom:calc(4.75rem + env(safe-area-inset-bottom,0px)); display:none; align-items:center; justify-content:center; width:2.75rem; min-width:2.75rem; height:2.75rem; min-height:2.75rem; padding:0; border:1px solid var(--line-2); border-radius:50%; background:rgba(255,255,255,.96); color:var(--accent); font:inherit; font-size:0; cursor:pointer; z-index:9998; box-shadow:0 .25rem .75rem rgba(0,0,0,.18); }
#global-locate::before{ content:"◎"; font-size:1.2rem; }
#global-locate:hover{ border-color:var(--accent); }
footer{ margin-top:4rem; padding:1.25rem 0; text-align:center; font-size:var(--fs-xs); color:var(--ink-3); }
@media (max-width:40rem){
  :root{ --nav-h:4.85rem; }
  .nav{ position:fixed; top:env(safe-area-inset-top,0px); left:0; right:0; margin:0; padding:.65rem 1rem; gap:.25rem 1rem; }
  .container{ padding-top:calc(var(--nav-h) + env(safe-area-inset-top,0px) + 1rem); }
  #global-stop{ left:auto; right:calc(1rem + env(safe-area-inset-right,0px)); transform:none; bottom:calc(.75rem + env(safe-area-inset-bottom,0px)); width:2.75rem; min-width:2.75rem; height:2.75rem; min-height:2.75rem; border-radius:50%; font-size:0; }
  #global-stop::before{ content:"❚❚"; font-size:1rem; }
  #global-stop::after{ display:none; }
  #global-locate{ right:calc(1rem + env(safe-area-inset-right,0px)); bottom:calc(4.5rem + env(safe-area-inset-bottom,0px)); }
}
"""

NAV = """<nav class="nav" aria-label="課文章節">
  <a href="../index.html">目錄</a>
  <a href="#lesson">課文</a>
  <a href="#vocab">生詞</a>
  <a href="#difficult">難讀字詞</a>
  <a href="#extra">附加詞彙</a>
  <a href="#phonetic">語音練習</a>
</nav>"""

JS = """<script>(function(){
var audios={},list=[];
Array.prototype.forEach.call(document.querySelectorAll('audio[data-section]'),function(a){audios[a.getAttribute('data-section')]=a;list.push(a)});
var btn=document.getElementById('global-stop'),locateBtn=document.getElementById('global-locate'),playingSection=null;
function updateBtn(){var playing=list.filter(function(a){return !a.paused}),any=playing.length>0;playingSection=any?playing[0].getAttribute('data-section'):null;btn.style.display=any?'flex':'none';updateLocate()}
document.addEventListener('play',function(e){if(e.target&&e.target.tagName==='AUDIO'){list.forEach(function(a){if(a!==e.target){a.pause()}})}},true);
list.forEach(function(a){a.addEventListener('play',updateBtn);a.addEventListener('pause',updateBtn);a.addEventListener('ended',updateBtn)});
btn.addEventListener('click',function(){list.forEach(function(a){a.pause()})});
function seek(a,t){
  var go=function(){if(a.seekable.length&&a.seekable.end(a.seekable.length-1)>=t){a.currentTime=t;a.play();return}var p=a.play();if(p&&p.catch){p.catch(function(){})}setTimeout(go,150)};
  if(a.readyState>=1){go()}else{a.addEventListener('loadedmetadata',go,{once:true});a.load()}}
var targets=Array.prototype.slice.call(document.querySelectorAll('[data-start][data-audio]'));
var nav=document.querySelector('.nav');
if(nav){var syncNav=function(){document.documentElement.style.setProperty('--nav-h',nav.offsetHeight+'px')};if(window.ResizeObserver){new ResizeObserver(syncNav).observe(nav)}window.addEventListener('resize',syncNav);syncNav()}
var lastUserScroll=0;
['wheel','touchstart'].forEach(function(ev){document.addEventListener(ev,function(){lastUserScroll=Date.now()},{passive:true})});
function reveal(el,force){if(!el||(!force&&Date.now()-lastUserScroll<2000)){return}var r=el.getBoundingClientRect(),top=Math.max(80,innerHeight*0.18),bottom=innerHeight*0.82;if(force||r.top<top||r.bottom>bottom){el.scrollIntoView({behavior:(document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches)?'auto':'smooth',block:'center'})}}
function updateLocate(){var el=playingSection==='lesson'?current:item;if(!playingSection||!el){locateBtn.style.display='none';return}var r=el.getBoundingClientRect(),top=(nav?nav.getBoundingClientRect().bottom:0)+8,bottom=innerHeight-88;locateBtn.style.display=(r.bottom>top&&r.top<bottom)?'none':'flex'}
window.addEventListener('scroll',updateLocate,{passive:true});window.addEventListener('resize',updateLocate);
targets.forEach(function(el){var a=audios[el.getAttribute('data-audio')],t=parseFloat(el.getAttribute('data-start'));if(!a||isNaN(t)){return}
  el.classList.add('playable');
  el.addEventListener('click',function(){seek(a,t)});
  el.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();seek(a,t)}});
});
var lesson=audios.lesson;
if(lesson){
  var blocks=targets.filter(function(el){return el.getAttribute('data-audio')==='lesson'}),current=null;
  function highlight(){var t=lesson.currentTime,act=null;if(!lesson.paused){for(var i=blocks.length-1;i>=0;i--){if(t>=parseFloat(blocks[i].getAttribute('data-start'))-0.05){act=blocks[i];break}}}
    if(act!==current){if(current){current.classList.remove('active')}current=act;if(current){current.classList.add('active');reveal(current)}updateLocate()}}
  lesson.addEventListener('timeupdate',highlight);lesson.addEventListener('seeked',highlight);lesson.addEventListener('pause',highlight);lesson.addEventListener('ended',highlight);
}
var items=targets.filter(function(el){return el.tagName!=='ARTICLE'}),item=null;
function highlightItem(){var act=null,tt=-Infinity;list.forEach(function(a){if(!a.paused){var t=a.currentTime;items.forEach(function(el){var s=parseFloat(el.getAttribute('data-start'));if(el.getAttribute('data-audio')===a.getAttribute('data-section')&&t>=s-0.05&&s>tt){act=el;tt=s}})}});
  if(act!==item){if(item){item.classList.remove('active')}item=act;if(item){item.classList.add('active');reveal(item)}updateLocate()}}
list.forEach(function(a){a.addEventListener('timeupdate',highlightItem);a.addEventListener('seeked',highlightItem);a.addEventListener('pause',highlightItem);a.addEventListener('ended',highlightItem)});
locateBtn.addEventListener('click',function(){var el=playingSection==='lesson'?current:item;if(el){reveal(el,true)}else if(playingSection){var sec=document.getElementById(playingSection);if(sec){sec.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'})}}});
updateBtn()})();</script>"""

SECTION_ORDER = ["lesson", "vocab", "difficult", "extra", "phonetic"]
SECTION_TITLES = {"lesson": "1 課文", "vocab": "2.1 生詞", "difficult": "2.2 難讀字詞", "extra": "3 附加詞彙"}
AUDIO_INDEX = {"lesson": 1, "vocab": 2, "difficult": 3, "extra": 4, "phonetic": 5}


def esc(s):
    return html.escape(s, quote=False)


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def audio_el(n, key):
    """Hidden media element for a section; playback is driven by clicking sentences / table rows."""
    return f'<audio data-section="{key}" preload="none" src="../audio/Lesson{n:02d}_{AUDIO_INDEX[key]}.mp3"></audio>'


def page(n, title, body):
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>第{n}課 {esc(title)} — 粵語速成 中級</title>
<style>
{CSS}</style>
</head>
<body>
<div class="container">
<h1>第{n}課 {esc(title)}</h1>
<p class="subtitle">粵語速成 中級教材</p>
{NAV}
{body}
<footer>粵語速成 中級教材 · 第{n}課 · Generated by LeoneZhu</footer>
</div>
<button id="global-stop" type="button" title="停止所有音頻" aria-label="停止所有音頻">❚❚</button>
<button id="global-locate" type="button" title="定位到當前播放" aria-label="定位到當前播放"></button>
{JS}
</body>
</html>
"""


# ---------------------------------------------------------------- html builders
def time_attrs(audio, t, focusable=True):
    """data-audio / data-start attributes for a clickable element; t is [start, ...] or None."""
    if not t or t[0] is None:
        return ""
    return f' data-audio="{audio}" data-start="{t[0]:.2f}"' + (' tabindex="0"' if focusable else "")


def table(headers, rows, labelledby, audio=None, times=None, split=False):
    """headers: column names; rows: list of [(class, text)] per cell (first cell is the row header);
    times: per-row timings in the section audio. split=True gives phonetic rows two independent
    targets: cells 0/1 use the character start, cells 2/3 use the example-word start."""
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


def ruby(text, R):
    """Cantonese text with each word's Yale reading as ruby annotation above it."""
    toks, problems = R.tokens(text)
    parts = []
    for t, y in toks:
        parts.append(f"<ruby>{esc(t)}<rt>{esc(nfc(y))}</rt></ruby>" if y else esc(t))
    return "".join(parts), problems


def h3(title, id_):
    return f'<h3 id="{id_}">{esc(title)}</h3>'


# ---------------------------------------------------------------- render from data
def render_data(data, romanizer, write=True):
    n = data["lesson"]
    ov = data.get("roman_overrides", {})

    def w(item):  # a word entry may be a bare string or [word, reading override]
        return item[0] if isinstance(item, list) else item

    table_words = [v[0] for v in data["vocab"]] + [w(v) for v in data["difficult"]] \
        + [r[0] for sub in data["extra"] for r in sub[1]] + [x for sub in data["phonetic"] for it in sub[1] for x in it[:2]]
    R = romanizer(ov, [x for x in table_words if x])
    problems = []

    def rom(x):
        r, p = R.word(x)
        problems.extend([(x, q) for q in p])
        return nfc(r)

    def ov_reading(item, i):
        return nfc(item[i]) if isinstance(item, list) and len(item) > i and item[i] else None

    # ---- lesson
    times = data.get("times", {})
    blocks = []
    for b in data["blocks"]:
        cn, p = ruby(b["cn"], R)
        problems.extend([(b["cn"][:12], x) for x in p])
        head = f'<div class="line-head"><span class="speaker">{esc(b["speaker"])}</span></div>'
        md = f'\n    <p class="md" lang="zh">{esc(b["md"])}</p>' if b.get("md") else ""
        blocks.append(f'  <article class="line-block"{time_attrs("lesson", [b.get("start")])}>\n    {head}\n    <p class="cn">{cn}</p>{md}\n  </article>')
    lesson = '<div class="dialogue">\n' + "\n".join(blocks) + "\n</div>"
    if data.get("notes_html"):
        lesson += '\n<div class="notes">\n' + data["notes_html"] + "\n</div>"
    # ---- vocab
    rows = [[("word", esc(v[0])), ("jyutping", ov_reading(v, 2) or rom(v[0])), ("meaning", esc(v[1]) if len(v) > 1 else "")] for v in data["vocab"]]
    vocab = table(["詞語", "粵拼", "釋義"], rows, "vocab", "vocab", times.get("vocab"))
    # ---- difficult
    rows = [[("word", esc(w(v))), ("jyutping", ov_reading(v, 1) or rom(w(v)))] for v in data["difficult"]]
    difficult = table(["字詞", "粵拼"], rows, "difficult", "difficult", times.get("difficult"))
    # ---- extra
    extra_parts = []
    ex_times = times.get("extra", [])
    for i, (title, items) in enumerate(data["extra"], 1):
        has_meaning = any(len(r) > 1 and r[1] for r in items)
        rows = [[("word", esc(r[0])), ("jyutping", rom(r[0]))] + ([("meaning", esc(r[1]))] if has_meaning else []) for r in items]
        extra_parts.append(h3(title, f"extra-{i}") + "\n" + table(["詞語", "粵拼", "釋義"] if has_meaning else ["詞語", "粵拼"], rows, f"extra-{i}", "extra", ex_times[i - 1] if i <= len(ex_times) else None))
    extra = "\n\n".join(extra_parts)
    # ---- phonetic
    ph_parts = []
    ph_times = times.get("phonetic", [])
    for i, (title, items) in enumerate(data["phonetic"], 1):
        rows = [[("word", esc(it[0])), ("jyutping", ov_reading(it, 2) or (rom(it[0]) if it[0] else "")), ("word", esc(it[1]) if len(it) > 1 else ""),
                 ("jyutping", ov_reading(it, 3) or (rom(it[1]) if len(it) > 1 and it[1] else ""))] for it in items]
        ph_parts.append(h3(title, f"phon-{i}") + "\n" + table(["字", "粵拼", "詞例", "粵拼"], rows, f"phon-{i}", "phonetic", ph_times[i - 1] if i <= len(ph_times) else None, split=True))
    phonetic = "\n\n".join(ph_parts)

    parts = []
    for key, stitle, id_, inner in [("lesson", SECTION_TITLES["lesson"], "lesson", lesson), ("vocab", SECTION_TITLES["vocab"], "vocab", vocab),
                                    ("difficult", SECTION_TITLES["difficult"], "difficult", difficult), ("extra", SECTION_TITLES["extra"], "extra", extra),
                                    ("phonetic", data.get("phonetic_title", "4 語音練習：粵普聲母相異字例"), "phonetic", phonetic)]:
        parts.append(f'<section class="section" id="{key}">\n  <h2 class="section-title" id="{id_}-title">{esc(stitle)}</h2>\n  {audio_el(n, key)}\n{inner}\n</section>')
    out = page(n, data["title"], "\n".join(parts))
    if write:
        path = os.path.join(ROOT, "lessons", f"ch{n:02d}.html")
        open(path, "w", encoding="utf-8").write(out)
    if problems:
        print(f"[ch{n:02d}] romanization problems:", problems[:20])
    return out


# ---------------------------------------------------------------- legacy page -> data
SECTION_RE = re.compile(r'<div class="section" id="(lesson|vocab|difficult|extra|phonetic)">')
SPAN_RE = r'<span class="{cls}">(.*?)</span>'


def inner_divs(src, cls):
    """Inner HTML of every <div class="cls"> using depth matching."""
    out, pos, tag = [], 0, f'<div class="{cls}">'
    while True:
        i = src.find(tag, pos)
        if i < 0:
            return out
        j, depth = i + len(tag), 1
        for m in re.finditer(r"<div\b|</div>", src[j:]):
            depth += 1 if m.group(0).startswith("<div") else -1
            if depth == 0:
                out.append(src[j:j + m.start()])
                pos = j + m.end()
                break
        else:
            return out


def extract_sections(src):
    """{section id: inner html, id_title: title} for the five sections of an existing lesson page."""
    marks = list(SECTION_RE.finditer(src))
    out = {}
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else min(c for c in (src.find(x, start) for x in ("</div>\n<footer", "</div>\n<button", "<script")) if c != -1)
        chunk = src[start:end]
        tm = re.match(r'\s*<div class="section-title">(.*?)</div>', chunk, re.S)
        out[m.group(1) + "_title"] = html.unescape(tm.group(1)).strip() if tm else ""
        chunk = chunk[tm.end():] if tm else chunk
        chunk = re.sub(r'<div class="audio-bar">.*?</div>\s*', "", chunk, count=1, flags=re.S)
        chunk = re.sub(r"<!--.*?-->", "", chunk, flags=re.S).strip()
        out[m.group(1)] = re.sub(r"\s*</div>\s*$", "", chunk, count=1).strip("\n")
    return out


def first_tok(s):
    return re.split(r"[\s〔（(]", s.strip(), maxsplit=1)[0]


def parse_tables(chunk):
    """[(h3 title or '', [[cell text, ...], ...]), ...] in document order."""
    out, title = [], ""
    for m in re.finditer(r"<h3[^>]*>(.*?)</h3>|<table[^>]*>(.*?)</table>", chunk, re.S):
        if m.group(1) is not None:
            title = html.unescape(re.sub(r"<.*?>", "", m.group(1))).strip()
            continue
        rows = []
        for r in re.findall(r"<tr>(.*?)</tr>", m.group(2), re.S):
            cells = re.findall(r"<(th|td)(?:\s+class=\"[^\"]*\")?\s*>(.*?)</\1>", r, re.S)
            if cells and cells[0][0] == "td":
                rows.append([html.unescape(re.sub(r"<.*?>", "", c[1])).strip() for c in cells])
        out.append((title, rows))
        title = ""
    return out


def parse_legacy(path):
    n = int(re.search(r"ch(\d\d)\.html", path).group(1))
    src = open(path, encoding="utf-8").read()
    title = re.search(r"<h1>.*?課\s*(.*?)</h1>", src, re.S).group(1).strip()
    sec = extract_sections(src)

    def span(block, cls):
        m = re.search(SPAN_RE.format(cls=cls), block, re.S)
        return html.unescape(m.group(1)).strip() if m else ""

    blocks = []
    lesson = sec.get("lesson", "")
    for b in inner_divs(lesson, "dialogue-block"):
        spk = re.search(r'<div class="speaker">(.*?)</div>', b, re.S)
        item = {"speaker": html.unescape(spk.group(1)).strip() if spk else "旁白", "cn": span(b, "cantonese"), "md": span(b, "mandarin"),
                "py_book": span(b, "pinyin") or None, "start": None}
        if not item["cn"]:
            continue
        prev = blocks[-1] if blocks else None
        if prev and prev["speaker"] == item["speaker"] and re.search(r"[，、；：,;:]$", prev["cn"]):
            prev["cn"] += item["cn"]
            prev["md"] = (prev["md"] or "") + (item["md"] or "")
            prev["py_book"] = (prev["py_book"] or "") + " " + (item["py_book"] or "")
        else:
            blocks.append(item)
    notes_html = "\n".join(m.group(0) for m in re.finditer(r"<h3.*?</h3>|<p[ >].*?</p>|<div class=\"scenario-desc\">.*?</div>", lesson, re.S)).strip()

    vocab = [[r[0], r[2] if len(r) > 2 else ""] for _, rows in parse_tables(sec.get("vocab", "")) for r in rows]
    difficult = [r[0] for _, rows in parse_tables(sec.get("difficult", "")) for r in rows]
    extra = [[t, [[r[0], r[2] if len(r) > 2 and r[2] != r[0] else ""] for r in rows]] for t, rows in parse_tables(sec.get("extra", ""))]
    phonetic = []
    for t, rows in parse_tables(sec.get("phonetic", "")):
        items = []
        for r in rows:
            if len(r) >= 4:
                items.append([r[0], r[2]])
            elif len(r) == 3:
                items.append([first_tok(r[1]), first_tok(r[0])])
            elif len(r) == 2:
                if re.search(r"\s", r[0]):
                    items.append([first_tok(r[0]), first_tok(r[1])])
                elif re.search(r"[\u3400-\u4dbf\u4e00-\u9fff]", r[1] or ""):
                    items.append([r[0], first_tok(r[1])])
                else:
                    items.append([r[0], ""])
            elif r:
                items.append([first_tok(r[0]), ""])
        phonetic.append([t, items])
    return {"lesson": n, "title": title, "blocks": blocks, "vocab": vocab, "difficult": difficult, "extra": extra,
            "phonetic_title": sec.get("phonetic_title") or "4 語音練習", "phonetic": phonetic, "roman_overrides": {}, "notes_html": notes_html}


def normalize_data(data):
    """Older JSON: blocks as [speaker, cn, md] lists and extra_pairs -> extra rows [word, meaning]."""
    pairs = data.pop("extra_pairs", {})
    data["blocks"] = [b if isinstance(b, dict) else {"speaker": b[0], "cn": b[1], "md": b[2] if len(b) > 2 else "", "start": None} for b in data["blocks"]]
    data["extra"] = [[t, [[(r[0] if isinstance(r, list) else r), (r[1] if isinstance(r, list) and len(r) > 1 else pairs.get(r[0] if isinstance(r, list) else r, ""))] for r in rows]] for t, rows in data["extra"]]
    return data


def main(argv):
    mode = argv[1]
    if mode == "data":
        sys.path.insert(0, HERE)
        from yale import Romanizer
        for p in argv[2:]:
            data = normalize_data(json.load(open(p, encoding="utf-8")))
            out = render_data(data, Romanizer)
            print("wrote", f"lessons/ch{data['lesson']:02d}.html", len(out), "bytes")
    elif mode == "extract":
        for p in argv[2:]:
            data = parse_legacy(p)
            out = os.path.join(HERE, "lessons", f"ch{data['lesson']:02d}.json")
            json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("extracted", out, f"blocks={len(data['blocks'])} vocab={len(data['vocab'])} extra={sum(len(s[1]) for s in data['extra'])} phonetic={sum(len(s[1]) for s in data['phonetic'])}")


if __name__ == "__main__":
    main(sys.argv)
