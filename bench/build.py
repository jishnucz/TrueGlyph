"""Build the synthetic benchmark: known text in many scripts -> PDF, so extraction can be scored exactly.

Reference texts: the Universal Declaration of Human Rights in many languages (Unicode UDHR project, as packaged
in NLTK data). Each text is rendered to PDF with Microsoft Edge (Chromium, the engine behind most HTML-to-PDF
tooling). The reference text is stored next to each PDF.

    python bench/build.py            # writes bench/data/synthetic/<id>.pdf and <id>.txt
"""
import html
import io
import json
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
UDHR_ZIP = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/udhr2.zip"
EDGE_PATHS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]

# id -> (UDHR file, font, direction, writing mode). Fonts are stock Windows fonts; Edge falls back if needed.
DOCS = {
    "eng": ("eng", "Arial", "ltr", "h"), "rus": ("rus", "Arial", "ltr", "h"), "vie": ("vie", "Arial", "ltr", "h"),
    "ell": ("ell_monotonic", "Arial", "ltr", "h"), "deu": ("deu", "Arial", "ltr", "h"),
    "hin": ("hin", "Nirmala UI", "ltr", "h"), "mar": ("mar", "Nirmala UI", "ltr", "h"),
    "nep": ("nep", "Nirmala UI", "ltr", "h"), "ben": ("ben", "Nirmala UI", "ltr", "h"),
    "pan": ("pan", "Nirmala UI", "ltr", "h"), "guj": ("guj", "Nirmala UI", "ltr", "h"),
    "tam": ("tam", "Nirmala UI", "ltr", "h"), "tel": ("tel", "Nirmala UI", "ltr", "h"),
    "kan": ("kan", "Nirmala UI", "ltr", "h"), "mal": ("mal", "Nirmala UI", "ltr", "h"),
    "tha": ("tha", "Leelawadee UI", "ltr", "h"), "lao": ("lao", "Leelawadee UI", "ltr", "h"),
    "khm": ("khm", "Leelawadee UI", "ltr", "h"), "mya": ("mya", "Myanmar Text", "ltr", "h"),
    "amh": ("amh", "Ebrima", "ltr", "h"), "kat": ("kat", "Sylfaen", "ltr", "h"), "hye": ("hye", "Sylfaen", "ltr", "h"),
    "arb": ("arb", "Arial", "rtl", "h"), "urd": ("urd", "Arial", "rtl", "h"), "pes": ("pes_1", "Arial", "rtl", "h"),
    "heb": ("heb", "Arial", "rtl", "h"),
    "jpn": ("jpn", "Yu Gothic", "ltr", "h"), "cmn_hans": ("cmn_hans", "Microsoft YaHei", "ltr", "h"),
    "kor": ("kor", "Malgun Gothic", "ltr", "h"),
    "jpn_vert": ("jpn", "Yu Gothic", "ltr", "v"), "cmn_hant_vert": ("cmn_hant", "Microsoft JhengHei", "ltr", "v"),
}


def udhr_texts() -> Path:
    root = DATA / "udhr2"
    if not root.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        print("downloading UDHR texts ...")
        raw = urllib.request.urlopen(urllib.request.Request(UDHR_ZIP, headers={"User-Agent": "glyphguard-bench"}),
                                     timeout=120).read()
        zipfile.ZipFile(io.BytesIO(raw)).extractall(DATA)
    return root


def reference(udhr_file: str) -> str:
    """~2,000 characters of body text, cut at paragraph boundaries, NFC-normalised."""
    t = unicodedata.normalize("NFC", (udhr_texts() / f"{udhr_file}.txt").read_text(encoding="utf-8")).strip()
    paras = [p.strip() for p in t.split("\n") if p.strip()][2:]  # drop the title lines
    out, n = [], 0
    for p in paras:
        if n > 1800:
            break
        out.append(p)
        n += len(p)
    return "\n".join(out)


def edge() -> str:
    for p in EDGE_PATHS:
        if Path(p).exists():
            return p
    sys.exit("Microsoft Edge not found; it is used to render the PDFs.")


def render(doc_id: str, text: str, font: str, direction: str, mode: str, out: Path):
    style = f"font-family:'{font}';font-size:15px;line-height:1.6;margin:40px;"
    if mode == "v":
        style += "writing-mode:vertical-rl;height:880px;"
    body = "".join(f"<p>{html.escape(p)}</p>" for p in text.split("\n"))
    page = (f"<!doctype html><html dir='{direction}'><head><meta charset='utf-8'><title>{doc_id}</title></head>"
            f"<body style=\"{style}\">{body}</body></html>")
    src = out / f"{doc_id}.html"
    src.write_text(page, encoding="utf-8")
    pdf = out / f"{doc_id}.pdf"
    subprocess.run([edge(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                    src.resolve().as_uri()], capture_output=True, timeout=180)
    src.unlink()
    if not pdf.exists():
        raise RuntimeError(f"Edge did not produce {pdf}")


def main():
    out = DATA / "synthetic"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    manifest = {}
    for doc_id, (udhr_file, font, direction, mode) in DOCS.items():
        try:
            text = reference(udhr_file)
        except FileNotFoundError:
            print(f"skip {doc_id}: no UDHR text {udhr_file}")
            continue
        (out / f"{doc_id}.txt").write_text(text, encoding="utf-8")
        render(doc_id, text, font, direction, mode, out)
        manifest[doc_id] = {"udhr": udhr_file, "font": font, "direction": direction, "vertical": mode == "v",
                            "chars": len(text)}
        print(f"built {doc_id:14} {len(text):5} chars")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
