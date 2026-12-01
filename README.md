# TrueGlyph

**Tells AI agents when the text they extracted from a PDF cannot be trusted — in every script, not just Latin — and fixes it.**

AI agents and RAG pipelines read PDFs through extractors such as pypdf, PyMuPDF, pdfminer or docling. For Latin
text those work. For Hindi, Bengali, Tamil, Malayalam, Thai, Khmer, Burmese, Arabic, Urdu, Persian, Hebrew and
vertical Japanese or Chinese they often return **damaged text without any error**: vowel signs in the wrong order,
letters doubled, words split, glyph codes instead of letters, right-to-left lines reversed, or nothing at all from a
scanned page. The agent then indexes, quotes and reasons over text that is wrong — and nobody notices.

TrueGlyph reads a PDF page by page and, for each page:

1. **measures** reference-free signals of damage — patterns that correctly encoded text in that script never contains;
2. **repairs** what is repairable (only what was detected), and never hides what is lost;
3. **compares** the available extractors and keeps the most faithful reading;
4. **falls back to OCR** (Tesseract) with the right script model when the text layer is missing or unusable —
   choosing the model by a confidence contest when script detection is unsure — and OCRs pages whose text layer
   is only a typed header over a scan, or whose font the rest of the document has shown to be broken;
5. **reports a trust level** (`high` / `medium` / `low` / `none`) with the issues found and the repairs made, so the
   calling agent knows what it may quote, what to verify, and what to skip.

It runs locally and free: no API keys, no cloud, no LLM needed.

**See it in ten seconds** — `trueglyph demo` (no files needed):

```text
Hindi
  pypdf    [BAD ] इसी घोषणा का सरकारी पाठ संयुक्त रा␀␀ों की इन पांच भाषाओं म␀ प्राप्य हैः—
  TrueGlyph [WARN] इसी घोषणा का सरकारी पाठ संयुक्त राष्ट्रों की इन पांच भाषाओं में प्राप्य
Urdu
  pypdf    [BAD ] ﺗﻣﮩﯾد ﭼوﻧﮑہ ﮨر اﻧﺳﺎن ﮐﯽ ذاﺗﯽ ﻋزت اور ﺣرﻣت      <- glyph codes, not letters
  TrueGlyph [OK  ] تمہید چونکہ ہر انسان کی ذاتی عزت اور حرمت
Thai
  pypdf    [BAD ] โดยที␀การยอมรับนับถือเกียรติศักดิ␀ประจําตัว   <- tone marks lost
  TrueGlyph [WARN] โดยที่การยอมรับนับถือเกียรติศักดิ์ประจำตัว
Japanese (vertical)
  pypdf    [BAD ] ︿ 前 ⽂ ﹀ ⼈ 類 社 会 の す べ て       <- radicals (⼈ is not 人), one char at a time
  TrueGlyph [OK  ] 〈前文〉人類社会のすべての構成員の固有の尊厳と平等で
```

**Not just non-Latin scripts.** On 24 recent arXiv papers, *every* paper reached the extractor's output with words
split by line-break hyphenation (≈119 per paper: `imple- mentation`, `be- tween`), and PyMuPDF/pdfminer left
placeholders for unmapped symbols in 21–22 of them. TrueGlyph joins hyphenated words only when the joined form is a
real word (sampled joins: all correct; `well-known`, `feed-forward`, `k-means` stay hyphenated), splits glued words
(`Achainofthought` → `A chain of thought`) with a precision of 1/1 on the corpus, expands ligatures, removes
invisible characters — and never splits compounds in German, Dutch or Finnish. On those 628 pages it raises no false
alarms (reference lists full of names and JSON listings stay `high`; the only 4 pages flagged really lost glyphs),
and a clean 26-page paper is checked in under a second.

## Why this exists

