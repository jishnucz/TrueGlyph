# Launch kit

The GitHub repo is live. Publishing everywhere else is automated by `.github/workflows/publish.yml`, which runs when
a GitHub release is published (or by hand: **Actions -> publish -> Run workflow**). Each target needs a one-time
setup in an account only you can open; until then that job fails (PyPI) or is skipped (the others).

## 1. Publishing checklist

| # | Where | One-time setup (you) | Then |
|---|---|---|---|
| 1 | **GitHub** | done: https://github.com/jishnucz/TrueGlyph | CI on every push |
| 2 | **PyPI** | Log in at pypi.org -> *Your account -> Publishing -> Add a new pending publisher*: project `trueglyph`, owner `jishnucz`, repository `TrueGlyph`, workflow `publish.yml`, environment `pypi`. No token. | automatic |
| 3 | **MCP Registry** | nothing (GitHub OIDC proves the `io.github.jishnucz` namespace; `server.json` is validated) | automatic, after PyPI |
| 4 | **VS Code Marketplace** | Create publisher `trueglyph` at marketplace.visualstudio.com/manage (or change `publisher` in `vscode/package.json`); Azure DevOps token with *Marketplace: Manage* -> repo secret `VSCE_PAT` | automatic |
| 5 | **Open VSX** (Cursor, VSCodium, Windsurf) | open-vsx.org account, namespace `trueglyph`, token -> repo secret `OVSX_PAT` | automatic |
| 6 | **Hugging Face Space** | write token -> repo secret `HF_TOKEN`; repo variable `HF_SPACE` = `your-hf-username/trueglyph` | automatic, after PyPI |
| 7 | **Claude Code** | nothing: `/plugin marketplace add jishnucz/TrueGlyph` then `/plugin install trueglyph@trueglyph` | - |
| 8 | **ClawHub (OpenClaw)** | `clawhub publish skills/read-pdf-faithfully` from your ClawHub account | - |
| 9 | **Hugging Face dataset** | upload the benchmark (`bench/data/synthetic` + results) | `bench/` scripts rebuild it |
| 10 | **Awesome lists** | PRs to awesome-mcp-servers, awesome-rag, awesome-document-understanding, awesome-indic-nlp | one-line descriptions below |
| 11 | **Upstream maintainers** | post the issue drafts below (docling, pypdf, pdfminer.six) | drafts below |

Secrets and variables live in the repo under *Settings -> Secrets and variables -> Actions*.

After PyPI is live, switch `.claude-plugin/plugin.json` and `skills/read-pdf-faithfully/SKILL.md` from the
`git+https://...` form back to plain `trueglyph[all]` (faster), and drop the "until the PyPI release" note in the
README.

New version: bump `version` in `pyproject.toml`, `server.json` (twice) and `vscode/package.json`, then publish a
GitHub release `vX.Y.Z`.

## 2. One-line descriptions

- **Short**: Tells AI agents when PDF text can't be trusted — in every script — and fixes it.
- **Awesome lists**: *TrueGlyph* — detects and repairs silently corrupted PDF text (Indic, Thai, Arabic, Hebrew,
  vertical CJK…), per-page trust levels, OCR fallback; CLI, Python, MCP, LangChain/LlamaIndex loaders.

## 3. Show HN draft

> **Show HN: TrueGlyph – your PDF loader is silently corrupting non-English text**
>
> I measured four popular PDF extractors (pypdf, pdfminer.six, docling-parse, PyMuPDF) on the same document in 24
> scripts. None of them raises an error, but for many scripts the text they return is damaged: Hindi vowel signs in
> drawing order, Malayalam letters doubled, Arabic returned as presentation-form glyph codes, Hebrew reversed,
> vertical Japanese with a space between every character. pypdf — the default in many RAG loaders — kept 11% of
> the Urdu words; every extractor scored 0.00 on vertical Japanese and Chinese.
>
> TrueGlyph checks each page for damage without needing the original text (it looks for patterns that correctly
> encoded text in that script never contains — calibrated on 388 languages), repairs what can be repaired, compares
> extractors, falls back to OCR with the right script model, and returns a trust level per page so an agent knows
> what it may quote. On the benchmark: mean quality 0.978 vs 0.875 for the best single extractor; every badly
> damaged reading flagged.
>
> It runs locally, no API keys: CLI, Python, an MCP server (Claude Code, Copilot agent mode, OpenClaw…) and
> LangChain/LlamaIndex loaders. The benchmark is reproducible from the repo. Limitations are in the README — e.g.
> Malayalam/Kannada word splits are not detected yet, and OCR quality is Tesseract's.

## 4. Reddit (r/LocalLLaMA, r/LanguageTechnology, r/Rag) draft

> **If your RAG pipeline ingests Hindi/Tamil/Thai/Arabic/Japanese PDFs, check what your loader actually returns**
>
> [one image: the per-document table from the README]
>
> Same text, four extractors, 24 scripts: words split at vowel signs, doubled vowel signs, Arabic glyph codes,
> reversed Hebrew, vertical CJK one character per line — no errors raised. I built an open-source checker that
> flags and repairs this per page (trust level for agents), with OCR fallback. Benchmark + code: <link>.
> Feedback from native readers of these scripts is very welcome — especially on the failure cases.

## 5. LinkedIn draft

> AI agents increasingly read documents for us — contracts, government notices, research. For billions of people
> those documents are not in English, and the tools that turn PDFs into text quietly corrupt many scripts. I
> measured it (24 scripts, 4 popular extractors, 32 real UN documents) and built TrueGlyph: it tells an agent, page
> by page, whether the text can be trusted, repairs it, and falls back to OCR. Open source, runs locally. <link>

## 6. Upstream issue drafts

**docling** (follow-up to PR #4654, which notes its checks look at Latin letters only):

> Title: Script-aware text-layer checks — measurements on 24 scripts
>
> Following #4654 (checks "look at Latin letters only"), I measured docling-parse on the same UDHR text in 24
> scripts (Chromium-generated PDFs). Word-level quality: Tamil 0.245, Gujarati 0.651, Punjabi 0.654, Marathi 0.609,
> Thai 0.880 (character pairs), vertical Japanese 0.006, vertical Chinese 0.000; main causes: whitespace inserted
> after a virama / before vowel signs, and spaces between vertical CJK characters. Reference-free signals that
> detect these (calibrated on clean text in 388 languages) and the benchmark are here: <link>. Happy to contribute
> the checks to `text_quality.py` if useful.

**pypdf**:

> Title: Arabic/Persian/Urdu extracted as presentation forms; Devanagari pre-base vowels in visual order
>
> On Chromium-generated PDFs, `extract_text()` returns Arabic presentation-form code points (U+FE70–FEFF) for 55–60%
> of letters (Urdu word F1 0.106), and Devanagari/Bengali/Gujarati pre-base vowel signs before their consonant.
> Reproduction PDFs and a script: <link>. Mapping presentation forms through NFKC restores Urdu to 0.969.

**pdfminer.six**:

> Title: Hebrew/Arabic text returned in visual order; `(cid:N)` placeholders not flagged
>
> Hebrew comes out reversed (word F1 0.019; reversing lines restores 1.000) and Arabic as presentation forms.
> Reproduction: <link>.

## 7. After launch

- Answer every issue in the first week; ask native readers to submit failing PDFs (they become benchmark cases).
- A short paper for ICDAR (document analysis) or an ACL/LREC demo track: benchmark + reference-free signals.
