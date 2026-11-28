#!/usr/bin/env python3
"""Render every lesson page from data/<course>/chNN.json through one template, and the course hub.

All chapters of every course share the same CSS, sticky nav, audio bars, tables, footer and audio
behaviour (one clip at a time, click a line to seek the lesson recording). Courses (level label,
data dir, output dir, audio dir) are declared once in data/courses.json.

Usage:
  python3 tools/render.py data data/intermediate/ch01.json [...]   # write <course out_dir>/chNN.html
  python3 tools/render.py index                               # write index.html from courses.json + lesson data
  python3 tools/render.py all                                 # every course + index
  python3 tools/render.py extract lessons/intermediate/ch01.html [...]      # legacy page -> data/intermediate/chNN.json
"""
import glob
import html
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
COURSES_PATH = os.path.join(DATA, "courses.json")


def load_courses():
    return json.load(open(COURSES_PATH, encoding="utf-8"))


def default_course(courses=None):
    """The course assumed when none is given: the intermediate book, else the first declared."""
    courses = courses or load_courses()["courses"]
    return next((c for c in courses if c["id"] == "intermediate"), courses[0])


def course_for(path, courses=None):
    """Course config for a lesson data path; identified by its data_dir, defaults to the first course."""
    courses = courses or load_courses()["courses"]
    norm = os.path.normpath(path).replace("\\", "/")
    for c in courses:
        if f"/{c['data_dir']}/" in norm or norm.startswith(c["data_dir"] + "/"):
            return c
    return default_course(courses)


ROOT_CSS = """\
:root{ --fs-xs:.8125rem; --fs-sm:.875rem; --fs-md:.9375rem; --fs-base:1rem; --fs-body:1.0625rem; --fs-lg:1.25rem; --fs-xl:1.5rem; --fs-2xl:2rem;
  --ink:#2a2a2a; --ink-2:#5a5a5a; --ink-3:#8c8c8c; --paper:#fdfcfa; --panel:#f5f4f0; --line:#e4e2dc; --line-2:#c9c7c0;
  --accent:#b23b2e; --accent-soft:#f8ebe8; --nav-h:2.85rem; }
*{ box-sizing:border-box; }
html{ -webkit-text-size-adjust:100%; text-size-adjust:100%; scroll-padding-top:calc(var(--nav-h) + env(safe-area-inset-top,0px) + 1rem); scroll-padding-bottom:calc(4.5rem + env(safe-area-inset-bottom,0px)); }
body{ margin:0; padding-bottom:env(safe-area-inset-bottom,0px); font-family:"Noto Serif TC","Source Han Serif TC","PMingLiu","Songti TC",serif; font-size:var(--fs-body); line-height:1.7; color:var(--ink); background:var(--paper); overflow-wrap:break-word; }
"""