| Evidence | Source |
|---|---|
| docling's own check for broken text layers (Oct 2026) "look[s] at Latin letters only, so text in other scripts cannot be flagged" | [docling PR #4654](https://github.com/docling-project/docling/pull/4654) |
| Open extraction bugs for Vietnamese, Thai, Hindi (words split at vowel signs) and vertical Japanese (a space between every character) | [docling #3170](https://github.com/docling-project/docling/issues/3170), [#4672](https://github.com/docling-project/docling/issues/4672) |
| Government problem statement: thousands of pages a day "in both English and Malayalam, sometimes in bilingual hybrids" | Smart India Hackathon 2025, SIH25080 (Kochi Metro) |
| Our measurement: same text, four extractors, 24 scripts — see below | `bench/` |

## Results

All numbers are produced by the benchmark in `bench/` and can be reproduced (see the end of this file).

### Synthetic set: known text, 30 documents, 24 scripts

The Universal Declaration of Human Rights in 30 languages, rendered to PDF by Chromium (the engine behind most
HTML-to-PDF tools), including vertical Japanese and Traditional Chinese and four right-to-left languages. Quality is
the share of the text a search index would see intact: word F1 for scripts written with spaces, adjacent-character
F1 for scripts written without (Thai, Lao, Khmer, Burmese, Chinese, Japanese).

| Reader | Mean quality | Worst document | Documents ≥ 0.90 |
|---|---|---|---|
| pypdf | 0.673 | 0.000 | 13/30 |
| pdfminer | 0.610 | 0.000 | 11/30 |
| docling-parse | 0.814 | 0.000 | 16/30 |
| PyMuPDF (best single engine) | 0.875 | 0.000 | 23/30 |
| **TrueGlyph** (no OCR needed here) | **0.978** | **0.714** | **29/30** |

Selected documents (quality; full table in `bench/results/RESULTS_synthetic.md`):

| Document | pypdf | pdfminer | docling-parse | PyMuPDF | **TrueGlyph** |
|---|---|---|---|---|---|
| Urdu | 0.106 | 0.008 | 0.909 | 0.906 | **0.969** |
| Hebrew | 1.000 | 0.019 | 1.000 | 1.000 | **1.000** |
| Marathi | 0.582 | 0.534 | 0.609 | 0.774 | **0.995** |
| Bengali | 0.350 | 0.341 | 0.793 | 0.885 | **0.969** |
| Thai | 0.933 | 0.926 | 0.880 | 0.997 | **0.999** |
| Japanese, vertical | 0.011 | 0.000 | 0.006 | 0.006 | **0.980** |
| Chinese (Traditional), vertical | 0.000 | 0.000 | 0.000 | 0.000 | **0.972** |

### Do the trust levels mean something?

Every raw engine reading (120) was judged by TrueGlyph **without the reference text**, then compared with its true
quality:

| Trust assigned | Readings | Mean true quality | Share actually damaged (< 0.90) |
|---|---|---|---|
| high | 42 | 0.978 | 5% |
| medium | 13 | 0.952 | 15% |
| low | 65 | 0.549 | 82% |

All 24 badly damaged readings (quality < 0.5) were flagged; 55 of 57 damaged readings were flagged. Most "intact"
readings that were flagged anyway carry real but small damage (e.g. doubled vowel signs at quality 0.93 that the
repair lifts to 0.995).

### Real PDFs: 29 documents from the UN Human Rights Office

The same declaration as published by OHCHR: PDFs made over decades with about 20 different tools (Acrobat
Distiller 3–10, Word, PDFlib, Ghostscript, ABBYY…), 11 of them scans without a text layer, several in pre-Unicode
fonts. This is what real document collections look like.

| Reader | Mean quality | Documents ≥ 0.90 |
|---|---|---|
| pypdf / pdfminer / docling-parse / PyMuPDF | 0.34–0.35 | 8/29 |
| the same + TrueGlyph's repairs only | 0.37–0.38 | 9/29 |
| **TrueGlyph** (repair + engine choice + OCR) | **0.781** | **14/29** |

| Document | Best plain extractor | **TrueGlyph** | Trust | How |
|---|---|---|---|---|
| Vietnamese (legacy font) | 0.004 | **0.998** | high | OCR, Vietnamese model chosen by contest |
| Hebrew (dingbat font) | 0.000 | **0.976** | high | OCR |
| Georgian (legacy font) | 0.002 | **0.958** | high | OCR |
| Hindi | 0.000 | **0.957** | high | OCR |
| Chinese (spaces between all characters) | 0.155 | **0.979** | high | text layer, spaces removed |
| Marathi | 0.549 | **0.945** | medium | OCR (no Marathi word list, so not `high`) |
| Khmer (legacy font) | 0.000 | **0.837** | low | OCR, Khmer model chosen by contest |
| Bengali (typed title over a scanned page) | 0.000 | **0.795** | high | OCR under the title |
| Thai (scan) | 0.000 | **0.778** | medium | OCR |
| Burmese (pre-Unicode font) | 0.000 | **0.749** | low | OCR, page re-read as one block (layout analysis shreds Burmese) |
| Punjabi | 0.015 | **0.749** | low | OCR |
| Amharic | 0.000 | **0.705** | high | OCR |
| English, French, German, Spanish, Russian, Greek, Japanese, Korean | 0.94–0.99 | unchanged | high | text layer, untouched |

Where it does **not** recover the text (reported, never hidden):

| Document | TrueGlyph | Trust | Why |
|---|---|---|---|
| Urdu (Nastaliq scan) | 0.083 | low | Tesseract cannot read Nastaliq at this quality |
| Malayalam | 0.259 | low | scanned at ~60 dpi in the old Malayalam script; OCR low confidence |
| Tamil | 0.327 | high | the OCR text is clean; the reference is a different Tamil translation |
| Armenian | 0.640 | high | same text for every reader; the reference is a different translation |

**Are the trust levels honest on real files?** Each raw engine reading (116) was judged without the reference: of
84 damaged readings, **80 were flagged** (all 73 badly damaged ones); the 4 misses are the Armenian
translation mismatch. 4 of 32 intact readings were flagged `medium` (Japanese with line breaks inside words).
Full table: `bench/results/RESULTS_real.md`.

## Quick start

```bash
pip install "trueglyph[all]"   # PyMuPDF + other extractors, word lists, MCP server
trueglyph demo                 # see what it does, no files needed
# `pip install trueglyph` alone (PyMuPDF only) also works: fewer checks, no MCP server.
# Scanned pages: install Tesseract, then put script models (*.traineddata) in ./.tessdata
# or set TRUEGLYPH_TESSDATA. Models: https://github.com/tesseract-ocr/tessdata_best
```

Command line:

```bash
trueglyph read report.pdf              # per-page trust, issues, repairs
trueglyph read report.pdf --text       # just the best text
trueglyph read report.pdf --json       # everything, machine-readable
trueglyph read report.pdf -v           # show every decision the agent makes
echo "ﺍﻟﺴﻼﻡ ﻋﻠﻴﻜﻢ" | trueglyph check --repair   # check text from ANY extractor
```

Python:

```python
from trueglyph import read, assess, repair

doc = read("report.pdf")
for page in doc.pages:
    if page.trust in ("high", "medium"):
        index(page.text)
    else:
        print(page.page, page.trust, [i["message"] for i in page.issues])

assess(chunk_from_my_rag_pipeline).trust     # 'high' | 'medium' | 'low' | 'none'
```

### Use it wherever you work

| Where | How |
|---|---|
| **Any MCP agent** (Claude Code, Claude Desktop, Cursor, Copilot agent mode, OpenClaw...) | `trueglyph-mcp` — tools `read_pdf`, `check_text` |
| **Claude Code plugin** | `/plugin marketplace add OWNER/trueglyph`, then `/plugin install trueglyph` (MCP server + skill) |
| **VS Code** | the extension in `vscode/`: right-click a PDF → *Check PDF*; select text → *Check Selected Text*; registers the MCP server for Copilot agent mode |
| **LangChain** | `TrueGlyphLoader("file.pdf", min_trust="medium").load()` — one document per page, trust in metadata |
| **LlamaIndex** | `TrueGlyphReader(min_trust="medium").load_data("file.pdf")` |
| **Agent skill** (Claude, OpenClaw/ClawHub, Codex) | `skills/read-pdf-faithfully/SKILL.md` — tells an agent when to use TrueGlyph and how to act on trust levels |
| **Browser demo** | `space/` — a Hugging Face Space: drop a PDF, compare plain extraction with TrueGlyph |

### For AI agents (MCP)

TrueGlyph is an MCP server with two tools: `read_pdf` and `check_text`.

```bash
claude mcp add trueglyph -- uvx --from "trueglyph[all]" trueglyph-mcp   # Claude Code, nothing to install first
claude mcp add trueglyph -- trueglyph-mcp                               # if you pip-installed it
```

Claude Desktop / Cursor / other clients (`mcpServers` config):

```json
{ "trueglyph": { "command": "uvx", "args": ["--from", "trueglyph[all]", "trueglyph-mcp"] } }
```

The server tells the agent what each trust level means: **high** use it; **medium** usable, verify exact quotes;
**low** do not quote or index; **none** no usable text.

## What it detects and repairs

| Issue | Typical source | Repair |
|---|---|---|
| `lost_glyphs` — NUL / U+FFFD / private-use for unmapped glyphs | pypdf, pdfminer (Indic, Burmese, Khmer) | none possible: switch engine or OCR (never hidden) |
| `visual_order_vowels` — pre-base vowel signs (ि, ে, ெ…) before their consonant | pypdf, pdfminer | reorder into reading order |
| `doubled_vowel_signs` — a letter's marks repeated (ाा, ംം, ുംും) | PyMuPDF | collapse the repeat |
| `orphan_marks` — vowel signs separated from their letter by a space | docling-parse, pdfminer | rejoin |
| `presentation_forms` — Arabic/Hebrew glyph codes instead of letters | pypdf, pdfminer | map to letters |
| `reversed_rtl` — right-to-left lines in visual order | pdfminer | reverse back (only if it makes real words) |
| `cjk_fragmented` — one character per line, or a space between characters | all engines on vertical text | rejoin |
| `wrap_breaks` — line breaks inside words in scripts without spaces | all engines | join full-width lines only |
| `split_words` — fragments that only form a word when joined | docling-parse | join (only if the result is a known word) |
| `mixed_script_garble`, `vowel_clash`, `symbol_garble` — broken font mappings (Latin codes or dingbats for letters) | legacy fonts | none possible: engine switch or OCR |
| `impossible_clusters` — Thai/Lao vowels or tone marks without their consonant | pdfminer, docling-parse; an OCR model reading another script | rejoin split marks; otherwise switch OCR model |
| `cjk_lookalikes` — Kangxi radicals / vertical forms (⼈ for 人, ︿ for 〈) | pypdf, vertical text | map to the standard characters |
| `ligatures`, `hidden_chars` — ﬁ ﬂ, soft hyphens, zero-width characters inside words | many tools | expand / remove |
| `hyphen_breaks` — `infor-` + `mation` across lines | all engines | join, only into a known word |
| `glued_words`, `letter_spaced` — `Achainofthought`, `S U M M A R Y` | pypdf and others | split / join, only into known words; never in compounding languages |
| `engine_returned_nothing` — one extractor returns nothing where another finds text | pdfminer, pymupdf | use another engine |
| `few_known_words`, `ocr_low_confidence` — garbled text or the wrong OCR model | OCR | try other models; report |
| `no_text_layer` — a page with visible content and no text | scans, outlined text | OCR |

Thresholds come from calibration: on clean text in **388 languages** (`bench/calibrate.py`) the structural signals
stay at zero, except rare legitimate patterns that sit below the thresholds.

## Limitations (measured, not guessed)

- **Malayalam and Kannada splits after a virama** (docling-parse) are not detected: there is no word list for these
  languages in `wordfreq`, and the pattern is also legitimate in places. Malayalam is TrueGlyph's worst synthetic
  document (0.714).
- Languages without a word list (Marathi, Malayalam, Kannada, Thai, Khmer, Burmese, Sinhala…) are checked by script
  rules only; their trust level says `checks: structural`.
- OCR quality is Tesseract's. TrueGlyph does not hide OCR errors; it reports their confidence and marks pages `low`.
- The reference texts are not perfect: the Unicode UDHR Tamil text itself contains a few vowel signs stored in visual
  order, so a correct reading can score slightly below a faithful copy of the error.
- Real-world scores include headers, page numbers and translation differences, so compare readers with each other,
  not with 1.0.
- Trust levels are calibrated heuristics, not probabilities.
- Speed: text-layer pages take well under a second. OCR with Tesseract's "best" models takes seconds to minutes per
  page; pages run in parallel, and choosing the OCR model by contest (only when script detection is unsure) adds a
  one-off cost per document. Tesseract's "fast" models trade accuracy for speed.
- Urdu printed in Nastaliq and scanned: no Tesseract model reads it well (best measured OCR score 0.11), so those
  pages stay `low` - flagged, not recovered.
- The real-world Tamil reference is a different translation of the declaration than the UN PDF (the OCR text itself
  is clean), so Tamil scores low against it for every reader.
- Script detection by Tesseract is sometimes confidently wrong (Burmese, Georgian and Khmer pages were "detected"
  as Arabic or Latin); TrueGlyph therefore checks every detected script by what its model actually reads.

## Reproduce the benchmark

```bash
pip install -e ".[dev]"         # from a clone: editable install with the test tools
python bench/build.py          # synthetic PDFs (needs Microsoft Edge for rendering)
python bench/realset.py        # real PDFs from the UN Human Rights Office
python bench/extract_all.py && python bench/extract_all.py real
python bench/run.py            # synthetic -> bench/results/RESULTS_synthetic.md
python bench/run.py real --ocr # real      -> bench/results/RESULTS_real.md
python bench/calibrate.py      # signal behaviour on clean text in 388 languages
pytest                         # 39 tests incl. an end-to-end MCP session
```

## How this project was chosen

TrueGlyph came out of a broad search for an unmet need in the AI-agent ecosystem: more than 60 candidate areas
across GitHub issues, Hacker News, agent marketplaces, government problem statements, new regulations and benchmark
failures. Almost every gap that can be found by searching already had several new tools in late 2026; this one was
found by **testing extractors ourselves and measuring where they fail**, then confirmed by independent sources (above).
