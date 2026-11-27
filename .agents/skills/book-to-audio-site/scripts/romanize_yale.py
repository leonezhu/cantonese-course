#!/usr/bin/env python3
"""Jyutping -> book-style (Yale-based) romanization used by 《粵語速成 中級教材》.

Tone marks: T1 macron, T2/T5 acute, T4 grave, T3/T6 none. T4-6 syllables get an "h"
after the vowel cluster (jouh, yàhn, sihk, máaih). 唔 is written as a bare "m" prefix.
"""
import re
import unicodedata

INITIALS = ["gw", "kw", "ng", "z", "c", "j", "b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h", "s", "w"]
FINALS = {}
for _f in "ong ot aai aau aam aan aang aap aat aak ai au am an ang ap at ak ei eng ek ing ik oi ou on ung ok un ut uk ui in it im ip iu yun".split():
    FINALS[_f] = _f
FINALS.update({"aa": "a", "a": "a", "e": "e", "i": "i", "o": "o", "u": "u", "oe": "eu", "eo": "eu", "eoi": "eui",
               "yu": "yu", "yut": "ut", "m": "m", "ng": "ng", "oeng": "eung", "oek": "euk", "eon": "eun", "eot": "eut"})
MARK = {1: "\u0304", 2: "\u0301", 5: "\u0301", 4: "\u0300"}

REDUPLICATED_KIN = {"媽媽": "māhma", "爸爸": "bāhbā", "哥哥": "gōhgō", "弟弟": "dìhdài", "妹妹": "múimúi", "姐姐": "jéjē", "婆婆": "pòhhpòh", "爺爺": "yèhhyē"}

OVERRIDES = {
    "融洽": "yùhnghāp", "夜更": "yehgāang", "夜班": "yehbāan", "日更": "yahtgāang", "日班": "yahtbāan", "當更": "dōnggāang",
    "當值": "dōngjihk", "輪更": "lèuhngāang", "輪班": "lèuhnbāan", "撈": "lōu", "筠": "wán / kwán",
    "敬業樂業": "gíng yihp ngaauh yihp / gíng yihp lohk yihp", "券": "hyun", "cool": "cool", "do": "do",
}


def syllable(jp):
    jp = jp.strip().lower()
    tone = int(jp[-1])
    body = jp[:-1]
    if body == "m":
        return "m"
    if body == "ng":
        return "n" + MARK.get(tone, "") + "gh"
    init = ""
    for i in INITIALS:
        if body.startswith(i) and len(body) > len(i) and body[len(i)][0] in "aeiouy":
            init = i
            break
    final = body[len(init):]
    if init == "j" and final.startswith("yu"):
        final = "u" + final[2:]
    y = FINALS.get(final)
    if y is None:
        raise ValueError("unknown final " + jp)
    yinit = {"z": "j", "c": "ch", "j": "y"}.get(init, init)
    m = re.match(r"^([aeiouy]+)([a-z]*)$", y)
    vowels, coda = m.group(1), m.group(2)
    if tone in MARK:
        vowels = vowels[0] + MARK[tone] + vowels[1:]
    if tone in (4, 5, 6):
        vowels += "h"
    return yinit + vowels + coda


def strip_marks(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


COMMON = """我哋 你哋 佢哋 我們 你們 他們 唔係 唔是 唔使 唔好 唔該 唔通 唔緊要 唔覺意 唔單止 唔止 唔記得 唔知道 唔明白 唔開心
冇所謂 冇所謂嘅 乜嘢 乜野 邊度 邊個 邊啲 邊個 邊道 點解 點樣 點知 噉樣 咁樣 呢個 嗰個 呢啲 嗰啲 呢度 嗰度 呢便 嗰便
而家 而已 而且 而家 之後 之前 以前 以前嘅 今日 聽日 寻日 尋日 琴日 下晝 朝早 夜晚 今日 今晚 而家 於是 所以 如果 若果 因為 就係 唔係 就係
一齊 一起 一樣 一同 一直 一边 一邊 大家 好唔好 係咪 係囉 好啦 好喇 仲有 仲係 不過 但係 可是 雖然 不如 不妨 不單止
有冇 有沒有 有啲 冇啲 好多 好似 好耐 好耐 冇幾耐 幾多 幾時 幾個 啱啱 啱先 啱啱先 剛才 頭先 而家 而家 依家
係咁 噉樣 嗰陣 嗰時 呢排 近排 而家 而家 今日 今日 聽日 尋日 琴日 昨日 明日
返嚟 返去 返嚟 嚟到 嚟咗 嚟緊 嚟緊 嚟過 走去 行去 行過 行入去 走入去 走咗 走喇 走啦
話咁快 話唔通 話唔住 講唔出 讲不出 睇住 睇住 睇到 見到 聽到 聽住 聽清楚 聽日
唔舒服 唔緊要 唔使客氣 唔好意思 唔介意 唔在乎 唇語 唔覺意 唔小心 好小心 唔容易 好容易 好麻煩 好麻煩
平時 平日 平常 平日 成日 成日 都係 都算 都幾 都好 都得 都啱 都使 都使唔使
""".split()

HACKS = {"嘑": "lā", "喔": "wō", "啩": "gwā", "嘞": "lāak", "咯": "lō", "喎": "wo", "噃": "bo", "囉": "lō", "啫": "jē", "吖": "ā", "呀": "ā", "吔": "yā", "咋": "ja", "添": "tīm", "嘢": "yéh", "乜": "māt", "啲": "dī", "冇": "móuh", "嘅": "ge", "喺": "hái", "嚟": "làih", "咗": "jó", "佢": "kéuih", "噉": "gám", "咁": "gam", "嗰": "gó", "唔": "m", "㗎": "ga", "㖞": "wo", "镬": "wokh"}

CJK_RUN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]+|[^\u3400-\u4dbf\u4e00-\u9fff]+")
CJK_CHAR = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


