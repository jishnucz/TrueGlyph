## real: 29 documents

| Reader | Mean quality | Worst document | Documents ≥ 0.90 |
|---|---|---|---|
| pymupdf | 0.350 | 0.000 | 8/29 |
| pdfminer | 0.349 | 0.000 | 8/29 |
| docling-parse | 0.341 | 0.000 | 8/29 |
| pypdf | 0.349 | 0.000 | 8/29 |
| pymupdf+repair | 0.379 | 0.000 | 9/29 |
| pdfminer+repair | 0.378 | 0.000 | 9/29 |
| docling-parse+repair | 0.371 | 0.000 | 9/29 |
| pypdf+repair | 0.378 | 0.000 | 9/29 |
| trueglyph | 0.781 | 0.083 | 14/29 |

Best single engine: **pymupdf**. Per document:

| Document | pymupdf | pdfminer | docling-parse | pypdf | TrueGlyph | trust |
|---|---|---|---|---|---|---|
| ohchr_amh | 0.000 | 0.000 | 0.000 | 0.000 | **0.705** | high |
| ohchr_arm | 0.640 | 0.640 | 0.640 | 0.640 | **0.640** | high |
| ohchr_bms | 0.000 | 0.000 | 0.000 | 0.000 | **0.749** | low |
| ohchr_bng | 0.000 | 0.000 | 0.000 | 0.000 | **0.795** | high |
| ohchr_chn | 0.155 | 0.155 | 0.154 | 0.155 | **0.979** | high |
| ohchr_eng | 0.988 | 0.988 | 0.988 | 0.988 | **0.988** | high |
| ohchr_frn | 0.939 | 0.939 | 0.939 | 0.939 | **0.939** | high |
| ohchr_geo | 0.002 | 0.002 | 0.002 | 0.002 | **0.958** | high |
| ohchr_ger | 0.977 | 0.977 | 0.977 | 0.977 | **0.977** | high |
| ohchr_gjr | 0.000 | 0.000 | 0.000 | 0.000 | **0.653** | medium |
| ohchr_grk | 0.991 | 0.991 | 0.991 | 0.991 | **0.991** | high |
| ohchr_hbr | 0.000 | 0.000 | 0.000 | 0.000 | **0.976** | high |
| ohchr_hnd | 0.000 | 0.000 | 0.000 | 0.000 | **0.957** | high |
| ohchr_jpn | 0.985 | 0.985 | 0.985 | 0.985 | **0.989** | high |
| ohchr_khm | 0.000 | 0.000 | 0.000 | 0.000 | **0.837** | low |
| ohchr_kjv | 0.183 | 0.183 | 0.183 | 0.183 | **0.572** | low |
| ohchr_kkn | 0.986 | 0.986 | 0.986 | 0.986 | **0.986** | high |
| ohchr_mjs | 0.000 | 0.000 | 0.000 | 0.000 | **0.259** | low |
| ohchr_mrt | 0.549 | 0.505 | 0.374 | 0.507 | **0.945** | medium |
| ohchr_nep | 0.000 | 0.000 | 0.000 | 0.000 | **0.585** | low |
| ohchr_nol | 0.742 | 0.749 | 0.653 | 0.742 | **0.733** | medium |
| ohchr_pnj1 | 0.015 | 0.015 | 0.015 | 0.015 | **0.749** | low |
| ohchr_prs | 0.000 | 0.000 | 0.000 | 0.000 | **0.525** | medium |
| ohchr_rus | 0.990 | 0.990 | 0.990 | 0.990 | **0.990** | high |
| ohchr_spn | 0.991 | 0.991 | 0.991 | 0.991 | **0.991** | high |
| ohchr_tam | 0.014 | 0.020 | 0.018 | 0.018 | **0.327** | high |
| ohchr_thj | 0.000 | 0.000 | 0.000 | 0.000 | **0.778** | medium |
| ohchr_urd | 0.000 | 0.000 | 0.000 | 0.000 | **0.083** | low |
| ohchr_vie | 0.004 | 0.004 | 0.002 | 0.003 | **0.998** | high |

### What each trust level means in practice (raw engine readings, judged without the reference)

| Trust assigned | Readings | Mean true quality | Lowest | Share below 0.90 |
|---|---|---|---|---|
| high | 32 | 0.938 | 0.640 | 12% |
| medium | 4 | 0.985 | 0.985 | 0% |
| low | 44 | 0.144 | 0.000 | 100% |
| none | 36 | 0.000 | 0.000 | 100% |

### Does the trust level flag damaged readings? (no reference text used)

- Damaged readings (quality < 0.9): 84; flagged as not-high: **80** (95%)
- Badly damaged (quality < 0.5): 73; flagged: **73**
- Intact readings (quality ≥ 0.9): 32; wrongly flagged: **4** (12%)

Missed damaged readings:
- ohchr_arm / pymupdf: quality 0.640, trust high
- ohchr_arm / pdfminer: quality 0.640, trust high
- ohchr_arm / docling-parse: quality 0.640, trust high
- ohchr_arm / pypdf: quality 0.640, trust high

Intact readings flagged anyway:
- ohchr_jpn / pymupdf: quality 0.985, trust medium
- ohchr_jpn / pdfminer: quality 0.985, trust medium
- ohchr_jpn / docling-parse: quality 0.985, trust medium
- ohchr_jpn / pypdf: quality 0.985, trust medium
