# 数据模型

## 目录契约

```text
book/
├── book.json
├── source/                 # PDF、OCR 中间产物
├── audio/                  # LessonNN_K.mp3
├── lessons/chNN.json       # 唯一内容源
├── asr/                    # 转写 JSON（可不提交）
├── work/                   # ASR/OCR/补丁/日志等审计产物
└── site/                   # 渲染产物（通常不提交）
```

`book.json`：

```json
{
  "title": "教材名",
  "subtitle": "音文對照點讀版",
  "language": "zh-Hant",
  "audio_dir": "audio",
  "lessons_dir": "lessons",
  "output_dir": "site",
  "audio_pattern": "Lesson{lesson:02d}_{index}.mp3",
  "sections": [
    {"key": "lesson", "title": "1 課文", "audio_index": 1},
    {"key": "vocab", "title": "2.1 生詞", "audio_index": 2},
    {"key": "difficult", "title": "2.2 難讀字詞", "audio_index": 3},
    {"key": "extra", "title": "3 附加詞彙", "audio_index": 4},
    {"key": "phonetic", "title": "4 語音練習", "audio_index": 5}
  ]
}
```

## 课次 JSON

```json
{
  "lesson": 1,
  "title": "課次標題",
  "blocks": [
    {
      "speaker": "旁白",
      "source": "原文句子",
      "translation": "普通話/英文對譯",
      "start": 12.34,
      "reading": [["原文", "reading"], ["詞", "reading"]]
    }
  ],
  "vocab": [["詞語", "釋義", "reading override"]],
  "difficult": ["詞語", ["詞語", "reading override"]],
  "extra": [["3.1 分類", [["詞語", "釋義", "reading override"]]]],
  "phonetic": [["4.1 對比", [["字", "詞例", "r1", "r2"]]]],
  "phonetic_title": "4 語音練習：…",
  "roman_overrides": {"多音詞": "reading"},
  "notes_html": "<h3>註釋</h3><p>…</p>",
  "no_audio": {"extra": [5], "phonetic": []},
  "time_overrides": {"vocab": {"31": null}, "extra": {"1": {"5": [70.77, 72.9]}}},
  "times": {
    "vocab": [[8.8, 9.9, 1.0]],
    "difficult": [[6.1, 10.7, 2.0]],
    "extra": [[[12.0, 13.0, 1.0]]],
    "phonetic": [[[25.07, 25.37, 0.0]]]
  }
}
```

## 字段规则

- `blocks[].source` 是唯一原文；`translation` 是对译。兼容旧键 `cn` / `md`。
- `blocks[].reading` 是 `(文本, 读音)` 配对，用于 ruby；缺省时渲染纯文本。
- `vocab` 使用列表：`[word, meaning, reading?]`。
- `difficult` 可为字符串或 `[word, reading?]`；不要对字符串按下标取字段。
- `extra` 每行 `[word, meaning?, reading?]`；表头由是否存在 meaning 推导。
- `phonetic` 每项 `[char, word, reading1?, reading2?]`。
- `times` 与条目顺序一一对应；第三个值是置信度，仅用于报告。
- `times.phonetic` 每项为 `[char_start, word_start, score]`，渲染时分别绑定到“字/第一列读音”和“词例/第二列读音”。
- `no_audio` 的数组是从 0 开始的子表索引；用于录音未读的参考表。
- `time_overrides` 的键是从 1 开始的条目序号；值可为 `[start, end]` 或 `null`。
- 所有秒数保留两位小数；同一条目的起点不得倒退。