CSS = ROOT_CSS + """\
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
.text-heading{ margin:.75rem 0 -.25rem; }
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

#global-stop{ position:fixed; right:calc(1.25rem + env(safe-area-inset-right,0px)); bottom:calc(1.25rem + env(safe-area-inset-bottom,0px)); display:flex; align-items:center; justify-content:center; min-width:2.75rem; min-height:2.75rem; aspect-ratio:1; padding:0; border:0; border-radius:50%; background:var(--accent); color:#fff; font-size:0; line-height:1; cursor:pointer; z-index:9999; box-shadow:0 .25rem .75rem rgba(0,0,0,.25); }
#global-stop:hover{ background:#9a3025; }
#global-stop svg{ width:1.15rem; height:1.15rem; fill:currentColor; pointer-events:none; }
#global-stop .icon-play{ display:none; }
#global-stop[data-state="paused"] .icon-pause{ display:none; }
#global-stop[data-state="paused"] .icon-play{ display:block; }
#global-locate{ position:fixed; right:calc(1.25rem + env(safe-area-inset-right,0px)); bottom:calc(4.75rem + env(safe-area-inset-bottom,0px)); display:none; align-items:center; justify-content:center; width:2.75rem; min-width:2.75rem; height:2.75rem; min-height:2.75rem; padding:0; border:1px solid var(--line-2); border-radius:50%; background:rgba(255,255,255,.96); color:var(--accent); font:inherit; font-size:0; cursor:pointer; z-index:9998; box-shadow:0 .25rem .75rem rgba(0,0,0,.18); }
#global-locate::before{ content:"◎"; font-size:1.2rem; }
#global-locate:hover{ border-color:var(--accent); }
footer{ margin-top:4rem; padding:1.25rem 0; text-align:center; font-size:var(--fs-xs); color:var(--ink-3); }
@media (max-width:40rem){
  :root{ --nav-h:4.85rem; }
  .nav{ position:fixed; top:env(safe-area-inset-top,0px); left:0; right:0; margin:0; padding:.65rem 1rem; gap:.25rem 1rem; }
  .container{ padding-top:calc(var(--nav-h) + env(safe-area-inset-top,0px) + 1rem); }
  #global-stop{ left:auto; right:calc(1rem + env(safe-area-inset-right,0px)); transform:none; bottom:calc(.75rem + env(safe-area-inset-bottom,0px)); width:2.75rem; min-width:2.75rem; height:2.75rem; min-height:2.75rem; border-radius:50%; font-size:0; }
  .cn{ line-height:1.65; }
  .cn ruby{ margin-inline:0; }
  .cn rt{ font-size:.48em; letter-spacing:-.035em; }
  #global-locate{ right:calc(1rem + env(safe-area-inset-right,0px)); bottom:calc(4.5rem + env(safe-area-inset-bottom,0px)); }
}
"""

DEFAULT_NAV = {"lesson": "課文", "vocab": "生詞", "difficult": "難讀字詞", "extra": "附加詞彙", "phonetic": "語音練習", "phrases": "短語練習"}


def nav(course, present):
    """Sticky section nav: 目錄 + one link per rendered section (labels may be overridden per course)."""
    labels = {**DEFAULT_NAV, **course.get("nav_labels", {})}
    root = "../" * (course["out_dir"].count("/") + 1)
    return (f'<nav class="nav" aria-label="課文章節">\n  <a href="{root}index.html">目錄</a>\n'
            + "".join(f'  <a href="#{k}">{labels[k]}</a>\n' for k in present) + "</nav>")

