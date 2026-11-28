# 粵語速成 點讀課程

香港中文大學雅禮中國語文研習所《粵語速成》初、中、高三冊的點讀版：課文逐句、生詞逐行點擊即讀，耶魯拼音注音，粵普對照。

- [課程目錄](https://leonezhu.github.io/cantonese-course/)

## 初級教材

《粵語速成 初級教材》，商務印書館（香港），ISBN 9789620719141。每課課文（粵／普對照，逐句點讀）、詞語（逐條點讀）、附加詞彙、語音練習、短語及句子練習。

- [第1課 介紹自己](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch01.html)
- [第2課 談校園活動](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch02.html)
- [第3課 去飯堂食晏](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch03.html)
- [第4課 出街買嘢](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch04.html)
- [第5課 談娛樂消遣](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch05.html)
- [第6課 談香港天氣](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch06.html)
- [第7課 介紹我嘅屋企](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch07.html)
- [第8課 去睇醫生](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch08.html)
- [第9課 介紹香港](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch09.html)
- [第10課 論香港民生](https://leonezhu.github.io/cantonese-course/lessons/beginner/ch10.html)

來源 PDF（不入庫）`sources/cantonese_course_book_1.pdf`，錄音 `audio/beginner/`，處理說明見 `data/beginner/README.md`。

## 中級教材

- [第1課 改善居住環境](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch01.html)
- [第2課 體驗香港美食](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch02.html)
- [第3課 閒話潮流服飾](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch03.html)
- [第4課 乘搭交通工具](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch04.html)
- [第5課 協助處理罪案](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch05.html)
- [第6課 參加文娛活動](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch06.html)
- [第7課 了解草根民生](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch07.html)
- [第8課 關注環境保護](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch08.html)
- [第9課 探討社會問題](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch09.html)
- [第10課 暢談教育制度](https://leonezhu.github.io/cantonese-course/lessons/intermediate/ch10.html)

## 高級教材

《粵語速成 高級教材》，商務印書館（香港）2013，ISBN 9789620719837。每課兩篇課文（各有錄音）、語義文化註釋、2.1 生詞 / 2.2 難讀字詞、附加詞彙、語音練習。

- [第1課 關注年青一代](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch01.html)
- [第2課 計劃多彩假期](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch02.html)
- [第3課 漫談本地娛圈](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch03.html)
- [第4課 參與體育活動](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch04.html)
- [第5課 討論香港政策](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch05.html)
- [第6課 分享投資心得](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch06.html)
- [第7課 細說香港樓市](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch07.html)
- [第8課 暢談科技世界](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch08.html)
- [第9課 招聘理想人才](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch09.html)
- [第10課 探討道德價值](https://leonezhu.github.io/cantonese-course/lessons/advanced/ch10.html)

來源 PDF（不入庫）`sources/cantonese_course_book_3.pdf`，錄音 `audio/advanced/`，處理流程與待核對清單見 `data/advanced/README.md`。

## 項目結構

- `lessons/beginner/`、`lessons/intermediate/`、`lessons/advanced/`：發佈用課程頁。
- `audio/beginner/`、`audio/intermediate/`、`audio/advanced/`：課程錄音。
- `tools/`：OCR、ASR、對齊、渲染、審計與回歸測試。
- `data/`：課程配置、課文 JSON、OCR 原稿、修正與普通話對譯。
- `audit/`：ASR、轉寫、補丁、日誌、截圖與溯源清單。
- `sources/`：本地來源 PDF，已忽略，不入庫。

## 建置

課程（級別、數據目錄、輸出目錄、錄音目錄）統一在 `data/courses.json` 宣告；主頁與課程頁都由數據生成，不要手改 `index.html`、`lessons/beginner/*.html`、`lessons/intermediate/*.html` 或 `lessons/advanced/*.html`。

```bash
python3 tools/ocr.py <pdf> --out data/<book>/ocr [--zoom 3.0]   # 掃描版 PDF → 每頁 OCR JSON（macOS Vision，含逐字座標）
python3 tools/extract_advanced.py --book beginner|advanced N…      # OCR → chNN.json（OpenCC + fixes.json）
python3 tools/asr.py --course advanced 1 2 3    # 課文錄音 → ASR JSON（faster-whisper，本地模型）
python3 tools/align.py --course advanced 1 audit/asr-advanced/L01_1_small.json   # 句塊對齊，寫回 JSON
python3 tools/render.py all      # 渲染初、中、高級全部課程頁 + 主頁
python3 tools/render.py index    # 只重建主頁
python3 tools/audit.py           # 結構 / 錄音 / 時間戳檢查
python3 -m unittest discover -s tools/tests -v   # 點讀錨點回歸測試（詞級對齊 + 音軌時長鉗制 + 真實點擊）
```

審計與溯源資料見 `audit/manifest.json`。
