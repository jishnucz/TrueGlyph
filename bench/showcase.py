"""Real documents without a reference text: show what GlyphGuard decided per page, and a sample of the text,
next to what a plain extractor (PyMuPDF) returns. For eyeballing, not scoring.

    python bench/showcase.py [name ...]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run import cache_ocr  # noqa: E402

from glyphguard.engines import PyMuPDF  # noqa: E402
from glyphguard.guard import Reader  # noqa: E402

HERE = Path(__file__).parent
DEFAULT = ["jp_diet_vertical", "ohchr_snh", "ohchr_tcw", "ohchr_tcv"]


def sample(t: str, n=110) -> str:
    return " ".join(t.split())[:n]


def main(names):
    out = [f"# Showcase: real PDFs without a reference text", ""]
    for name in names:
        pdf = HERE / "data" / "real" / f"{name}.pdf"
        reader = Reader()
        cache_ocr(reader)
        plain = PyMuPDF().pages(str(pdf))
        result = reader.read(str(pdf), pages=[1, 2])
        out += [f"## {name}  (document trust: {result.trust})", ""]
        for p in result.pages:
            out += [f"- page {p.page}: **{p.trust}**, {p.script}, via `{p.engine}`; issues before the fix: "
                    + (", ".join(i["code"] for i in p.issues) or "none"),
                    f"  - plain PyMuPDF: `{sample(plain[p.page - 1]) or '(no text)'}`",
                    f"  - GlyphGuard:    `{sample(p.text) or '(no text)'}`"]
        out.append("")
    md = "\n".join(out)
    (HERE / "results" / "SHOWCASE.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main(sys.argv[1:] or DEFAULT)