class Romanizer:
    def __init__(self, overrides=None, words=None):
        import pycantonese as pc
        from opencc import OpenCC
        self.pc = pc
        self.s2hk = OpenCC("s2hk")
        self.overrides = dict(OVERRIDES)
        self.overrides.update(HACKS)
        if overrides:
            self.overrides.update(overrides)
        # running text may only use particle readings and multi-character words: a single-character
        # lesson override (phonetic drill entry such as 行 -> hàhng) would otherwise hijack 銀行
        self.text_keys = sorted(set(HACKS) | {k for k in self.overrides if len(k) > 1}, key=len, reverse=True)
        self.dict = {}
        for w in COMMON + list(words or []):
            w = re.sub(r"[（）()/／\s]", "", self.s2hk.convert(w))
            if len(w) < 2 or not w:
                continue
            pairs = pc.characters_to_jyutping(w)
            jp = " ".join(p[1] for p in pairs if p[1])
            if None in [p[1] for p in pairs]:
                continue
            self.dict[w] = jp

    def _jp_to_yale(self, jp):
        return "".join(syllable(s) for s in jp.split())

    def word(self, w):
        """Romanize a table entry; parentheses/slashes are kept, each part romanized separately."""
        if w in self.overrides:
            return self.overrides[w], []
        w = self.s2hk.convert(w.strip())
        parts = re.split(r"([（）()/／])", w)
        out, problems = [], []
        for p in parts:
            if p in ("（）", "()"):
                continue
            if p in ("（", "("):
                out.append("(")
            elif p in ("）", ")"):
                out.append(")")
            elif p in ("/", "／"):
                out.append("/")
            elif p.strip():
                r, pr = self.text(p)
                problems.extend(pr)
                out.append(r)
        s = " ".join(out)
        s = s.replace("( ", "(").replace(" )", ")")
        return s, problems

    # ---------------------------------------------------------------- tokenised (ruby) output
    def tokens(self, text):
        """Return [(text, yale)] aligned to `text`: CJK word groups carry their reading, other runs carry None.

        A reading spans exactly one syllable per character so the caller can render it as ruby
        annotation over those characters. 唔 before a single character merges into one group as in
        the book (msái, mhóu); before a longer word it stands alone.
        """
        out, problems = [], []
        for run in CJK_RUN.findall(text):
            if not CJK_CHAR.match(run):
                out.append((run, None))
                continue
            i = 0
            while i < len(run):
                if run[i] == "唔":
                    head = self.pc.segment(run[i:])[0]
                    nxt = self.pc.segment(run[i + 1:])[0] if i + 1 < len(run) else ""
                    group = run[i:i + 2] if i + 1 < len(run) and (len(head) == 2 or len(nxt) == 1) else "唔"
                    s = self._read(group, problems)
                    out.append((group, "m" + s[1] if s and len(group) == 2 else "m"))
                    i += len(group)
                    continue
                hit = next((k for k in self.text_keys if run.startswith(k, i)), None)
                if hit:
                    out.append((hit, self.overrides[hit].split(" / ")[0]))
                    i += len(hit)
                    continue
                token = next((run[i:i + k] for k in range(min(4, len(run) - i), 1, -1) if run[i:i + k] in self.dict), None) \
                    or self.pc.segment(run[i:])[0]
                for sub in self._split_overrides(token):
                    if sub in self.overrides:
                        out.append((sub, self.overrides[sub].split(" / ")[0]))
                        continue
                    s = self._read(sub, problems)
                    if s:
                        out.append((sub, "".join(s)))
                    else:
                        for ch in sub:
                            if ch in self.overrides:
                                out.append((ch, self.overrides[ch].split(" / ")[0]))
                                continue
                            c = self._read(ch, problems)
                            out.append((ch, c[0] if c else None))
                i += len(token)
        return out, problems

    def _split_overrides(self, token):
        """Split a segmentation token so that override words inside it (夜更 in 揸夜更) stand alone."""
        if len(token) > 1:
            for k in self.text_keys:
                if len(k) > 1 and k in token:
                    p = token.index(k)
                    return self._split_overrides(token[:p]) + [k] + self._split_overrides(token[p + len(k):])
        return [token] if token else []

    def _read(self, token, problems):
        """Yale syllables for a word (one per character) or None when any character lacks a reading."""
        jps = [p[1] for p in self.pc.characters_to_jyutping(token)]
        if not jps or not all(jps):
            return None
        try:
            syll = [syllable(s) for jp in jps for s in jp.split()]
        except ValueError:
            return None
        if len(syll) != len(token):
            problems.extend(ch for ch in token)
            return None
        return syll

    def text(self, text):
        """Romanize a word or phrase: readings of its tokens joined by spaces (drops punctuation)."""
        toks, problems = self.tokens(self.s2hk.convert(text))
        return " ".join(y for _, y in toks if y), problems


