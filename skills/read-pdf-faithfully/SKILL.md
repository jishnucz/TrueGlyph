---
name: read-pdf-faithfully
description: Read PDFs without silently corrupted text, in any script. Use whenever a PDF may contain non-Latin text (Hindi, Bengali, Tamil, Malayalam, Thai, Khmer, Burmese, Arabic, Urdu, Persian, Hebrew, Chinese, Japanese, Korean), scanned pages, or old/unusual fonts - and before quoting, indexing or summarising PDF text. Also use to check text another tool extracted.
metadata: {"openclaw": {"requires": {"bins": ["trueglyph"]}, "install": [{"kind": "pip", "package": "trueglyph[all]"}]}}
---

# Read PDFs faithfully with TrueGlyph

Ordinary PDF-to-text tools return damaged text **without any error** for many scripts: vowel signs in the wrong
order, letters doubled, words split, glyph codes instead of Arabic letters, right-to-left lines reversed, vertical
Japanese split one character per line, or nothing from scanned pages. TrueGlyph checks every page, repairs what it
can, falls back to OCR, and says how far each page can be trusted.

## Reading a PDF

```bash
trueglyph read FILE.pdf --json            # best text + trust level per page
trueglyph read FILE.pdf --text            # just the text
trueglyph read FILE.pdf --lang hi --json  # optional language hint (ISO 639-1)
```

If the TrueGlyph MCP server is connected, call `read_pdf(path)` instead. If `trueglyph` is not installed, run it
without installing: `uvx --from "trueglyph[all] @ git+https://github.com/jishnucz/TrueGlyph" trueglyph read FILE.pdf --json` (or `pip install "trueglyph[all] @ git+https://github.com/jishnucz/TrueGlyph"`).

## Using the result

For each page, act on `trust`:

| trust | what to do |
|---|---|
| `high` | use the text normally |
| `medium` | usable; double-check exact quotes, names and numbers against the page |
| `low` | do **not** quote, cite or index this page as text; tell the user the page's text is damaged and why (`issues`) |
| `none` | the page has no usable text (scan without OCR, or OCR failed); say so instead of guessing |

Never present text from a `low` or `none` page as if it were exact. When you summarise a document, mention which
pages could not be read reliably.

## Checking text from another tool

```bash
echo "TEXT" | trueglyph check --repair    # trust, issues and a repaired version
```

or the MCP tool `check_text(text, repair_text=true)`. Use it on RAG chunks or copied PDF text before relying on it.
