# TrueGlyph for VS Code

PDF extractors silently corrupt Hindi, Bengali, Tamil, Malayalam, Thai, Khmer, Burmese, Arabic, Urdu, Hebrew and
vertical Japanese/Chinese text: vowel signs out of order, letters doubled, words split, glyph codes instead of
letters, right-to-left lines reversed, or nothing at all from scanned pages. **TrueGlyph** tells you, page by
page, whether the text can be trusted, repairs it, and falls back to OCR.

## Features

- **Copilot agent mode gets the tools**: the extension registers the TrueGlyph MCP server, so agents can call
  `read_pdf` (faithful text + trust level per page) and `check_text` (verify text from any other extractor).
- **TrueGlyph: Check PDF**: right-click a PDF in the Explorer for a per-page trust report, the problems found, the
  repairs made and the best text.
- **TrueGlyph: Check Selected Text**: select text that came from any PDF tool or RAG chunk; TrueGlyph reports
  silent damage and offers to replace it with the repaired version.

**High** means the checks found no issue. **Medium** means review the warnings. Verify exact quotes against the
PDF even at high trust. Avoid quoting or indexing pages with **low** or **none** trust.

## Requirements

```bash
pip install "trueglyph[all]"
```

For scanned pages, install [Tesseract](https://github.com/tesseract-ocr/tesseract) and its script models.

## Build from source

Run these commands from the repository's `vscode` directory with Node.js 22.

```bash
npm ci
npm run compile
npm run package
```

Use **Extensions: Install from VSIX...** in the command palette and select the generated `.vsix` file.

## Settings

- `trueglyph.cli`: path to the `trueglyph` command
- `trueglyph.mcpCommand`: command that starts the MCP server (`trueglyph-mcp`)
- `trueglyph.ocr`: run OCR for pages without usable text (default on)
- `trueglyph.lang`: optional language hint (`hi`, `ta`, `th`, `ar`, `ja`, ...)