JS = """<script>(function(){
try{var m=location.pathname.match(/lessons\\/[^\\/]+\\/ch\\d\\d\\.html/);if(m){localStorage.setItem('visited:'+m[0],'1');localStorage.setItem('last-lesson',m[0])}}catch(e){}
var audios={},list=[];
Array.prototype.forEach.call(document.querySelectorAll('audio[data-section]'),function(a){audios[a.getAttribute('data-section')]=a;list.push(a)});
var btn=document.getElementById('global-stop'),locateBtn=document.getElementById('global-locate'),playingSection=null,lastAudio=null,lastTarget=null;
function updateBtn(){var playing=list.filter(function(a){return !a.paused}),any=playing.length>0;if(any){lastAudio=playing[0]}playingSection=any?playing[0].getAttribute('data-section'):null;btn.setAttribute('data-state',any?'playing':'paused');btn.setAttribute('aria-label',any?'暫停':'繼續播放');btn.title=any?'暫停':'繼續播放';updateLocate()}
document.addEventListener('play',function(e){if(e.target&&e.target.tagName==='AUDIO'){list.forEach(function(a){if(a!==e.target){a.pause()}})}},true);
list.forEach(function(a){a.addEventListener('play',updateBtn);a.addEventListener('pause',updateBtn);a.addEventListener('ended',function(){var next=list[list.indexOf(a)+1];if(next){lastAudio=next;next.currentTime=0;next.play().catch(function(){})}updateBtn()})});
btn.addEventListener('click',function(){var playing=list.filter(function(a){return !a.paused});if(playing.length){playing.forEach(function(a){a.pause()})}else if(lastAudio){lastAudio.play().catch(function(){})}});
function seek(a,t){
  var go=function(){if(a.seekable.length&&a.seekable.end(a.seekable.length-1)>=t){a.currentTime=t;a.play();return}var p=a.play();if(p&&p.catch){p.catch(function(){})}setTimeout(go,150)};
  if(a.readyState>=1){go()}else{a.addEventListener('loadedmetadata',go,{once:true});a.load()}}
var targets=Array.prototype.slice.call(document.querySelectorAll('[data-start][data-audio]'));
var nav=document.querySelector('.nav');
if(nav){var syncNav=function(){document.documentElement.style.setProperty('--nav-h',nav.offsetHeight+'px')};if(window.ResizeObserver){new ResizeObserver(syncNav).observe(nav)}window.addEventListener('resize',syncNav);syncNav()}
var lastUserScroll=0;
['wheel','touchstart'].forEach(function(ev){document.addEventListener(ev,function(){lastUserScroll=Date.now()},{passive:true})});
function reveal(el,force){if(!el||(!force&&Date.now()-lastUserScroll<2000)){return}var r=el.getBoundingClientRect(),top=Math.max(80,innerHeight*0.18),bottom=innerHeight*0.82;if(force||r.top<top||r.bottom>bottom){el.scrollIntoView({behavior:(document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches)?'auto':'smooth',block:'center'})}}
function updateLocate(){var el=currents[playingSection]||item;if(!playingSection||!el){locateBtn.style.display='none';return}var r=el.getBoundingClientRect(),top=(nav?nav.getBoundingClientRect().bottom:0)+8,bottom=innerHeight-88;locateBtn.style.display=(r.bottom>top&&r.top<bottom)?'none':'flex'}
window.addEventListener('scroll',updateLocate,{passive:true});window.addEventListener('resize',updateLocate);
targets.forEach(function(el){var a=audios[el.getAttribute('data-audio')],t=parseFloat(el.getAttribute('data-start'));if(!a||isNaN(t)){return}
  el.classList.add('playable');
  el.addEventListener('click',function(){lastTarget=el;lastAudio=a;seek(a,t)});
  el.addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();lastTarget=el;lastAudio=a;seek(a,t)}else if(e.key===' '){e.preventDefault();el._spaceDown=true}});
  el.addEventListener('keyup',function(e){if(e.key===' '){e.preventDefault();if(!el._spaceDown){return}el._spaceDown=false;if(!a.paused){a.pause()}else if(lastTarget===el&&lastAudio===a&&a.currentTime>0){a.play().catch(function(){})}else{lastTarget=el;lastAudio=a;seek(a,t)}}});
});
var currents={};
Object.keys(audios).filter(function(k){return k.indexOf('lesson')===0}).forEach(function(key){var lesson=audios[key];
  var blocks=targets.filter(function(el){return el.getAttribute('data-audio')===key}),current=null;
  function highlight(){var t=lesson.currentTime,act=null;if(!lesson.paused&&!lesson.ended){for(var i=blocks.length-1;i>=0;i--){if(t>=parseFloat(blocks[i].getAttribute('data-start'))-0.05){act=blocks[i];break}}}
    if(act!==current&&(act||lesson.ended)){if(current){current.classList.remove('active')}current=act;currents[key]=current;if(current){current.classList.add('active');reveal(current)}updateLocate()}}
  lesson.addEventListener('timeupdate',highlight);lesson.addEventListener('seeked',highlight);lesson.addEventListener('pause',highlight);lesson.addEventListener('ended',highlight);
});
var items=targets.filter(function(el){return el.tagName!=='ARTICLE'}),item=null;
function highlightItem(){var act=null,tt=-Infinity;list.forEach(function(a){if(!a.paused){var t=a.currentTime;items.forEach(function(el){var s=parseFloat(el.getAttribute('data-start'));if(el.getAttribute('data-audio')===a.getAttribute('data-section')&&t>=s-0.05&&s>tt){act=el;tt=s}})}});
  if(act&&act!==item){if(item){item.classList.remove('active')}item=act;item.classList.add('active');reveal(item);updateLocate()}}
list.forEach(function(a){a.addEventListener('timeupdate',highlightItem);a.addEventListener('seeked',highlightItem);a.addEventListener('pause',highlightItem);a.addEventListener('ended',highlightItem)});
locateBtn.addEventListener('click',function(){var el=currents[playingSection]||item;if(el){reveal(el,true)}else if(playingSection){var sec=document.getElementById(playingSection);if(sec){sec.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'})}}});
updateBtn()})();</script>"""

