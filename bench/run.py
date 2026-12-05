"""TrueGlyph benchmark: extraction quality per engine vs. TrueGlyph, and how well trust levels flag damage.

    python bench/build.py          # once: build the synthetic set
    python bench/run.py [real] [--ocr] [--output-dir DIR]

The text-overlap score uses word F1 for scripts written with spaces and adjacent-character-pair F1 for scripts
written without spaces (see metrics.py).
A reading counts as DAMAGED when its quality is below 0.90.
"""
import argparse
import json
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import pair_f1, unspaced, word_f1  # noqa: E402

from trueglyph import __version__  # noqa: E402
from trueglyph.assess import assess  # noqa: E402
from trueglyph.engines import PyMuPDF, available_text_engines  # noqa: E402
from trueglyph.guard import Reader  # noqa: E402
from trueglyph.repair import repair  # noqa: E402

HERE = Path(__file__).parent
DAMAGED = 0.90


def cache_ocr(reader):
    """Benchmark-only: keep OCR output on disk so reruns after code changes do not repeat slow OCR."""
    original = reader.tess.tsv
    folder = HERE / "results" / "raw" / "ocr_tsv"
    folder.mkdir(parents=True, exist_ok=True)

    def tsv(path, index, langs, vertical=False, dpi=None, clip=None, psm=None):
        tag = f"{'__v' if vertical else ''}{f'__dpi{dpi}' if dpi else ''}{'__clip' if clip else ''}"               f"{f'__psm{psm}' if psm else ''}"
        key = folder / f"{Path(path).stem}__p{index}__{langs.replace('+', '_')}{tag}.tsv"
        if key.exists():
            return key.read_text(encoding="utf-8")
        out = original(path, index, langs, vertical, dpi=dpi, clip=clip, psm=psm)
        key.write_text(out, encoding="utf-8")
        return out
    reader.tess.tsv = tsv


def main(use_ocr=False, set_name="synthetic", output_dir=HERE / "results", reuse_ocr=False):
    data = HERE / "data" / set_name
    engines = available_text_engines()
    names = [e.name for e in engines]
    rows, detect = [], []
    metadata = {"trueglyph": __version__, "ocr": use_ocr, "reuse_ocr": reuse_ocr, "packages": {}}
    for package in ("pymupdf", "pdfminer.six", "docling-parse", "pypdf", "wordfreq"):
        try:
            metadata["packages"][package] = version(package)
        except PackageNotFoundError:
            continue
    print(json.dumps(metadata), flush=True)
    for pdf in sorted(data.glob("*.pdf")):
        doc = pdf.stem
        if not (data / f"{doc}.txt").exists():
            continue  # no reference text: not scored (see bench/showcase.py)
        ref = (data / f"{doc}.txt").read_text(encoding="utf-8")
        metric = pair_f1 if unspaced(ref) else word_f1
        infos = PyMuPDF.info(str(pdf))
        row = {"doc": doc}
        reader = Reader(engines=engines, ocr=use_ocr)
        if use_ocr and not reader.ocr:
            raise SystemExit("Tesseract is required for --ocr.")
        if reuse_ocr:
            cache_ocr(reader)
        for e in engines:
            try:
                pages = e.pages(str(pdf))
            except Exception as exc:
                print(f"{doc} / {e.name}: extraction failed: {exc}", file=sys.stderr)
                pages = []
            row[e.name] = round(metric(ref, "\n".join(pages)), 4)
            row[e.name + "+repair"] = round(metric(ref, "\n".join(repair(p).text for p in pages)), 4)
            # detection: does the trust level flag a damaged reading? (document = worst page)
            levels = [assess(p, infos[i] if i < len(infos) else None).trust for i, p in enumerate(pages)]
            worst = min(levels, key=["none", "low", "medium", "high"].index) if levels else "none"
            detect.append({"doc": doc, "engine": e.name, "quality": row[e.name], "trust": worst})
        t = time.time()
        result = reader.read(str(pdf))
        row["trueglyph"] = round(metric(ref, result.text), 4)
        row["trueglyph_trust"] = result.trust
        row["trueglyph_engines"] = sorted({p.engine for p in result.pages})
        row["seconds"] = round(time.time() - t, 1)
        rows.append(row)
        print(f"{doc:14} " + " ".join(f"{row[n]:.3f}" for n in names) + f" | trueglyph {row['trueglyph']:.3f} "
              f"{result.trust:6} {','.join(row['trueglyph_engines'])}", flush=True)
    if not rows:
        raise SystemExit(f"No PDFs with reference text in {data}. Build the benchmark corpus first.")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / f"results_{set_name}.json").write_text(
        json.dumps({"settings": metadata, "rows": rows, "detection": detect}, indent=1, ensure_ascii=False),
        encoding="utf-8")
    report(rows, detect, names, set_name, output_dir)


