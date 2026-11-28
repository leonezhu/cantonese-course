#!/usr/bin/env python3
"""Regression tests for point-reading anchors.

Run: python3 -m unittest discover -s tools/tests -v

Covers:
- word-level vocab alignment: the first entry uses its own word timestamp (not a long-segment estimate);
- repeated words stay monotonic; unmatched entries stay empty;
- rendered HTML / JSON / audio-path consistency for every course;
- the actual first-vocab-row click seeks the correct track and time (headless Chrome, when available).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import align as A  # noqa: E402


def word(text, start, end):
    return {"w": text, "s": start, "e": end, "p": 1.0}


class WordAlignmentTests(unittest.TestCase):
    def test_first_entry_uses_its_word_time_not_segment_middle(self):
        asr = {"words": [word("粵語", 1, 2), word("詞語", 3, 4),
                         word("一", 8.0, 8.2), word("日", 8.3, 8.8),
                         word("二", 14.0, 14.2), word("今日", 14.3, 14.8),
                         word("三", 20.0, 20.2), word("係", 20.3, 20.8)]}
        times = A.align_words_monotonic([["日", "天"], ["今日", "今天"], ["係", "是"]], asr)
        self.assertIsNotNone(times[0])
        self.assertAlmostEqual(times[0][0], 8.3, places=1)
        self.assertAlmostEqual(times[1][0], 14.3, places=1)
        self.assertAlmostEqual(times[2][0], 20.3, places=1)

    def test_repeated_word_advances_monotonically(self):
        asr = {"words": [word("詞語", 1, 2), word("一", 5, 5.2), word("日", 5.3, 5.8),
                         word("二", 30, 30.2), word("日", 30.3, 30.8)]}
        times = A.align_words_monotonic([["日", "天"], ["日", "天"]], asr)
        self.assertAlmostEqual(times[0][0], 5.3, places=1)
        self.assertAlmostEqual(times[1][0], 30.3, places=1)
        self.assertLess(times[0][0], times[1][0])

    def test_clamp_uses_each_section_duration(self):
        times = {"vocab": [[203.81, 204.81, 0.0]], "extra": [[[300.0, 301.0]]]}
        A.clamp_times(times, {"vocab": 203.755, "extra": 250.0})
        self.assertLessEqual(times["vocab"][0][0], 203.755)
        self.assertLessEqual(times["vocab"][0][1], 203.755)
        self.assertAlmostEqual(times["extra"][0][0][0], 249.95, places=1)

    def test_unmatched_entry_is_not_guessed(self):
        asr = {"words": [word("詞語", 1, 2), word("一", 5, 5.2), word("日", 5.3, 5.8)]}
        times = A.align_words_monotonic([["日", "天"], ["不存在", "沒有這個詞"]], asr)
        self.assertIsNotNone(times[0])
        self.assertIsNone(times[1])


class RenderedAnchorTests(unittest.TestCase):
    COURSES = [("beginner", "data/beginner", "lessons/beginner", "audio/beginner"),
               ("intermediate", "data/intermediate", "lessons/intermediate", "audio/intermediate")]

    def test_html_json_and_audio_are_consistent(self):
        for course, data_dir, out_dir, audio_dir in self.COURSES:
            for n in range(1, 11):
                with self.subTest(course=course, lesson=n):
                    with open(os.path.join(ROOT, data_dir, f"ch{n:02d}.json"), encoding="utf-8") as f:
                        data = json.load(f)
                    with open(os.path.join(ROOT, out_dir, f"ch{n:02d}.html"), encoding="utf-8") as f:
                        html = f.read()
                    src = re.search(r'<audio data-section="vocab"[^>]*src="([^"]+)"', html)
                    self.assertIsNotNone(src, f"{course} ch{n:02d}: no vocab audio element")
                    audio = os.path.normpath(os.path.join(ROOT, out_dir, src.group(1)))
                    self.assertTrue(os.path.exists(audio), audio)
                    sec = html.split('id="vocab"', 1)[1].split("</table>", 1)[0]
                    rows = re.findall(r'<tr data-audio="vocab" data-start="([\d.]+)"[^>]*>', sec)
                    self.assertGreaterEqual(len(rows), 1, f"{course} ch{n:02d}: at least the first entry must be anchored")
                    if course == "intermediate":
                        self.assertGreaterEqual(len(rows), int(len(data["vocab"]) * 0.9), f"{course} ch{n:02d}: legacy anchors must cover at least 90% of rows")
                    else:
                        self.assertGreaterEqual(len(rows), max(1, len(data["vocab"]) // 4), f"{course} ch{n:02d}: word alignment should anchor at least a quarter of the rows")
                    starts = [float(x) for x in rows]
                    self.assertEqual(starts, sorted(starts), f"{course} ch{n:02d}: anchors must be monotonic")
                    expected = [t[0] for t in data.get("times", {}).get("vocab", []) if t]
                    self.assertEqual(starts, [round(x, 2) for x in expected])
                    duration = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", audio],
                                                    capture_output=True, text=True).stdout.strip())
                    self.assertTrue(all(0 <= t <= duration for t in starts), f"{course} ch{n:02d}: anchor outside audio")

    def test_beginner_first_anchor_is_before_the_middle_of_the_track(self):
        """A first item must not drift into the middle of a long ASR segment (the reported 34.82s bug)."""
        for n in range(1, 11):
            with self.subTest(lesson=n):
                with open(os.path.join(ROOT, "data", "beginner", f"ch{n:02d}.json"), encoding="utf-8") as f:
                    data = json.load(f)
                first = data["times"]["vocab"][0]
                self.assertIsNotNone(first)
                self.assertLess(first[0], 20.0)

    def test_beginner_first_vocab_anchor_matches_its_word(self):
        """Regression for the reported bug: the first row used to seek to 34.82s (middle of a 50s segment)."""
        asr_path = os.path.join(ROOT, "audit", "asr-vocab-beginner", "L01_2_small.json")
        if not os.path.exists(asr_path):
            self.skipTest("word-level beginner vocab ASR not available yet")
        with open(asr_path, encoding="utf-8") as f:
            asr = json.load(f)
        with open(os.path.join(ROOT, "lessons", "beginner", "ch01.html"), encoding="utf-8") as f:
            html = f.read()
        actual = float(re.search(r'<tr data-audio="vocab" data-start="([\d.]+)"', html).group(1))
        # the first entry is 日; find its first spoken occurrence (not 今日 or the header)
        candidates = [w["s"] for w in asr["words"] if "".join(A.CJK.findall(w["w"])) == "日"]
        self.assertTrue(candidates, "ASR did not transcribe the first entry 日")
        self.assertAlmostEqual(actual, candidates[0], delta=0.6)


class ClickPathTests(unittest.TestCase):
    CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

    def test_first_vocab_row_click_seeks_to_its_anchor(self):
        if not os.path.exists(self.CHROME):
            self.skipTest("Chrome not installed")
        for course, n in [("lessons/beginner", i) for i in range(1, 11)] + [("lessons/intermediate", 1), ("lessons/intermediate", 4)]:
            with self.subTest(course=course, lesson=n):
                self._check_click(course, n)

    def _check_click(self, course, n):
        page = os.path.join(ROOT, course, f"ch{n:02d}.html")
        with open(page, encoding="utf-8") as f:
            html = f.read()
        harness = r'''<pre id="test-result">PENDING</pre><script>
(function(){
  var row=document.querySelector('tr[data-audio="vocab"]');
  var audio=document.querySelector('audio[data-section="vocab"]');
  if(!row||!audio){document.getElementById('test-result').textContent='NO_ROW_OR_AUDIO';return}
  var expected=parseFloat(row.getAttribute('data-start')),actual=null;
  audio.play=function(){return Promise.resolve()};
  // Stub media I/O, not the click/seek logic: headless Chrome does not load local media reliably.
  Object.defineProperty(audio,'readyState',{get:function(){return 1}});
  Object.defineProperty(audio,'seekable',{get:function(){return {length:1,end:function(){return 9999}}}});
  Object.defineProperty(audio,'currentTime',{get:function(){return actual},set:function(v){actual=v;document.getElementById('test-result').textContent=JSON.stringify({expected:expected,actual:actual,src:audio.getAttribute('src')})}});
  row.click();
  setTimeout(function(){if(document.getElementById('test-result').textContent==='PENDING'){document.getElementById('test-result').textContent='TIMEOUT'}},1000);
})();</script>'''
        test_page = os.path.join(ROOT, course, ".test-vocab-click.html")
        try:
            with open(test_page, "w", encoding="utf-8") as f:
                f.write(html.replace("</body>", harness + "</body>"))
            out = subprocess.run([self.CHROME, "--headless=new", "--disable-gpu", "--dump-dom",
                                  "--virtual-time-budget=5000", "file://" + test_page],
                                 capture_output=True, text=True, timeout=30).stdout
            m = re.search(r'<pre id="test-result">(.*?)</pre>', out, re.S)
            self.assertIsNotNone(m, "headless browser did not return a test result")
            self.assertNotEqual(m.group(1), "TIMEOUT")
            result = json.loads(m.group(1))
            self.assertAlmostEqual(result["actual"], result["expected"], delta=0.3)
            self.assertIn(f"Lesson{n:02d}_2.mp3", result["src"])
        finally:
            if os.path.exists(test_page):
                os.unlink(test_page)


if __name__ == "__main__":
    unittest.main()
