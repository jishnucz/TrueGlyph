# Publishing and outreach

## Where to publish

| Channel | Purpose | Status or setup |
| --- | --- | --- |
| [GitHub](https://github.com/jishnucz/TrueGlyph) and [PyPI](https://pypi.org/project/trueglyph/) | Source, issues, benchmarks, and Python installation | Both live. A published GitHub release triggers the PyPI publish job. |
| [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.jishnucz%2Ftrueglyph) | Agent-tool discovery | Listed. The registry workflow publishes a new listing after its PyPI package is available. |
| [Hugging Face Spaces](https://huggingface.co/docs/hub/spaces-overview) | Let people try the four-script sample in their browser | The app lives in `space/`. To deploy with the release workflow, set the `HF_SPACE` repository variable and the `HF_TOKEN` repository secret. |
| [GitHub Releases](https://github.com/jishnucz/TrueGlyph/releases) | Share an installable VS Code extension | Release builds attach a VSIX. VS Code Marketplace and Open VSX are optional channels when the matching publisher token is configured. |

Keep the README as the source of truth for results. Give people the demo first and ask for a shareable PDF with an
extraction problem they can reproduce. An example from their own workflow is more useful than a star count.

## Release checklist

1. Update the versions in `pyproject.toml`, `src/trueglyph/__init__.py`, both entries in `server.json`, and the
   Claude plugin and VS Code manifests. Update the VS Code lockfile's package version too.
2. Run tests, build the wheel and VSIX, and confirm that CI on the release commit passes.
3. Publish a GitHub release tagged `vX.Y.Z`. Check the PyPI package, MCP listing and attached VSIX after publish.
4. If a Space is configured, confirm that **Try sample PDF** works in a signed-out browser before sharing its link.

## Show HN draft

**Show HN: TrueGlyph checks multilingual PDF text before you index it**

A PDF can look fine on screen while its text layer drops Hindi vowel signs, puts a space between Japanese
characters, or returns Urdu glyph forms that break search. I built TrueGlyph to make those errors visible before
a RAG pipeline or an AI agent ingests the text. It runs locally and reports what it found and what it repaired
for each page.

On 30 generated multilingual PDFs, the mean text-overlap score went from 0.673 with pypdf to 0.978 with
TrueGlyph, both with OCR off. On 29 real UN PDFs, the scores were 0.349 and 0.378 without OCR. With Tesseract
enabled, TrueGlyph reached 0.782 on that real set. The README links to the method and limitations.

Try the bundled document with `python -m pip install "trueglyph[lexicon]" pypdf` and then
`trueglyph demo --no-ocr`. If you have a public or synthetic PDF whose text comes out wrong, I'd like to know
the language, affected page and what the text should say.

[Project, demo and benchmark](https://github.com/jishnucz/TrueGlyph) |
[Report a sample PDF](https://github.com/jishnucz/TrueGlyph/issues/new?template=pdf-text.yml)

Use the project's GitHub link or a working Space as the submission URL. Follow the
[Show HN guidelines](https://news.ycombinator.com/showhn.html).
