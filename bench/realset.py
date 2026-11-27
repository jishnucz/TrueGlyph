"""Real-world set: the Universal Declaration of Human Rights as published by the UN Human Rights Office (OHCHR),
one PDF per language, produced over many years with many tools (some are scans, some have broken fonts).

Ground truth is the same declaration from the Unicode UDHR corpus. Translations can differ slightly in wording
or version, and the PDFs carry headers and page numbers, so even a perfect reading scores below 1.0; compare
readers with each other, not with 1.0. Each document's ceiling is visible in the English/German/Russian rows.

    python bench/realset.py        # writes bench/data/real/<id>.pdf and <id>.txt
"""
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build import udhr_texts  # noqa: E402

HERE = Path(__file__).parent
BASE = "https://www.ohchr.org/sites/default/files/UDHR/Documents/UDHR_Translations/{}.pdf"
# OHCHR code -> Unicode UDHR file (None: no reference available, reported but not scored)
DOCS = {"eng": "eng", "ger": "deu", "frn": "fra", "spn": "spa", "rus": "rus", "grk": "ell_monotonic",
        "vie": "vie", "geo": "kat", "arm": "hye", "amh": "amh", "hnd": "hin", "mrt": "mar", "nep": "nep",
        "bng": "ben", "pnj1": "pan", "gjr": "guj", "tam": "tam", "tcv": None, "tcw": None, "kjv": "kan",
        "mjs": "mal", "snh": None, "thj": "tha", "nol": "lao", "khm": "khm", "bms": "mya", "urd": "urd",
        "prs": "pes_1", "hbr": "heb", "arz": "arb", "chn": "cmn_hans", "jpn": "jpn", "kkn": "kor"}
EXTRA = {"jp_diet_vertical": "https://github.com/user-attachments/files/33190688/b200020.pdf"}  # docling#4672


def fetch(url: str, dest: Path):
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    try:
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 glyphguard"}),
                                      timeout=120).read()
    except Exception as e:
        print("  failed", url, e)
        return False
    if not data.startswith(b"%PDF"):
        print("  not a PDF", url)
        return False
    dest.write_bytes(data)
    time.sleep(1)
    return True


def main():
    out = HERE / "data" / "real"
    out.mkdir(parents=True, exist_ok=True)
    root = udhr_texts()
    for code, ref in DOCS.items():
        pdf = out / f"ohchr_{code}.pdf"
        if not fetch(BASE.format(code), pdf):
            continue
        if ref:
            text = unicodedata.normalize("NFC", (root / f"{ref}.txt").read_text(encoding="utf-8"))
            (out / f"ohchr_{code}.txt").write_text(text, encoding="utf-8")
        print("got", pdf.name, "(scored)" if ref else "(no reference)")
    for name, url in EXTRA.items():
        if fetch(url, out / f"{name}.pdf"):
            print("got", name)


if __name__ == "__main__":
    main()
