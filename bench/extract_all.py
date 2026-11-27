"""Run every text engine on every benchmark PDF once and cache the output (bench/results/raw/)."""
import json
import sys
from pathlib import Path

from glyphguard.engines import available_text_engines

HERE = Path(__file__).parent
RAW = HERE / "results" / "raw"


def cached(doc_pdf: Path, engine) -> list[str]:
    out = RAW / doc_pdf.parent.name / f"{doc_pdf.stem}__{engine.name}.json"
    if out.exists():
        return json.loads(out.read_text(encoding="utf-8"))
    try:
        pages = engine.pages(str(doc_pdf))
    except Exception as e:
        print(f"  {engine.name} failed on {doc_pdf.name}: {type(e).__name__}: {e}", file=sys.stderr)
        pages = []
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return pages


def main(set_name="synthetic"):
    for pdf in sorted((HERE / "data" / set_name).glob("*.pdf")):
        for e in available_text_engines():
            cached(pdf, e)
        print("extracted", pdf.stem)


if __name__ == "__main__":
    main(*sys.argv[1:])