def report(rows, detect, names, set_name, output_dir):
    def mean(k):
        return sum(r[k] for r in rows) / len(rows)

    def worst(k):
        return min(r[k] for r in rows)

    def ok(k):
        return sum(r[k] >= DAMAGED for r in rows)

    lines = [f"## {set_name}: {len(rows)} documents", "",
             "| Reader | Mean quality | Worst document | Documents ≥ 0.90 |", "|---|---|---|---|"]
    for k in names + [n + "+repair" for n in names] + ["trueglyph"]:
        lines.append(f"| {k} | {mean(k):.3f} | {worst(k):.3f} | {ok(k)}/{len(rows)} |")
    best_single = max(names, key=mean)
    lines += ["", f"Best single engine: **{best_single}**. Per document:", "",
              "| Document | " + " | ".join(names) + " | TrueGlyph | trust |",
              "|---|" + "---|" * (len(names) + 2)]
    for r in rows:
        lines.append(f"| {r['doc']} | " + " | ".join(f"{r[n]:.3f}" for n in names) +
                     f" | **{r['trueglyph']:.3f}** | {r['trueglyph_trust']} |")
    # detection
    dmg = [d for d in detect if d["quality"] < DAMAGED]
    cln = [d for d in detect if d["quality"] >= DAMAGED]
    caught = sum(d["trust"] != "high" for d in dmg)
    false_alarm = sum(d["trust"] != "high" for d in cln)
    severe_dmg = [d for d in detect if d["quality"] < 0.5]
    lines += ["", "### What each trust level means in practice (raw engine readings, judged without the reference)",
              "", "| Trust assigned | Readings | Mean true quality | Lowest | Share below 0.90 |", "|---|---|---|---|---|"]
    for level in ["high", "medium", "low", "none"]:
        qs = [d["quality"] for d in detect if d["trust"] == level]
        if qs:
            lines.append(f"| {level} | {len(qs)} | {sum(qs) / len(qs):.3f} | {min(qs):.3f} | "
                         f"{100 * sum(q < DAMAGED for q in qs) / len(qs):.0f}% |")
    lines += ["", "### Does the trust level flag damaged readings? (no reference text used)", "",
              f"- Damaged readings (quality < {DAMAGED}): {len(dmg)}; flagged as not-high: **{caught}** "
              f"({100 * caught / max(len(dmg), 1):.0f}%)",
              f"- Badly damaged (quality < 0.5): {len(severe_dmg)}; flagged: "
              f"**{sum(d['trust'] != 'high' for d in severe_dmg)}**",
              f"- Intact readings (quality ≥ {DAMAGED}): {len(cln)}; wrongly flagged: **{false_alarm}** "
              f"({100 * false_alarm / max(len(cln), 1):.0f}%)",
              "", "Missed damaged readings:"]
    lines += [f"- {d['doc']} / {d['engine']}: quality {d['quality']:.3f}, trust {d['trust']}"
              for d in dmg if d["trust"] == "high"] or ["- none"]
    lines += ["", "Intact readings flagged anyway:"]
    lines += [f"- {d['doc']} / {d['engine']}: quality {d['quality']:.3f}, trust {d['trust']}"
              for d in cln if d["trust"] != "high"] or ["- none"]
    md = "\n".join(lines) + "\n"
    (output_dir / f"RESULTS_{set_name}.md").write_text(md, encoding="utf-8")
    print("\n" + md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("set_name", nargs="?", default="synthetic", choices=("synthetic", "real"))
    parser.add_argument("--ocr", action="store_true", help="enable Tesseract for TrueGlyph")
    parser.add_argument("--reuse-ocr", action="store_true", help="reuse cached OCR from the same PDF and model setup")
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    args = parser.parse_args()
    if args.reuse_ocr and not args.ocr:
        parser.error("--reuse-ocr requires --ocr")
    main(args.ocr, args.set_name, args.output_dir, args.reuse_ocr)
