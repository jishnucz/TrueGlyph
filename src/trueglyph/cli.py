"""Command line: trueglyph read FILE.pdf | trueglyph check [FILE|-]"""
import argparse
import json
import sys
from pathlib import Path

from . import __version__, lexicon
from .assess import assess
from .guard import Reader
from .languages import LANGUAGES
from .repair import repair

ICON = {"high": "OK  ", "medium": "WARN", "low": "BAD ", "none": "NONE"}


def _pages(spec):
    out = set()
    try:
        for part in spec.split(","):
            a, _, b = part.partition("-")
            first, last = int(a), int(b or a)
            if first < 1 or last < first:
                raise ValueError
            out.update(range(first, last + 1))
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{spec}' is not a page list like 1,3-5 (pages start at 1)") from None
    return sorted(out)


def cmd_read(args):
    log = (lambda m: print("  " + m, file=sys.stderr)) if args.verbose else None
    result = Reader(ocr=not args.no_ocr, lang=args.lang, log=log).read(args.pdf, args.pages)
    if args.json:
        print(json.dumps(result.to_dict(include_text=not args.no_text), ensure_ascii=False, indent=1))
        return
    if args.text:
        print(result.text)
        return
    print(f"{args.pdf}: document trust {result.trust.upper()}  "
          + "  ".join(f"{k}={v}" for k, v in result.summary.items() if v))
    for p in result.pages:
        extra = f"  repairs: {', '.join(f'{k}={v}' for k, v in p.repairs.items())}" if p.repairs else ""
        print(f"  page {p.page:3} {ICON[p.trust]} {p.trust:6} {p.script:10} via {p.engine}{extra}")
        for i in p.issues:
            print(f"           - {i['severity']}: {i['message']}")


def cmd_check(args):
    # read bytes and decode as UTF-8: on Windows sys.stdin would use the console code page
    if args.file in (None, "-"):
        raw = sys.stdin.buffer.read()
    else:
        try:
            raw = Path(args.file).read_bytes()
        except OSError as e:
            raise ValueError(f"Cannot read {args.file}: {e.strerror}.") from None
    text = raw.decode("utf-8-sig", errors="replace")
    a = assess(text, lang=args.lang)
    out = {"trust": a.trust, "script": a.script, "lang": a.lang, "checks": a.checks,
           "issues": [vars(i) for i in a.issues]}
    if args.repair:
        r = repair(text, args.lang)
        out["repairs"] = r.applied
        out["repaired_trust"] = assess(r.text, lang=args.lang, lasting=a.issues).trust
        out["text"] = r.text
    print(json.dumps(out, ensure_ascii=False, indent=1))


def cmd_demo(args):
    """Show the problem and the fix on a bundled 4-page PDF (Hindi, Urdu, Thai, vertical Japanese)."""
    from importlib.resources import files

    from .engines import PyMuPDF, PyPDF
    pdf = str(files("trueglyph") / "data" / "demo.pdf")
    plain_name, plain_engine = ("pypdf", PyPDF()) if PyPDF().available() else ("pymupdf", PyMuPDF())
    plain = plain_engine.pages(pdf)
    result = Reader(ocr=not args.no_ocr).read(pdf)
    names = ["Hindi", "Urdu", "Thai", "Japanese (vertical)"]
    short = lambda t: " ".join(t.split())[:72] or "(no text)"
    print("The same PDF in four scripts. Each example shows plain extraction followed by TrueGlyph.\n")
    for p, name in zip(result.pages, names):
        before = assess(plain[p.page - 1]).trust
        print(f"{name}")
        print(f"  {plain_name:9} [{ICON[before].strip():4}] {short(plain[p.page - 1]).replace(chr(0), chr(0x2400))}")
        print(f"  TrueGlyph [{ICON[p.trust].strip():4}] {short(p.text)}")
        fixes = ", ".join(k.replace("_", " ") for k in p.repairs)
        detail = f"via {p.engine}" + (f" | repairs: {fixes}" if fixes else "")
        print(f"                   {detail}\n")
    print("Try it on your own PDF: trueglyph read your.pdf")


def cmd_languages(args):
    print(f"{'Code':5} {'Language':18} {'Script':20} {'Word list':10} OCR model")
    for code, language in sorted(LANGUAGES.items()):
        word_list = "yes" if lexicon.supported(code) else "-"
        print(f"{code:5} {language.name:18} {language.script:20} {word_list:10} {language.ocr or '-'}")
    print("\nWord lists reflect this installation. OCR models require Tesseract and the corresponding model files.")


def cmd_mcp(args):
    from .mcp_server import main as serve

    serve()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="trueglyph", description="Check multilingual PDF text for extraction errors "
                                 "with per-page trust ratings, repairs and optional OCR.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="read a PDF page by page with a trust level per page")
    r.add_argument("pdf")
    r.add_argument("--lang", help="ISO 639-1 language hint, e.g. hi, ta, th, ar, ja")
    r.add_argument("--pages", type=_pages, help="e.g. 1,3-5")
    r.add_argument("--no-ocr", action="store_true", help="never run OCR")
    r.add_argument("--json", action="store_true", help="full machine-readable result")
    r.add_argument("--no-text", action="store_true", help="with --json: omit page text")
    r.add_argument("--text", action="store_true", help="print only the best text")
    r.add_argument("-v", "--verbose", action="store_true", help="show every decision")
    r.set_defaults(func=cmd_read)
    c = sub.add_parser("check", help="assess text extracted by any tool (file or stdin)")
    c.add_argument("file", nargs="?")
    c.add_argument("--lang")
    c.add_argument("--repair", action="store_true", help="also return repaired text")
    c.set_defaults(func=cmd_check)
    d = sub.add_parser("demo", help="see the problem and the fix on a bundled 4-script PDF (no files needed)")
    d.add_argument("--no-ocr", action="store_true")
    d.set_defaults(func=cmd_demo)
    langs = sub.add_parser("languages", help="list language hints, word-list coverage and OCR models")
    langs.set_defaults(func=cmd_languages)
    mcp = sub.add_parser("mcp", help="start the MCP server over stdio")
    mcp.set_defaults(func=cmd_mcp)
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        args.func(args)
    except (FileNotFoundError, ValueError) as e:  # bad input, explained by Reader; real bugs keep their traceback
        sys.exit(f"trueglyph: error: {e}")


if __name__ == "__main__":
    main()
