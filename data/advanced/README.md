# 高級教材（《粵語速成 高級教材》）處理說明

來源：`sources/cantonese_course_book_3.pdf`（210 頁掃描件，不入庫）+ `audio-advanced/LessonNN_1|2.mp3`（每課兩軌：課文一／課文二）。
詞語、附加詞彙、語音練習沒有錄音，只有課文可點讀。

## 流程

1. `python3 tools/ocr.py sources/cantonese_course_book_3.pdf --out data/advanced/ocr` — macOS Vision OCR，每頁 JSON + `all.txt`。
2. `python3 tools/extract_advanced.py 1 … 10` — 按版面抽取課文（句塊）、2.1 生詞、2.2 難讀字詞、3.x 附加詞彙、4.x 語音練習、語義文化註釋；OpenCC s2hk 正形後套用 `fixes.json`，再套用 `mandarin/chNN.json` 的普通話對譯。
3. `python3 tools/asr.py --course advanced --section 1|2 1 … 10` — faster-whisper 轉寫兩軌。
4. `python3 tools/align.py --course advanced texts N L…_1.json L…_2.json` — 兩篇課文各自對齊，寫回 `start`。
5. `python3 tools/render.py all` / `python3 tools/audit.py`。

`review_chNN.md` 是審校報告（每句：匹配度 / 課文 OCR / ASR 對應文字 / 可疑字），`fixes.json` 是所有已套用的修正：`global`（全書）、`lessons`（按課）、`blocks`（按句號整句替換）、`drop`（丟棄 OCR 殘片）、`uncertain`（待核對項）。

## 普通話對譯

高級教材原書課文只有「耶魯拼音｜廣東話」兩欄，沒有普通話譯文欄。`data/advanced/mandarin/chNN.json` 是逐句撰寫的簡體普通話對譯，格式 `[[粵語, 普通話], ...]`；`extract_advanced.py` 的 `to_site()` 在 OCR drop／blocks 修正之後套用（不經 s2hk），重新抽取不會丟失。先按粵語原文精確匹配；句塊數不變時才按位置回退並提示 `source text changed`，句塊被增刪時只做精確匹配。

目前 10 課 510 個句塊全部有普通話對譯。OCR 明顯截斷或亂碼的句塊會結合 ASR 還原整句語意；這些句塊仍須聽錄音核對。若之後修改了 `cn`，請同步核對該句 `md`，並以 `tools/audit.py` 的 `blocks without mandarin line` 警告為準。

## 待人工確認（聽錄音核對）

- 第1課：#11 唸到面青口唇白（凍到？）；#15 諱唔夠幾句（講唔夠幾句？）；#16 撞望呶（撞聾鼓？）；#17 炎得手足無措（覺得／搞到？）；#36 食普飛（ASR：泡沫）；#43 潁鬱（未識別）
- 第2課：#1 咪好數哪；#4 讀返吉喇（讀返學？）；#24 唔好人極你叉；#26 死極（死硬？）
- 第3課：#5 抄橋（OK）；#25 做呢奔戕嘅；#56 有人可返；#62 噻；#15 雨位亞量級→兩位重量級（已改）；#26 落足喈頭；#39 成山個陣時（威亞？）
- 第4課：#5 操龍自己；#10 倒㗎；#34 風頭落/射視三分；#44 靠實力文耍彈
- 第5課：#11 睄都唔睄；#46 𠳝係㚥得嘅慳雹膽嚟𠳔𡿨；#48 妥婪嚇先至得；#10 不務食煙；#40 （仲表姐聽到）
- 第7課：#34 措椏都唔夠
- 第8課：#33 頁枮𦭵→夏枯草（已改）；#65 湊仔唔係話咁易嘅噃（OK）
- 第9課：#34 背事同你講，姁鐘（已改為推測）
- 第10課：speaker 卓誠裔同學 / 蕭麗麗同峷（人名）
- 第vocab課：ch02 吏江𢳉焗雞（菜式名稱）；ch07 𨌺蝀 / 𠈹姝（附加詞彙）

其餘匹配度偏低的句塊多數是 ASR 用普通話用字轉寫粵語所致（如 佢哋→他們），不代表課文有錯；點讀時若發現句子起點偏差，可在 `align.py` 輸出中對應 `start` 手動微調。
