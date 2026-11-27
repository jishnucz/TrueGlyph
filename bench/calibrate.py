"""Calibration evidence for the signal thresholds.

1. False alarms: every signal on CLEAN reference text in all UDHR languages (should stay near zero).
2. Detection: every signal on each engine's output for the synthetic set, next to the true damage (word F1).
"""
import json
import statistics
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import score  # noqa: E402

from glyphguard.signals import measure  # noqa: E402

HERE = Path(__file__).parent
KEYS = ["junk_per_k", "presentation_share", "orphan_mark_share", "doubled_sign_per_k", "vowel_clash_per_k",
        "prebase_misorder_per_k", "mixed_script_token_share", "cjk_short_line_share", "cjk_spaced_per_k",
        "wrap_breaks_per_k", "lexicon_validity", "split_word_rate"]


def clean_refs():
    vals = {k: [] for k in KEYS}
    worst = {k: (0, "") for k in KEYS}
    files = sorted((HERE / "data" / "udhr2").glob("*.txt"))
    for f in files:
        t = unicodedata.normalize("NFC", f.read_text(encoding="utf-8", errors="replace"))[:3000]
        m = measure(t).metrics
        for k in KEYS:
            if k in m:
                vals[k].append(m[k])
                if k != "lexicon_validity" and m[k] > worst[k][0]:
                    worst[k] = (m[k], f.stem)
    print(f"CLEAN reference texts: {len(files)} languages")
    for k in KEYS:
        v = sorted(vals[k])
        if not v:
            continue
        q = lambda p: v[min(len(v) - 1, int(p * len(v)))]
        extra = f"min={v[0]:.3f} p05={q(0.05):.3f}" if k == "lexicon_validity" else \
            f"p95={q(0.95):.3f} p99={q(0.99):.3f} max={worst[k][0]:.3f} ({worst[k][1]})"
        print(f"  {k:26} n={len(v):3} median={statistics.median(v):.3f} {extra}")


def engines():
    raw = HERE / "results" / "raw" / "synthetic"
    print("\nENGINE outputs on the synthetic set (true damage = word F1 against the reference):")
    print(f"  {'doc':14} {'engine':13} {'wordF1':>6} {'char':>5}  signals")
    for f in sorted(raw.glob("*.json")):
        doc, engine = f.stem.split("__")
        ref = (HERE / "data" / "synthetic" / f"{doc}.txt").read_text(encoding="utf-8")
        text = "\n".join(json.loads(f.read_text(encoding="utf-8")))
        sc = score(ref, text)
        m = measure(text).metrics
        sig = " ".join(f"{k.replace('_per_k', '/k').replace('_share', '%')}={m[k]:.3g}" for k in KEYS
                       if k in m and k != "lexicon_validity" and m[k] > 0)
        lv = f" lex={m['lexicon_validity']:.2f}" if "lexicon_validity" in m else ""
        print(f"  {doc:14} {engine:13} {sc['word_f1']:6.3f} {sc['char_sim']:5.3f} {sig}{lv}")


if __name__ == "__main__":
    clean_refs()
    engines()
