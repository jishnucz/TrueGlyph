"""GlyphGuard benchmark: extraction quality per engine vs. GlyphGuard, and how well trust levels flag damage.

    python bench/build.py          # once: build the synthetic set
    python bench/extract_all.py    # once: cache every engine's output
    python bench/run.py [--ocr]    # score and write bench/results/{results.json,RESULTS.md}

Quality is the share of the reference text a search index would see intact: word F1 for scripts written with
spaces, adjacent-character-pair F1 for scripts written without (see metrics.py).
A reading counts as DAMAGED when its quality is below 0.90.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import score  # noqa: E402

from glyphguard.assess import assess  # noqa: E402
from glyphguard.engines import PyMuPDF, available_text_engines  # noqa: E402
from glyphguard.guard import Reader  # noqa: E402
from glyphguard.repair import repair  # noqa: E402

HERE = Path(__file__).parent
DAMAGED = 0.90


def cache_ocr(reader):
    """Benchmark-only: keep OCR output on disk so reruns after code changes do not repeat slow OCR."""
    original = reader.tess.page
    folder = HERE / "results" / "raw" / "ocr"
    folder.mkdir(parents=True, exist_ok=True)

    def page(path, index, langs, vertical=False, dpi=None, clip=None):
        tag = f"{'__v' if vertical else ''}{f'__dpi{dpi}' if dpi else ''}{'__clip' if clip else ''}"
        key = folder / f"{Path(path).stem}__p{index}__{langs.replace('+', '_')}{tag}.json"
        if key.exists():
            text, conf = json.loads(key.read_text(encoding="utf-8"))
            return text, conf
        text, conf = original(path, index, langs, vertical, dpi=dpi, clip=clip)
        key.write_text(json.dumps([text, conf], ensure_ascii=False), encoding="utf-8")
        return text, conf
    reader.tess.page = page


def main(use_ocr=False, set_name="synthetic"):
    data, raw = HERE / "data" / set_name, HERE / "results" / "raw" / set_name
    engines = available_text_engines()
    names = [e.name for e in engines]
    rows, detect = [], []
    for pdf in sorted(data.glob("*.pdf")):
        doc = pdf.stem
        if not (data / f"{doc}.txt").exists():
            continue  # no reference text: not scored (see bench/showcase.py)
        ref = (data / f"{doc}.txt").read_text(encoding="utf-8")
        infos = PyMuPDF.info(str(pdf))
        row = {"doc": doc}
        reader = Reader(engines=engines, ocr=use_ocr)
        cache_ocr(reader)
        for e in engines:
            pages = json.loads((raw / f"{doc}__{e.name}.json").read_text(encoding="utf-8"))
            reader._cache[(e.name, str(pdf))] = pages
            row[e.name] = score(ref, "\n".join(pages))["main"]
            row[e.name + "+repair"] = score(ref, "\n".join(repair(p).text for p in pages))["main"]
            # detection: does the trust level flag a damaged reading? (document = worst page)
            levels = [assess(p, infos[i] if i < len(infos) else None).trust for i, p in enumerate(pages)]
            worst = min(levels, key=["none", "low", "medium", "high"].index) if levels else "none"
            detect.append({"doc": doc, "engine": e.name, "quality": row[e.name], "trust": worst})
        t = time.time()
        result = reader.read(str(pdf))
        row["glyphguard"] = score(ref, result.text)["main"]
        row["glyphguard_trust"] = result.trust
        row["glyphguard_engines"] = sorted({p.engine for p in result.pages})
        row["seconds"] = round(time.time() - t, 1)
        rows.append(row)
        print(f"{doc:14} " + " ".join(f"{row[n]:.3f}" for n in names) + f" | glyphguard {row['glyphguard']:.3f} "
              f"{result.trust:6} {','.join(row['glyphguard_engines'])}")
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"results_{set_name}.json").write_text(json.dumps({"rows": rows, "detection": detect}, indent=1,
                                                             ensure_ascii=False), encoding="utf-8")
    report(rows, detect, names, set_name)


def report(rows, detect, names, set_name):
    def mean(k):
        return sum(r[k] for r in rows) / len(rows)

    def worst(k):
        return min(r[k] for r in rows)

    def ok(k):
        return sum(r[k] >= DAMAGED for r in rows)

    lines = [f"## {set_name}: {len(rows)} documents", "",
             "| Reader | Mean quality | Worst document | Documents ≥ 0.90 |", "|---|---|---|---|"]
    for k in names + [n + "+repair" for n in names] + ["glyphguard"]:
        lines.append(f"| {k} | {mean(k):.3f} | {worst(k):.3f} | {ok(k)}/{len(rows)} |")
    best_single = max(names, key=mean)
    lines += ["", f"Best single engine: **{best_single}**. Per document:", "",
              "| Document | " + " | ".join(names) + " | GlyphGuard | trust |",
              "|---|" + "---|" * (len(names) + 2)]
    for r in rows:
        lines.append(f"| {r['doc']} | " + " | ".join(f"{r[n]:.3f}" for n in names) +
                     f" | **{r['glyphguard']:.3f}** | {r['glyphguard_trust']} |")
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
    (HERE / "results" / f"RESULTS_{set_name}.md").write_text(md, encoding="utf-8")
    print("\n" + md)


if __name__ == "__main__":
    main(use_ocr="--ocr" in sys.argv, set_name=next((a for a in sys.argv[1:] if not a.startswith("--")),
                                                    "synthetic"))
