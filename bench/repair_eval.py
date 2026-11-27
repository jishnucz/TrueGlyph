"""How much do the repairs alone recover? Word F1 of each engine's output before and after glyphguard.repair."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import score  # noqa: E402

from glyphguard.repair import repair  # noqa: E402

HERE = Path(__file__).parent


def main():
    raw = HERE / "results" / "raw" / "synthetic"
    worse = 0
    print(f"{'doc':14} {'engine':13} {'raw':>7} {'fixed':>7} {'char raw':>8} {'char fix':>8}  repairs")
    for f in sorted(raw.glob("*.json")):
        doc, engine = f.stem.split("__")
        ref = (HERE / "data" / "synthetic" / f"{doc}.txt").read_text(encoding="utf-8")
        pages = json.loads(f.read_text(encoding="utf-8"))
        raw_text = "\n".join(pages)
        fixed = "\n".join(repair(p).text for p in pages)
        applied = {}
        for p in pages:
            for k, v in repair(p).applied.items():
                applied[k] = applied.get(k, 0) + v
        a, b = score(ref, raw_text), score(ref, fixed)
        flag = "  <-- WORSE" if b["main"] < a["main"] - 0.005 else ""
        worse += bool(flag)
        print(f"{doc:14} {engine:13} {a['main']:7.3f} {b['main']:7.3f} {a['char_sim']:8.3f} {b['char_sim']:8.3f}  "
              f"{', '.join(f'{k}={v}' for k, v in applied.items())}{flag}")
    print(f"\nrepairs made F1 worse in {worse} cases")


if __name__ == "__main__":
    main()