def _nfc(s):
    return unicodedata.normalize("NFC", s or "")


def main():
    import argparse
    import json
    import os
    ap = argparse.ArgumentParser(description="Add Yale ruby readings and table readings to a Cantonese lesson JSON.")
    ap.add_argument("--book", required=True)
    ap.add_argument("--lesson", required=True, type=int)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(args.book)
    book = json.load(open(os.path.join(root, "book.json"), encoding="utf-8"))
    path = os.path.join(root, book.get("lessons_dir", "lessons"), f"ch{args.lesson:02d}.json")
    data = json.load(open(path, encoding="utf-8"))
    words = [b.get("source", b.get("cn", "")) for b in data.get("blocks", [])]
    words += [v[0] for v in data.get("vocab", [])]
    words += [(v[0] if isinstance(v, list) else v) for v in data.get("difficult", [])]
    words += [r[0] for _, rows in data.get("extra", []) for r in rows]
    words += [x for _, rows in data.get("phonetic", []) for it in rows for x in it[:2]]
    R = Romanizer(data.get("roman_overrides", {}), words)
    problems = []
    for b in data.get("blocks", []):
        text = b.get("source", b.get("cn", ""))
        toks, probs = R.tokens(text)
        b["reading"] = [[t, _nfc(y) if y else None] for t, y in toks]
        problems.extend((text[:12], x) for x in probs)
    for v in data.get("vocab", []):
        if len(v) < 3 or not v[2]:
            r, p = R.word(v[0])
            if len(v) == 2:
                v.append(_nfc(r))
            else:
                v[2] = _nfc(r)
            problems.extend((v[0], x) for x in p)
    for i, v in enumerate(data.get("difficult", [])):
        if isinstance(v, str):
            r, p = R.word(v)
            data["difficult"][i] = [v, _nfc(r)]
            problems.extend((v, x) for x in p)
        elif len(v) < 2 or not v[1]:
            r, p = R.word(v[0])
            if len(v) == 1:
                v.append(_nfc(r))
            else:
                v[1] = _nfc(r)
            problems.extend((v[0], x) for x in p)
    for _, rows in data.get("extra", []):
        for r in rows:
            if len(r) < 3 or not r[2]:
                reading, p = R.word(r[0])
                if len(r) == 2:
                    r.append(_nfc(reading))
                else:
                    r[2] = _nfc(reading)
                problems.extend((r[0], x) for x in p)
    for _, rows in data.get("phonetic", []):
        for it in rows:
            while len(it) < 4:
                it.append("")
            if not it[2]:
                it[2] = _nfc(R.word(it[0])[0])
            if not it[3] and it[1]:
                it[3] = _nfc(R.word(it[1])[0])
    if args.write:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"ch{args.lesson:02d}: {len(data.get('blocks', []))} blocks romanized; problems={len(problems)}; {'written' if args.write else 'dry-run'}")
    for p in problems[:20]:
        print("  problem:", p)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
