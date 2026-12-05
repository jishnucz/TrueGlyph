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

## Show HN submission notes

Write and submit the post yourself. Hacker News asks members to write their own posts and submit them manually.
The [Show HN guidelines](https://news.ycombinator.com/showhn.html) explain what people should be able to try, and
the [Hacker News guidelines](https://news.ycombinator.com/newsguidelines.html) cover authorship and posting.

- Link to [the project](https://github.com/jishnucz/TrueGlyph) or a verified working Space.
- Explain which PDF extraction problem led you to build TrueGlyph and what you learned from one example.
- The benchmark scored TrueGlyph at 0.978 versus 0.673 for pypdf on 30 generated PDFs with OCR off for both.
  On 29 real PDFs, TrueGlyph scored 0.378 with OCR off and 0.782 with OCR on. The README explains the scores.
- Invite people to [share a reproducible PDF](https://github.com/jishnucz/TrueGlyph/issues/new?template=pdf-text.yml),
  with the affected page, language and expected text.
