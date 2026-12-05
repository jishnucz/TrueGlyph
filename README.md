# TrueGlyph

<!-- mcp-name: io.github.jishnucz/trueglyph -->

![10-second TrueGlyph CLI demo comparing plain PDF extraction with repaired text and page trust ratings for Hindi, Urdu, Thai and vertical Japanese](https://raw.githubusercontent.com/jishnucz/TrueGlyph/1f47ca48d4f989ac5aee1e67cbcf4b143623580b/docs/demo.gif)

[![PyPI](https://img.shields.io/pypi/v/trueglyph.svg)](https://pypi.org/project/trueglyph/) [![CI](https://github.com/jishnucz/TrueGlyph/actions/workflows/ci.yml/badge.svg)](https://github.com/jishnucz/TrueGlyph/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/jishnucz/TrueGlyph/blob/main/LICENSE) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

**Check multilingual PDF text before you index, search or quote it.**

PDF extractors can return damaged text without raising an error. A font mapping can turn Urdu into presentation
forms, break vertical Japanese into individual characters, or lose vowel signs in Hindi. Even an English PDF
can come out with words split across lines and symbols missing.

TrueGlyph runs locally, tries repairs and reports **a trust rating, the issues found and the repairs made for each
page**. Use it to screen PDF text in a RAG pipeline, inspect an agent's input, or check text you already extracted.
It can compare extractors and use Tesseract for OCR.

<details>
<summary>Read the demo output</summary>

```text
$ trueglyph demo
Hindi
  pypdf    [BAD ] इसी घोषणा का सरकारी पाठ संयुक्त रा␀␀ों की इन पांच भाषाओं म␀ प्राप्य हैः—
  TrueGlyph [OK  ] इसी घोषणा का सरकारी पाठ संयुक्त राष्ट्रों की इन पांच भाषाओं में प्राप्य
Urdu
  pypdf    [BAD ] ﺗﻣﮩﯾد ﭼوﻧﮑہ ﮨر اﻧﺳﺎن ﮐﯽ ذاﺗﯽ ﻋزت اور ﺣرﻣت        <- glyph codes, not letters
  TrueGlyph [OK  ] تمہید چونکہ ہر انسان کی ذاتی عزت اور حرمت
Thai
  pypdf    [BAD ] โดยที␀การยอมรับนับถือเกียรติศักดิ␀ประจําตัว     <- tone marks lost
  TrueGlyph [WARN] โดยที่การยอมรับนับถือเกียรติศักดิ์ประจำตัว
Japanese (vertical)
  pypdf    [BAD ] ︿ 前 ⽂ ﹀ ⼈ 類 社 会 の す べ て         <- radicals (⼈ is not 人), one character at a time
  TrueGlyph [OK  ] 〈前文〉人類社会のすべての構成員の固有の尊厳と平等で
```

</details>

[Quick start](#quick-start) · [Tool comparison](#how-trueglyph-fits-with-other-pdf-tools) · [Trust levels](#trust-levels)
· [Python, CLI and MCP](#use-it-from-your-tools) · [Languages](#languages) · [Benchmarks](#results) · [Report a PDF](#contributing)

## Quick start

Try the bundled PDF with Python 3.10 or newer. The demo needs no sample upload or Tesseract installation.

```bash
python -m pip install "trueglyph[lexicon]" pypdf
trueglyph demo --no-ocr
trueglyph read report.pdf --json
```

For a smaller install, use `python -m pip install trueglyph`. It includes PyMuPDF and the bundled dictionaries.
Add `[engines]` for alternative extractors, `[lexicon]` for `wordfreq` dictionaries or `[mcp]` for the agent server.
`[all]` includes those extras. See [PyPI](https://pypi.org/project/trueglyph/) for the published version, or
install the GitHub branch to try unreleased changes.

```bash
python -m pip install "trueglyph[all] @ git+https://github.com/jishnucz/TrueGlyph.git"
```

With [uv](https://docs.astral.sh/uv/) already installed, run the demo in an isolated tool environment.

```bash
uvx --from "trueglyph[all]" trueglyph demo --no-ocr
```

**Scanned pages need Tesseract** (optional; without it, scanned pages are reported as `none` instead of read):

| System | Install |
|---|---|
| Windows | `winget install UB-Mannheim.TesseractOCR` |
| macOS | `brew install tesseract tesseract-lang` |
| Debian / Ubuntu | `sudo apt install tesseract-ocr` |

You do not need to install language packs: when a page needs a model Tesseract lacks (Hindi, Thai, Syriac...),
TrueGlyph downloads it once from [tessdata_best](https://github.com/tesseract-ocr/tessdata_best) into a per-user cache.
Only models it has decided to use are fetched; set `TRUEGLYPH_NO_DOWNLOAD=1` to turn this off (offline machines).

## How TrueGlyph fits with other PDF tools

| Tool | What to use it for |
|---|---|
| **TrueGlyph** | Check whether extracted PDF text shows signs of damage. Get a per-page report, apply repairs, and retry extraction or OCR when appropriate. |
| [pypdf](https://pypdf.readthedocs.io/en/latest/user/extract-text.html) | Get embedded text or split and merge PDFs. You can pass its text straight to `trueglyph check`. |
| [PyMuPDF4LLM](https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/index.html) | Produce Markdown and page chunks for RAG, with layout analysis and OCR support. |
| [Docling](https://docling-project.github.io/docling/) | Convert documents with reading order, tables and OCR. It also exposes [conversion confidence scores](https://docling-project.github.io/docling/concepts/confidence_scores/). |
| [MinerU](https://github.com/opendatalab/MinerU) | Convert documents with complex layouts, tables or formulas into structured Markdown or JSON. |
| [OCRmyPDF](https://ocrmypdf.readthedocs.io/en/stable/introduction.html) | Add a searchable text layer to the original scanned PDF. |

The [benchmarks](#results) measure text overlap and damage detection. The Docling baseline is its `docling-parse`
text extractor. Full document conversion and searchable-PDF output are outside these benchmarks.

## Trust levels

Every page gets one level. The document's level is its worst page.

| Trust | Meaning | What to do |
|---|---|---|
| `high` | the checks that ran found no issue | use for search and indexing, and verify exact quotes or consequential details against the PDF |
| `medium` | a warning was raised | usable with review. Double-check exact quotes, names and numbers |
| `low` | damaged: letters lost, garbled, or OCR unsure | do not quote or index it as exact text; say the page could not be read reliably |
| `none` | no usable text (scan without OCR, or nothing readable) | do not guess |

What a reading looks like:

```text
$ trueglyph read demo.pdf
demo.pdf: document trust MEDIUM  high=3  medium=1
  page   1 OK   high   Devanagari via pymupdf  repairs: collapsed_repeated_marks=8
  page   2 OK   high   Arabic     via pypdf  repairs: presentation_forms_to_letters=220
  page   3 WARN medium Thai       via pymupdf  repairs: joined_wrapped_lines=5
           - moderate: Line breaks inside words (script written without spaces).
  page   4 OK   high   Kana       via pymupdf  repairs: joined_wrapped_lines=149
```

## Use it from your tools

### Command line

```bash
trueglyph read report.pdf                 # per-page trust, issues and repairs
trueglyph read report.pdf --text          # only the best text
trueglyph read report.pdf --json          # everything, machine-readable (add --no-text to omit the text)
trueglyph read report.pdf --pages 1,3-5   # some pages only
trueglyph read report.pdf --lang hi       # language hint (ISO 639-1); helps OCR pick its model
trueglyph read report.pdf -v              # show every decision: engines tried, OCR model contest, ...
echo "ﺍﻟﺴﻼﻡ ﻋﻠﻴﻜﻢ" | trueglyph check --repair   # check text that came from ANY other tool
```

### Python

```python
from trueglyph import read, assess, repair

doc = read("report.pdf")                  # also: lang="hi", ocr=False, pages=[1, 2]
print(doc.trust, doc.summary)             # 'medium', {'high': 3, 'medium': 1, 'low': 0, 'none': 0}
for page in doc.pages:                    # page.text, .trust, .script, .lang, .engine, .issues, .repairs
    if page.trust in ("high", "medium"):
        index(page.text)
    else:
        print(page.page, page.trust, [i["message"] for i in page.issues])

assess(chunk_from_any_tool).trust         # check text you already have
repair(chunk_from_any_tool).text          # and repair it (only what was detected)
```

Already using pypdf? Pass its output to `assess` and use the returned issues to decide which pages need review.

```python
from pypdf import PdfReader
from trueglyph import assess

for number, page in enumerate(PdfReader("report.pdf").pages, start=1):
    result = assess(page.extract_text() or "")
    print(number, result.trust, result.checks, [issue.code for issue in result.issues])
```

### AI agents (MCP server)

Two tools: `read_pdf(path, lang?, pages?, ocr?)` and `check_text(text, lang?, repair_text?)`. The server tells the
agent what each trust level means.

```bash
claude mcp add trueglyph -- trueglyph-mcp     # Claude Code, if you pip-installed it
# nothing installed? let uvx fetch it:
claude mcp add trueglyph -- uvx --from "trueglyph[all]" trueglyph-mcp
```

Claude Desktop, Cursor and other MCP clients (`mcpServers` config):

```json
{
  "mcpServers": {
    "trueglyph": { "command": "uvx", "args": ["--from", "trueglyph[all]", "trueglyph-mcp"] }
  }
}
```


### RAG frameworks

```bash
pip install langchain-core    # for LangChain
pip install llama-index-core  # for LlamaIndex
```

```python
from trueglyph.integrations import TrueGlyphLoader, TrueGlyphReader

docs = TrueGlyphLoader("report.pdf", min_trust="medium").load()       # LangChain: one Document per page
docs = TrueGlyphReader(min_trust="medium").load_data("report.pdf")    # LlamaIndex: one Document per page
```

Pages below `min_trust` are skipped (or kept with `keep_untrusted=True`). Each document's metadata carries `trust`,
`script`, `lang`, `extractor`, `issues` and `repairs`, so you can filter or flag at query time.

### Elsewhere

| Where | How |
|---|---|
| Claude Code plugin | `/plugin marketplace add jishnucz/TrueGlyph`, then `/plugin install trueglyph@trueglyph` (MCP server + skill) |
| VS Code, Cursor | download a `.vsix` when attached to a [release](https://github.com/jishnucz/TrueGlyph/releases), or [build from source](https://github.com/jishnucz/TrueGlyph/blob/main/vscode/README.md#build-from-source). Install with `code --install-extension PATH_TO_VSIX`. Right-click a PDF and choose *Check PDF* |
| Agent skill (Claude, OpenClaw/ClawHub, Codex) | `skills/read-pdf-faithfully/SKILL.md`: when to use TrueGlyph and how to act on trust levels |
| Browser | From the source checkout, install with `python -m pip install -e ".[all]" gradio`, run `python space/app.py`, then click **Try sample PDF** or upload your own |

## How it works

For each page TrueGlyph:

1. **Measures** reference-free signs of possible damage (a Devanagari vowel sign before its consonant, a Thai
   tone mark with no letter under it, Arabic
   presentation-form codes, one Chinese character per line, a hyphenated word that is one known word...).
2. **Repairs** only what it detected, and only in ways that are checked (a split word is joined only if the result
   is a known word). It never hides what is lost: removed placeholders for missing letters keep the page `low`.
3. **Compares** available extractors when needed and keeps the reading ranked highest by its checks.
4. **Falls back to OCR** when the text layer is missing or unusable. It picks the Tesseract model from the page's
   own script, from Tesseract's script detection when a test read confirms it, or by a contest between models
   scored on what they read. If layout analysis shreds a page (Burmese), the page is read again as one block.
5. **Reasons about the whole document:** a page whose text layer is only a typed title over a scan is OCR'd, and
   when the font is broken on most pages, the remaining pages are OCR'd too.
6. **Reports** the trust level, the issues found and the repairs made.

### What it detects and repairs

| Issue | Typical source | Repair |
|---|---|---|
| `lost_glyphs`: NUL, U+FFFD, private-use or `(cid:N)` for unmapped glyphs | pypdf, pdfminer (Indic, Burmese, Khmer, math) | none possible: switch extractor or OCR; never hidden |
| `visual_order_vowels`: pre-base vowel signs (ि, ে, ெ…) before their consonant | pypdf, pdfminer | reorder into reading order |
| `doubled_vowel_signs`: a letter's marks repeated (ाा, ംം) | PyMuPDF | collapse the repeat |
| `orphan_marks`: vowel signs separated from their letter | docling-parse, pdfminer | rejoin |
| `presentation_forms`: Arabic/Hebrew glyph codes instead of letters | pypdf, pdfminer | map to letters |
| `reversed_rtl`: right-to-left lines in visual order | pdfminer | reverse, only if that makes real words |
| `cjk_fragmented`, `cjk_lookalikes`: one character per line, spaces between characters, Kangxi radicals (⼈ for 人) | vertical text, pypdf | rejoin; map to standard characters |
| `wrap_breaks`: line breaks inside words in scripts without spaces | all extractors | join full-width lines only |
| `split_words`: fragments that only form a word when joined | docling-parse | join into known words only |
| `impossible_clusters`: Thai/Lao vowels or tone marks without their consonant | pdfminer; an OCR model reading another script | rejoin split marks; otherwise switch OCR model |
| `mixed_script_garble`, `vowel_clash`, `symbol_garble`: broken font mappings | pre-Unicode fonts | none possible: OCR |
| `hyphen_breaks`, `glued_words`, `letter_spaced`: `infor- mation`, `Achainofthought`, `S U M M A R Y` | all extractors | join or split into known words only; compounds in German, Dutch or Finnish are never split |
| `ligatures`, `hidden_chars`: ﬁ ﬂ, soft hyphens, zero-width characters | many tools | expand / remove |
| `few_known_words`, `ocr_low_confidence`: garbled text or the wrong OCR model | legacy fonts, OCR | try other models; report |
| `unknown_language` (`medium`, not damage): the text matches no word list | a language without a list | none needed; pass `--lang` if you know it |
| `no_text_layer`, `engine_returned_nothing` | scans; an extractor that fails silently | OCR; use another extractor |

The thresholds were calibrated on UDHR text (`bench/calibrate.py`). In a rerun on the first 3,000 characters of
388 reference files, 139 were `high`, 248 were `medium`, and one empty excerpt was `none`. This measures how
the checks behave on reference text. Extraction and OCR are evaluated on the PDF sets below.

## Languages

TrueGlyph accepts Unicode text and runs general checks for issues such as missing-glyph markers. The checks and
available repairs depend on the script, language, and installed packages.

| Level | Languages | What is checked |
|---|---|---|
| **Structural checks** | 30 recognized script groups, plus general checks for other scripts | missing glyphs, misplaced vowel signs, presentation forms or fragmented CJK where the corresponding rules apply |
| **+ word lists** | 64 bundled dictionaries, plus 39 frequency lists with `[lexicon]` | garbled and run-together words, wrong OCR model, split and hyphenated words, which extractor read best |
| **+ OCR** | 110 language hints mapped to [Tesseract models](https://github.com/tesseract-ocr/tessdata_best) | scanned pages and broken text layers, subject to the models available and scan quality |

Character-trigram profiles select likely word lists. In the UDHR calibration they picked the expected language
for 94 of 103 texts with lists. `checks=structural` in the JSON or Python output means no dictionary check ran.
A structural-only reading can receive `high` when those checks find no issue. If a sufficiently long passage
matches a nearby word list poorly and there is little other evidence of damage, it can receive `medium` and
`unknown_language`.

| Script | Languages with word lists (* = script rules only) |
|---|---|
| Latin | English, Spanish, French, Portuguese, German, Indonesian, Malay, Vietnamese, Turkish, Italian, Polish, Dutch, Romanian, Swahili, Filipino, Czech, Hungarian, Swedish, Uzbek, Azerbaijani, Yoruba, Cebuano, Javanese, Sundanese, Kurdish, Danish, Finnish, Slovak, Norwegian, Croatian, Bosnian, Serbo-Croatian, Albanian, Lithuanian, Slovenian, Latvian, Estonian, Catalan, Galician, Basque, Afrikaans, Haitian Creole, Quechua, Irish, Welsh, Icelandic, Maltese, Luxembourgish, Breton, Occitan, Corsican, Frisian, Scottish Gaelic, Faroese, Maori, Tongan, Esperanto, Latin |
| Cyrillic | Russian, Ukrainian, Kazakh, Belarusian, Bulgarian, Serbian, Kyrgyz, Tajik, Mongolian, Macedonian, Tatar* |
| Arabic | Arabic, Persian, Urdu, Pashto, Sindhi, Uyghur |
| Hebrew · Syriac · Thaana | Hebrew, Yiddish · Syriac · Dhivehi |
| Greek · Armenian · Georgian · Ethiopic | Greek, Ancient Greek · Armenian · Georgian · Amharic, Tigrinya |
| Devanagari · Bengali | Hindi, Marathi, Nepali, Sanskrit · Bengali, Assamese |
| Gurmukhi · Gujarati · Oriya | Punjabi · Gujarati · Odia |
| Tamil · Telugu · Kannada · Malayalam · Sinhala | Tamil · Telugu · Kannada · Malayalam · Sinhala |
| Thai · Lao · Khmer · Myanmar | Thai · Lao · Khmer · Burmese (no spaces between words: text is segmented with the dictionary) |
| Han · Kana · Hangul | Chinese*, Japanese*, Korean* (script rules for CJK: fragmentation, look-alike characters, wrap breaks) |
| Tibetan · Cherokee · Canadian Aboriginal | Tibetan*, Dzongkha*, Cherokee* · Inuktitut |

`--lang` / `lang=` takes ISO 639-1 codes (`hi`, `pt-BR`, `no` are understood), or ISO 639-3 where there is none
(`ceb`, `fil`, `grc`, `syr`, `chr`).

In the current GitHub version, run `trueglyph languages` to see the recognized codes, word-list coverage for your
installation, and the OCR model names those codes request.

## Comparison with pypdf

[pypdf](https://pypdf.readthedocs.io/en/latest/user/extract-text.html) extracts the PDF's embedded text and also
supports PDF operations such as splitting and merging. TrueGlyph is a text-quality layer. It can use pypdf as
one of its extractors, look for damaged characters and words, and retry with another extractor or OCR.

### Results

The text-overlap score is word F1 for scripts written with spaces and adjacent-character-pair F1 for scripts
such as Chinese and Thai. These metrics can miss errors in reading order and do not verify exact quotes,
tables, or layout. The pypdf baseline uses `PdfReader(...).pages[i].extract_text()` with default settings.
See [Development](#development) to run the comparison with the versions you use.

### Real PDFs: 29 documents from the UN Human Rights Office

The Universal Declaration of Human Rights as published by OHCHR, in PDFs made over decades with about 20 different
tools; 11 are scans without a text layer and several use pre-Unicode fonts.

The OCR-enabled run reused cached Tesseract output where available. It measures the full pipeline, including
OCR, against text-only extractors. Translation mismatches in some references also affect the scores.

| Reader | Mean quality | Documents ≥ 0.90 |
|---|---|---|
| pypdf | 0.349 | 8/29 |
| PyMuPDF | 0.350 | 8/29 |
| pypdf + TrueGlyph repairs | 0.378 | 9/29 |
| TrueGlyph, OCR off | 0.378 | 9/29 |
| **TrueGlyph, OCR on** | **0.782** | **14/29** |

| Document | Best plain extractor | **TrueGlyph** | Trust | How |
|---|---|---|---|---|
| Vietnamese (legacy font) | 0.004 | **0.998** | high | OCR with the Vietnamese model, chosen by contest |
| Chinese (a space between all characters) | 0.155 | **0.979** | high | text layer, spaces removed |
| Hebrew (dingbat font) | 0.000 | **0.976** | high | OCR |
| Georgian (legacy font) | 0.002 | **0.958** | high | OCR |
| Hindi | 0.000 | **0.957** | high | OCR |
| Marathi | 0.549 | **0.947** | high | OCR, checked against the bundled Marathi word list |
| Khmer (legacy font) | 0.000 | **0.837** | low | OCR with the Khmer model, chosen by contest |
| Bengali (typed title over a scanned page) | 0.000 | **0.795** | high | OCR under the title |
| Thai (scan) | 0.000 | **0.778** | medium | OCR |
| Burmese (pre-Unicode font) | 0.000 | **0.749** | low | OCR, page re-read as one block |
| English, French, German, Spanish, Russian, Greek, Japanese, Korean | 0.94–0.99 | unchanged | high | text layer, untouched |

Not recovered, and reported as such:

| Document | TrueGlyph | Trust | Why |
|---|---|---|---|
| Urdu (Nastaliq scan) | 0.083 | low | no Tesseract model reads Nastaliq at this quality |
| Malayalam | 0.259 | low | scanned at about 60 dpi in the old Malayalam script |
| Tamil | 0.327 | high | the OCR text is clean; the benchmark's reference is a different Tamil translation |
| Armenian | 0.640 | high | same for every reader; the reference is a different translation |

**Are the trust levels honest?** Each raw extractor reading (116) was judged without the reference: of 84 damaged
readings, **80 were flagged**, including all 73 badly damaged ones; the 4 misses are the Armenian translation
mismatch. 4 of 32 intact readings were flagged `medium` (Japanese with line breaks inside words).

### Synthetic set of 30 PDFs with known text

This set contains UDHR excerpts rendered to PDF by Chromium across 22 dominant script groups. It includes
vertical Japanese and Chinese and four right-to-left languages. This run used pypdf 7.2.0, PyMuPDF 2.2,
pdfminer.six 20260107, docling-parse 7.28.0, and wordfreq 3.1.1. OCR was disabled for all rows.

| Reader | Mean quality | Worst document | Documents ≥ 0.90 |
|---|---|---|---|
| pypdf | 0.673 | 0.000 | 13/30 |
| pdfminer | 0.610 | 0.000 | 11/30 |
| docling-parse | 0.814 | 0.000 | 16/30 |
| PyMuPDF (best single extractor) | 0.875 | 0.000 | 23/30 |
| pypdf + TrueGlyph repairs | 0.853 | 0.328 | 18/30 |
| PyMuPDF + TrueGlyph repairs | 0.970 | 0.627 | 28/30 |
| **TrueGlyph** | **0.978** | **0.714** | **29/30** |

TrueGlyph scored above pypdf on 22 PDFs and tied on 8. PyMuPDF alone scored better on one Tamil PDF
(0.985 versus 0.970), and the Malayalam PDF remained the hardest for TrueGlyph (0.714).

| Trust assigned (120 raw readings) | Readings | Mean true quality | Actually damaged (< 0.90) |
|---|---|---|---|
| high | 41 | 0.985 | 2% |
| medium | 15 | 0.925 | 27% |
| low | 64 | 0.545 | 81% |

All 24 badly damaged readings were flagged; 56 of 57 damaged readings were flagged. Of 63 intact readings (≥ 0.90),
23 were also flagged `medium`, mostly for small real defects (0.90–0.99) or CJK/Thai/Lao line-break warnings.

### English: 24 recent arXiv papers (628 pages)

Every paper had words split by line-break hyphenation (about 119 per paper: `imple- mentation`), and PyMuPDF or
pdfminer left placeholders for unmapped symbols in 21–22 of them. TrueGlyph joins hyphenated words only into real
words (`well-known`, `k-means` stay as they are) and raises **no false alarms**: reference lists full of names and
code listings stay `high`; the 4 pages it flags really lost characters. A clean 26-page paper is checked in about two
seconds; papers where PyMuPDF loses symbols take longer, because the pages are read again with the other extractors
and the best reading is kept.

## Limitations

- **OCR quality is Tesseract's.** TrueGlyph reports OCR confidence and marks unsure pages `low`; it does not hide
  OCR errors. Two scans are beyond it. Both were also tried with every available Tesseract model, other page
  segmentations, image upscaling and a second OCR engine (EasyOCR: worse on the Urdu, no Malayalam model): Urdu
  printed in Nastaliq, and Malayalam scanned at about 60 dpi in the old script. Both stay `low`: flagged, not
  recovered.
- **Languages without a word list** (including Chinese, Japanese, Korean and Tibetan) still get structural
  checks. Subtle damage can pass these checks, even when the result is `high`. The
  Tesseract dictionaries (64 languages) have no frequencies and include fragments, so they flag damage but do not
  rank readings; for a few (Sanskrit, Kyrgyz, Yoruba, Cebuano, Tigrinya) they cover only a quarter to a third of
  clean text, so only heavy damage is flagged there.
- **Trust levels are calibrated heuristics, not probabilities.** Measured honesty is shown above.
- **Speed:** text-layer pages take milliseconds to a fraction of a second. OCR with Tesseract's best models takes
  seconds per page (pages run in parallel). When the script of a scan is unclear, a model contest adds a one-off
  cost per document; it tries the likeliest script first and stops at a clear winner.
- **Not a layout tool:** TrueGlyph checks and fixes text, not reading order of columns, tables or figures.
- Benchmark references are not perfect: some UDHR translations differ from the UN PDFs (Tamil, Armenian), and real
  PDFs include headers and page numbers, so compare readers with each other rather than with 1.0.

## Configuration

| Setting | Purpose |
|---|---|
| `TRUEGLYPH_TESSDATA` | folder with Tesseract models (`*.traineddata`); default `./.tessdata`, then Tesseract's own |
| `TRUEGLYPH_NO_DOWNLOAD` | set to `1` to never download missing OCR models |
| `TRUEGLYPH_CACHE` | where downloaded models go (default: `%LOCALAPPDATA%\trueglyph` on Windows, `~/.cache/trueglyph` elsewhere) |
| `TRUEGLYPH_TESSERACT` | path to the `tesseract` executable if it is not on `PATH` |
| `--lang` / `lang=` | ISO 639-1 language hint: picks the OCR model and word list directly |
| `--no-ocr` / `ocr=False` | never run OCR (scanned pages then come back as `none`) |

Bad input gets a plain message, not a stack trace: a missing, empty, damaged or password-protected PDF, or a page
number that does not exist (`trueglyph: error: report.pdf has 3 page(s); there is no page 5.`).

## Development

```bash
git clone https://github.com/jishnucz/TrueGlyph && cd TrueGlyph
pip install -e ".[dev]"            # editable install with pytest
pytest                             # includes an end-to-end MCP session and OCR when Tesseract is present
```

Reproduce the benchmark:

```bash
python bench/build.py              # synthetic PDFs (needs Microsoft Edge to render)
python bench/realset.py            # real PDFs from the UN Human Rights Office
python bench/run.py --output-dir benchmark-synthetic
python bench/run.py real --output-dir benchmark-real-text
python bench/run.py real --ocr --output-dir benchmark-real-ocr
python bench/calibrate.py          # signal behaviour on clean text in 388 languages
```

## Why this exists

| Evidence | Source |
|---|---|
| Two of docling's four text-quality checks "look at Latin letters only, so text in other scripts cannot be flagged by them" | [docling PR #4654](https://github.com/docling-project/docling/pull/4654) |
| Open extraction bugs: Vietnamese diacritics split, vertical Japanese (opened by a docling maintainer), Arabic في replaced by #, mixed Arabic-English | [docling #3170](https://github.com/docling-project/docling/issues/3170), [#4672](https://github.com/docling-project/docling/issues/4672), [#3802](https://github.com/docling-project/docling/issues/3802), [#3462](https://github.com/docling-project/docling/issues/3462) |
| A government problem statement: thousands of pages a day "in both English and Malayalam, sometimes in bilingual hybrids" | [Smart India Hackathon 2025, SIH25080](https://www.scribd.com/document/912761306/SIH-2025-Problem-Statements) (Kochi Metro) |
| Measured here: 30 PDFs through four extractors | [Results](#results) |

TrueGlyph came out of a search for an unmet need in the AI-agent ecosystem across more than 60 candidate areas. This
one was found by testing extractors and measuring where they fail, then confirmed by the independent sources above.

## Contributing

If TrueGlyph misses a problem, [report it on GitHub](https://github.com/jishnucz/TrueGlyph/issues/new?template=pdf-text.yml) with a
shareable sample PDF, the page number and language, the expected text, and the output of
`trueglyph read sample.pdf --pages 1 -v` (substitute the affected page number). For a private document, share
only a redacted or synthetic reproduction. Run `pytest` before submitting a pull request. Use `bench/calibrate.py`
to measure false alarms introduced by new checks.

## License

TrueGlyph's source is MIT-licensed. Its required [PyMuPDF dependency](https://pymupdf.io/licensing) is available
under AGPLv3 or a commercial license. The bundled word lists in `src/trueglyph/wordlists/` come from the Tesseract
OCR models (Apache-2.0). The language profiles are partly derived from wordfreq's data (CC BY-SA 4.0). See the
NOTICE file in that folder.
Benchmark PDFs are derived from the Universal Declaration of Human Rights (public domain / UN) and OHCHR publications.
