# Showcase: real PDFs without a reference text

## jp_diet_vertical  (document trust: low)

- page 1: **low**, Kana, via `tesseract:jpn_vert:vertical`; issues before the fix: mixed_script_garble, cjk_fragmented
  - plain PyMuPDF: `令 和 元 年 十 月 十 八 日 受 領 答 弁 第 二 〇 号 内 閣 衆 質 二 〇 〇 第 二 〇 号 令 和 元 年 十 月 十 八 日 内 閣 総 理 大 臣 安 倍 晋 三 衆 議 院 議 長 大 島 理 `
  - GlyphGuard:    `令和元年十月十八日受領 答弁第ニO〇号 内閣衆質二〇〇第二〇号 令和元年十月十八日 内閣総理大臣 安 倍 晋 三 衆議院議長 大 島 理 森 駿 衆議院議員早稲田夕季君提出インクルーシブ防災を実現するための避難所や仮設住`
- page 2: **high**, Kana, via `tesseract:jpn_vert:vertical`; issues before the fix: none
  - plain PyMuPDF: `１ 衆 議 院 議 員 早 稲 田 夕 季 君 提 出 イ ン ク ル ー シ ブ 防 災 を 実 現 す る た め の 避 難 所 や 仮 設 住 宅 に 関 す る 質 問 に 対 す る 答 弁 書 一 に つ `
  - GlyphGuard:    `衆議院議員早稲田夕季君提出インクルーシブ防災を実現するための避難所や仮設住宅に関する質問に 対する答弁書 ーーについて 都道府県又は市町村は、災害時における避難所の管理運営及び応急仮設住宅の供与に当たって、障害を 理由と`

## ohchr_snh  (document trust: high)

- page 1: **high**, Latin, via `pymupdf`; issues before the fix: none
  - plain PyMuPDF: `Universal Declaration of Human Rights ­ Sinhala ()`
  - GlyphGuard:    `Universal Declaration of Human Rights ­ Sinhala ()`
- page 2: **high**, Arabic, via `tesseract:ara+urd+fas`; issues before the fix: none
  - plain PyMuPDF: `(no text)`
  - GlyphGuard:    `جعاعبعص ت5 قشددمدہ لصدموةلمصارتقف وق رہ 5و دک 3ٹ قضرق لصم ونا تدقف سره دم وی عو تيع ھچ جرف آدت ادے اصفة هت مقت`

## ohchr_tcw  (document trust: low)

- page 1: **high**, Latin, via `pymupdf`; issues before the fix: none
  - plain PyMuPDF: `Universal Declaration of Human Rights ­ Telugu ()`
  - GlyphGuard:    `Universal Declaration of Human Rights ­ Telugu ()`
- page 2: **low**, Telugu, via `tesseract:tel`; issues before the fix: vowel_clash
  - plain PyMuPDF: `(no text)`
  - GlyphGuard:    `బిల (పక టనను చీచా మేమును చుకొన్మి ఉపడేళ విద్యాళోధల చే వీని యెడ గాకకమును పెంపాందించుటకును, మరియా, రాష్ట్ర యములు`

## ohchr_tcv  (document trust: high)

- page 1: **high**, Tamil, via `tesseract:tam`; issues before the fix: none
  - plain PyMuPDF: `(no text)`
  - GlyphGuard:    `மனித உரிமைகள்‌ பற்றிய உலகப்‌ நீரகடனம்‌ 1948 இசெம்பர்‌ மாகம்‌ 70ஆம்‌ திகதி, ஐக்கெ நாடுகள்‌ பொதுச்சபை, மனித உரிம`
- page 2: **high**, Tamil, via `tesseract:tam`; issues before the fix: none
  - plain PyMuPDF: `(no text)`
  - GlyphGuard:    `நாடுகளிடையே நட்புறவுகள்‌ ஏற்படுத்கசப்படுவதனை மேம்படுத்‌ துவ௮ அத்தியாவசியமாக வள்ளதாகலாலும்‌, ஐக்கய நாடுகள்‌ ௪ ப`