DEFAULT_SECTIONS = ["lesson", "vocab", "difficult", "extra", "phonetic"]
DEFAULT_TITLES = {"lesson": "1 課文", "vocab": "2.1 生詞", "difficult": "2.2 難讀字詞", "extra": "3 附加詞彙", "phrases": "5 短語及句子練習"}
DEFAULT_AUDIO = {"lesson": 1, "vocab": 2, "difficult": 3, "extra": 4, "phonetic": 5}


def esc(s):
    return html.escape(s, quote=False)


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def audio_el(course, n, key):
    """Hidden media element for a section that has a recording track; playback is driven by clicks."""
    k = course.get("audio_index", DEFAULT_AUDIO).get(key)
    if not k:
        return ""
    root = "../" * (course["out_dir"].count("/") + 1)
    return f'<audio data-section="{key}" preload="none" src="{root}{course["audio_dir"]}/Lesson{n:02d}_{k}.mp3"></audio>'


def page(course, n, title, body, nav_html):
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>第{n}課 {esc(title)} — 粵語速成 {course["level"]}</title>
<style>
{CSS}</style>
</head>
<body>
<div class="container">
<h1>第{n}課 {esc(title)}</h1>
<p class="subtitle">粵語速成 {course["label"]}</p>
{nav_html}
{body}
<footer>粵語速成 {course["label"]} · 第{n}課 · {course.get("credit", "Generated by LeoneZhu")}</footer>
</div>
<button id="global-stop" type="button" title="繼續播放" aria-label="繼續播放" data-state="paused">
  <svg class="icon-pause" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M7 5h4v14H7zM14 5h4v14h-4z"/></svg>
  <svg class="icon-play" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5v14l11-7z"/></svg>
