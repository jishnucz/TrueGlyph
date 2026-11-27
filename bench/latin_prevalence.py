"""English PDFs: how often does each extractor's text carry silent defects, and what does the repair change?
Uses the library's own detectors (so the numbers describe the shipped code). Corpus: 24 recent arXiv papers
across five fields (bench/data/arxiv)."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extract_all import cached  # noqa: E402

from glyphguard.engines import available_text_engines  # noqa: E402
from glyphguard.signals import HIDDEN, JUNK, LIGATURE, hyphen_breaks, letter_spaced, split_glued  # noqa: E402

HERE = Path(__file__).parent


def main():
    pdfs = sorted((HERE / "data" / "arxiv").glob("*.pdf"))
    rows = {}
    for e in available_text_engines():
        s = {"papers": 0, "papers_with_hyphen_breaks": 0, "hyphen_breaks": 0, "papers_with_glued": 0, "glued": 0,
             "papers_with_ligatures": 0, "papers_with_hidden": 0, "papers_with_lost_glyphs": 0, "letter_spaced": 0}
        for pdf in pdfs:
            text = "\n".join(cached(pdf, e))
            if len(text) < 2000:
                continue
            s["papers"] += 1
            h = len(hyphen_breaks(text, "en"))
            g = sum(1 for t in set(re.findall(r"[A-Za-z]{15,}", text)) if split_glued(t, "en"))
            s["hyphen_breaks"] += h
            s["papers_with_hyphen_breaks"] += h > 0
            s["glued"] += g
            s["papers_with_glued"] += g > 0
            s["papers_with_ligatures"] += bool(LIGATURE.search(text))
            s["papers_with_hidden"] += bool(HIDDEN.search(text))
            s["papers_with_lost_glyphs"] += bool(JUNK.search(text))
            s["letter_spaced"] += len(letter_spaced(text, "en"))
        rows[e.name] = s
        print(e.name, s)
    (HERE / "results" / "latin_prevalence.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