</button>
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
def render_data(data, romanizer, write=True, course=None):
    n = data["lesson"]
    course = course or default_course()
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
    lesson_keys = [k for k in course.get("audio_index", DEFAULT_AUDIO) if k.startswith("lesson")]
    blocks = []
    lesson_audio = lesson_keys[0] if lesson_keys else None
    headings_seen = 0
    for b in data["blocks"]:
        if b.get("heading") and lesson_keys:
            lesson_audio = lesson_keys[min(headings_seen, len(lesson_keys) - 1)]
            headings_seen += 1
        cn, p = ruby(b["cn"], R)
        problems.extend([(b["cn"][:12], x) for x in p])
        if b.get("heading"):
            blocks.append(f'  <h3 class="text-heading">{esc(b["heading"])}</h3>')
        head = f'<div class="line-head"><span class="speaker">{esc(b["speaker"])}</span></div>' if b.get("speaker") else ""
        md = f'\n    <p class="md" lang="zh">{esc(b["md"])}</p>' if b.get("md") else ""
        blocks.append(f'  <article class="line-block"{time_attrs(lesson_audio, [b.get("start")])}>\n    {head}\n    <p class="cn">{cn}</p>{md}\n  </article>')
    lesson = '<div class="dialogue">\n' + "\n".join(blocks) + "\n</div>"
    if data.get("notes_html"):
        lesson += '\n<div class="notes">\n' + data["notes_html"] + "\n</div>"
    # ---- vocab
    rows = [[("word", esc(v[0])), ("jyutping", ov_reading(v, 2) or rom(v[0])), ("meaning", esc(v[1]) if len(v) > 1 else "")] for v in data["vocab"]]
    vocab = table(["詞語", "粵拼", "釋義"], rows, "vocab", "vocab", times.get("vocab"))
    # ---- difficult
    d_meaning = any(isinstance(v, list) and len(v) > 2 and v[2] for v in data["difficult"])
    rows = [[("word", esc(w(v))), ("jyutping", ov_reading(v, 1) or rom(w(v)))] + ([("meaning", esc(v[2]))] if d_meaning else []) for v in data["difficult"]]
    difficult = table(["字詞", "粵拼", "釋義"] if d_meaning else ["字詞", "粵拼"], rows, "difficult", "difficult", times.get("difficult"))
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
        if isinstance(items, dict):
            rows = [[("word" if k == 0 else "", esc(c)) for k, c in enumerate(r)] for r in items["rows"]]
            notes = "".join(f"<p>{esc(n)}</p>" for n in items.get("notes", []))
            ph_parts.append(h3(title, f"phon-{i}") + "\n" + (f'<div class="notes">{notes}</div>\n' if notes else "") + (table(items["columns"], rows, f"phon-{i}") if rows else ""))
            continue
        rows = [[("word", esc(it[0])), ("jyutping", ov_reading(it, 2) or (rom(it[0]) if it[0] else "")), ("word", esc(it[1]) if len(it) > 1 else ""),
                 ("jyutping", ov_reading(it, 3) or (rom(it[1]) if len(it) > 1 and it[1] else ""))] for it in items]
        ph_parts.append(h3(title, f"phon-{i}") + "\n" + table(["字", "粵拼", "詞例", "粵拼"], rows, f"phon-{i}", "phonetic", ph_times[i - 1] if i <= len(ph_times) else None, split=True))
    phonetic = "\n\n".join(ph_parts)

    def generic_sections(items):
        parts = []
        for i, (title, tb) in enumerate(items, 1):
            rows = [[("word" if k == 0 else "", esc(c)) for k, c in enumerate(r)] for r in tb["rows"]]
            notes = "".join(f"<p>{esc(n)}</p>" for n in tb.get("notes", []))
            if rows or notes:
                parts.append(h3(title, f"{data_key}-{i}") + "\n" + (f'<div class="notes">{notes}</div>\n' if notes else "")
                             + (table(tb["columns"], rows, f"{data_key}-{i}") if rows else ""))
        return "\n\n".join(parts)

    data_key = "phrases"
    phrases = generic_sections(data.get("phrases", [])) if data.get("phrases") else ""
    built = {"lesson": lesson, "vocab": vocab, "difficult": difficult, "extra": extra, "phonetic": phonetic, "phrases": phrases}
    has = {"lesson": bool(blocks), "vocab": bool(data["vocab"]), "difficult": bool(data["difficult"]),
           "extra": any(rows for _, rows in data["extra"]), "phonetic": any(rows for _, rows in data["phonetic"]),
           "phrases": bool(phrases)}
    present = [k for k in course.get("sections", DEFAULT_SECTIONS) if has[k]]
    titles = {**DEFAULT_TITLES, **course.get("section_titles", {})}
    parts = []
    for key in present:
        stitle = titles.get(key) or data.get("phonetic_title", "4 語音練習：粵普聲母相異字例")
        extra_audios = [audio_el(course, n, k) for k in lesson_keys[1:]] if key == "lesson" else []
        a = audio_el(course, n, key)
        parts.append(f'<section class="section" id="{key}">\n  <h2 class="section-title" id="{key}-title">{esc(stitle)}</h2>\n'
                     + (f"  {a}\n" if a else "") + "".join(f"  {x}\n" for x in extra_audios) + f"{built[key]}\n</section>")
    out = page(course, n, data["title"], "\n".join(parts), nav(course, present))
    if write:
        path = os.path.join(ROOT, course["out_dir"], f"ch{n:02d}.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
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


# ---------------------------------------------------------------- course hub (index.html)
INDEX_CSS = ROOT_CSS + """\
h1{ font-size:var(--fs-2xl); font-weight:700; line-height:1.3; text-wrap:balance; }
.container{ max-width:50rem; min-inline-size:0; margin:0 auto; padding:0 1.25rem 3rem; }
.hero{ padding:3.5rem 1.25rem 1.75rem; text-align:center; }
.eyebrow{ margin:0 0 .6rem; font-size:var(--fs-xs); font-weight:600; letter-spacing:.25em; color:var(--accent); }
.hero h1{ margin:0; }
.tagline{ margin:.6rem 0 0; font-size:var(--fs-sm); color:var(--ink-3); }
.resume{ display:block; max-width:28rem; margin:0 auto 2.25rem; padding:.7rem 1rem; font-size:var(--fs-md); color:var(--ink); text-align:center; text-decoration:none; background:var(--accent-soft); border:1px solid var(--line); border-radius:.375rem; }
.resume:hover{ border-color:var(--accent); }
.resume:focus-visible{ outline:2px solid var(--accent); outline-offset:2px; }
.resume[hidden]{ display:none; }
.course{ margin:0 0 3rem; }
.course-head{ display:flex; flex-wrap:wrap; align-items:baseline; gap:.3rem .9rem; margin:0 0 1rem; padding-bottom:.75rem; border-bottom:2px solid var(--line-2); }
.badge{ display:inline-block; padding:.05rem .65rem; border-radius:999px; background:var(--accent); color:#fff; font-size:var(--fs-xs); font-weight:600; letter-spacing:.12em; line-height:1.6; }
.course-head h2{ margin:0; font-size:var(--fs-xl); font-weight:600; line-height:1.3; }
.progress{ margin:0 0 0 auto; font-size:var(--fs-xs); color:var(--ink-2); white-space:nowrap; }
.meta{ flex-basis:100%; margin:0; font-size:var(--fs-sm); color:var(--ink-3); }
.lessons{ display:grid; grid-template-columns:repeat(auto-fill,minmax(13.5rem,1fr)); gap:.6rem; margin:0; padding:0; list-style:none; }
.lessons a{ display:flex; flex-direction:column; gap:.1rem; height:100%; padding:.75rem .9rem .75rem 1.1rem; background:var(--panel); border-inline-start:3px solid transparent; border-radius:0 .5rem .5rem 0; color:var(--ink); text-decoration:none; transition:background-color .2s, border-color .2s; }
.lessons a:hover{ background:var(--accent-soft); border-inline-start-color:var(--accent); }
.lessons a:focus-visible{ outline:2px solid var(--accent); outline-offset:-2px; }
.lessons .no{ font-size:var(--fs-xs); font-weight:600; color:var(--accent); }
.lessons .t{ font-size:var(--fs-base); line-height:1.45; }
.lessons a.visited .no::after{ content:" · 已瀏覽"; font-weight:400; color:var(--ink-3); }
footer{ margin-top:4rem; padding:1.25rem 0; text-align:center; font-size:var(--fs-xs); color:var(--ink-3); }
@media (max-width:40rem){
  .hero{ padding-top:2.5rem; }
  .lessons{ grid-template-columns:repeat(auto-fill,minmax(10.5rem,1fr)); }
}
"""

INDEX_JS = """<script>(function(){
var store={get:function(k){try{return localStorage.getItem(k)}catch(e){return null}}};
var links=[].slice.call(document.querySelectorAll('a[data-lesson]'));
links.forEach(function(a){if(store.get('visited:'+a.getAttribute('data-lesson'))){a.classList.add('visited')}});
[].slice.call(document.querySelectorAll('.course')).forEach(function(c){var ls=[].slice.call(c.querySelectorAll('a[data-lesson]')),v=ls.filter(function(a){return a.classList.contains('visited')}).length,p=c.querySelector('[data-progress]');if(p){p.textContent='已瀏覽 '+v+' / '+ls.length}});
var last=store.get('last-lesson'),a=last?links.filter(function(x){return x.getAttribute('data-lesson')===last})[0]:null;
if(a){var r=document.getElementById('resume');r.href=last;r.hidden=false;document.getElementById('resume-label').textContent=a.querySelector('.no').textContent+' '+a.querySelector('.t').textContent+' · '+a.closest('.course').getAttribute('data-level')}
})();</script>"""


def lesson_files(course):
    return sorted(glob.glob(os.path.join(ROOT, course["data_dir"], "ch[0-9][0-9].json")))


def render_index(write=True):
    """Course hub: one card per course that has lesson data; tiles carry lesson titles from the JSON."""
    cfg = load_courses()
    series, credit, tagline = cfg["series"], cfg.get("credit", "Generated by LeoneZhu"), cfg.get("tagline", "")
    sections = []
    for c in cfg["courses"]:
        items = []
        for p in lesson_files(c):
            d = json.load(open(p, encoding="utf-8"))
            href = f'{c["out_dir"]}/ch{d["lesson"]:02d}.html'
            items.append(f'    <li><a href="{href}" data-lesson="{href}"><span class="no">第{d["lesson"]}課</span><span class="t">{esc(d["title"])}</span></a></li>')
        if not items:
            continue
        sections.append(f'''<section class="course" id="{c["id"]}" data-level="{esc(c["level"])}" aria-labelledby="{c["id"]}-title">
  <div class="course-head">
    <span class="badge">{esc(c["level"])}</span>
    <h2 id="{c["id"]}-title">{esc(series)} {esc(c["label"])}</h2>
    <p class="progress" data-progress>共 {len(items)} 課</p>
    <p class="meta">{esc(c["blurb"])}</p>
  </div>
  <ol class="lessons">
{chr(10).join(items)}
  </ol>
</section>''')
    out = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{esc(series)} — 課程目錄</title>
<style>
{INDEX_CSS}</style>
</head>
<body>
<header class="hero">
  <p class="eyebrow">點讀教材</p>
  <h1>{esc(series)}</h1>
  <p class="tagline">{esc(tagline)}</p>
</header>
<main class="container">
  <a class="resume" id="resume" href="#" hidden>繼續學習 → <span id="resume-label"></span></a>
{chr(10).join(sections)}
</main>
<footer>{esc(series)} 點讀課程 · {esc(credit)}</footer>
{INDEX_JS}
</body>
</html>
"""
    if write:
        open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(out)
    return out


def main(argv):
    mode = argv[1]
    if mode == "data":
        sys.path.insert(0, HERE)
        from yale import Romanizer
        courses = load_courses()["courses"]
        for p in argv[2:]:
            course = course_for(p, courses)
            data = normalize_data(json.load(open(p, encoding="utf-8")))
            out = render_data(data, Romanizer, course=course)
            print("wrote", f'{course["out_dir"]}/ch{data["lesson"]:02d}.html', len(out), "bytes")
    elif mode == "index":
        out = render_index()
        print("wrote index.html", len(out), "bytes")
    elif mode == "all":
        paths = [p for c in load_courses()["courses"] for p in lesson_files(c)]
        main([argv[0], "data"] + paths)
        main([argv[0], "index"])
    elif mode == "extract":
        for p in argv[2:]:
            data = parse_legacy(p)
            out = os.path.join(DATA, "intermediate", f"ch{data['lesson']:02d}.json")
            json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("extracted", out, f"blocks={len(data['blocks'])} vocab={len(data['vocab'])} extra={sum(len(s[1]) for s in data['extra'])} phonetic={sum(len(s[1]) for s in data['phonetic'])}")


if __name__ == "__main__":
    main(sys.argv)
