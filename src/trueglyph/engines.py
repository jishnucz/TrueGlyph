"""Text extraction engines, page by page. Every engine is optional: TrueGlyph uses whatever is installed."""
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class PageInfo:
    images: int        # raster images drawn on the page
    drawings: int      # vector paths (text converted to outlines shows up here)
    width: float
    height: float


def _quiet_pdfminer():
    import logging
    logging.getLogger("pdfminer").setLevel(logging.ERROR)


class Engine:
    name = ""
    is_ocr = False

    def available(self) -> bool:
        raise NotImplementedError

    def pages(self, path: str) -> list[str]:
        raise NotImplementedError

    def page(self, path: str, index: int) -> str:
        """One page (0-based). Engines that are slow on a whole document override this."""
        return self.pages(path)[index]


class PyMuPDF(Engine):
    name = "pymupdf"

    def available(self):
        try:
            import pymupdf  # noqa: F401
            return True
        except ImportError:
            return False

    def pages(self, path):
        import pymupdf
        with pymupdf.open(path) as doc:
            return [p.get_text() for p in doc]

    @staticmethod
    def info(path) -> list[PageInfo]:
        import pymupdf
        out = []
        with pymupdf.open(path) as doc:
            for p in doc:
                try:
                    drawings = len(p.get_drawings())
                except Exception:
                    drawings = 0
                out.append(PageInfo(len(p.get_images(full=True)), drawings, p.rect.width, p.rect.height))
        return out


class PyPDF(Engine):
    name = "pypdf"

    def available(self):
        try:
            import pypdf  # noqa: F401
            return True
        except ImportError:
            return False

    def pages(self, path):
        import pypdf
        return [p.extract_text() or "" for p in pypdf.PdfReader(path).pages]

    def page(self, path, index):
        import pypdf
        return pypdf.PdfReader(path).pages[index].extract_text() or ""


class PDFMiner(Engine):
    name = "pdfminer"

    def available(self):
        try:
            import pdfminer  # noqa: F401
            return True
        except ImportError:
            return False

    def pages(self, path):
        _quiet_pdfminer()
        from pdfminer.high_level import extract_pages
        from pdfminer.layout import LTTextContainer
        return ["".join(el.get_text() for el in page if isinstance(el, LTTextContainer))
                for page in extract_pages(path)]

    def page(self, path, index):
        _quiet_pdfminer()
        from pdfminer.high_level import extract_pages
        from pdfminer.layout import LTTextContainer
        return "".join(el.get_text() for page in extract_pages(path, page_numbers=[index])
                       for el in page if isinstance(el, LTTextContainer))


class DoclingParse(Engine):
    name = "docling-parse"

    def available(self):
        try:
            import docling_parse  # noqa: F401
            return True
        except ImportError:
            return False

    def pages(self, path):
        from docling_core.types.doc.page import TextCellUnit
        from docling_parse.pdf_parser import DoclingPdfParser
        doc = DoclingPdfParser(loglevel="fatal").load(path_or_stream=str(path))
        return ["\n".join(c.text for c in page.iterate_cells(unit_type=TextCellUnit.LINE))
                for _, page in doc.iterate_pages()]

    def page(self, path, index):
        from docling_core.types.doc.page import TextCellUnit
        from docling_parse.pdf_parser import DoclingPdfParser
        doc = DoclingPdfParser(loglevel="fatal").load(path_or_stream=str(path))
        return "\n".join(c.text for c in doc.get_page(index + 1).iterate_cells(unit_type=TextCellUnit.LINE))


class Tesseract(Engine):
    """OCR: renders a page and runs Tesseract with the script's own model. Used when the text layer is missing or
    untrustworthy. Models are looked up in TRUEGLYPH_TESSDATA, ./.tessdata, the source checkout's .tessdata, then
    Tesseract's own folder."""
    name = "tesseract"
    is_ocr = True
    DPI = 300

    def __init__(self):
        self.exe = (os.environ.get("TRUEGLYPH_TESSERACT") or shutil.which("tesseract")
                    or next((p for p in [r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                                         "/usr/bin/tesseract", "/opt/homebrew/bin/tesseract"] if Path(p).exists()),
                            None))
        # ./.tessdata in the working directory, or the source checkout's (ROOT is site-packages' parent when installed)
        tessdata = os.environ.get("TRUEGLYPH_TESSDATA") or next(
            (p for p in (Path.cwd() / ".tessdata", ROOT / ".tessdata") if p.exists()), None)
        self.tessdata = Path(tessdata) if tessdata and Path(tessdata).exists() else None

    def available(self):
        return bool(self.exe)

    def _installed(self) -> tuple[set[str], Path | None]:
        """Models Tesseract already has, and their folder: the configured folder, else ask Tesseract (Linux/macOS
        packages install them under /usr/share/tesseract-ocr/... which is not next to the executable)."""
        if self.tessdata:
            return {p.stem for p in Path(self.tessdata).glob("*.traineddata")}, Path(self.tessdata)
        if not hasattr(self, "_system"):
            self._system = (set(), None)
            try:
                out = subprocess.run([self.exe, "--list-langs"], capture_output=True, timeout=60)
                lines = out.stdout.decode("utf-8", "replace").splitlines()
                folder = re.search(r'"(.+)"', lines[0]) if lines else None
                self._system = ({l.strip() for l in lines[1:] if l.strip() and " " not in l.strip()},
                                Path(folder.group(1)) if folder else None)
            except Exception:
                pass
        return self._system

    def models(self) -> set[str]:
        """Models usable without downloading: installed ones plus those downloaded before."""
        return self._installed()[0] | {p.stem for p in MODEL_CACHE.glob("*.traineddata")}

    def _resolve(self, langs: str) -> tuple[str, Path | None]:
        """The models to run and the folder that holds all of them. A model Tesseract lacks is downloaded once
        into the cache (TrueGlyph's checks chose it: the page's script, a confident script detection, or the
        caller's language); without it the page would be read with a model for another script."""
        wanted = [l for l in langs.split("+") if l]
        installed, folder = self._installed()
        if all(l in installed for l in wanted):
            return "+".join(wanted), (Path(self.tessdata) if self.tessdata else None)
        ok = [l for l in wanted if _cached_model(l, folder if l in installed else None)]
        return ("+".join(ok), MODEL_CACHE) if ok else ("eng", Path(self.tessdata) if self.tessdata else None)

    def page(self, path: str, index: int, langs: str, vertical: bool = False, dpi: int | None = None,
             clip: tuple | None = None, psm: str | None = None) -> tuple[str, float]:
        """OCR one page (or a clip of it, as fractions x0,y0,x1,y1). Returns (text, mean word confidence 0-100).
        psm: Tesseract page segmentation mode (default 3, automatic; 5 for vertical text)."""
        return tsv_text(self.tsv(path, index, langs, vertical, dpi, clip, psm))

    def tsv(self, path, index, langs, vertical=False, dpi=None, clip=None, psm=None) -> str:
        """Tesseract's raw TSV output (word boxes and confidences) for one page or clip."""
        import pymupdf
        langs, folder = self._resolve(langs)
        with pymupdf.open(path) as doc, tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "page.png"
            page = doc[index]
            rect = None
            if clip:
                r = page.rect
                rect = pymupdf.Rect(r.x0 + clip[0] * r.width, r.y0 + clip[1] * r.height,
                                    r.x0 + clip[2] * r.width, r.y0 + clip[3] * r.height)
            page.get_pixmap(dpi=dpi or self.DPI, clip=rect).save(img)
            cmd = [self.exe, str(img), "stdout", "-l", langs, "--psm", psm or ("5" if vertical else "3"),
                   "-c", "tessedit_create_tsv=1"]
            if folder:
                cmd += ["--tessdata-dir", str(folder)]
            return subprocess.run(cmd, capture_output=True, timeout=300).stdout.decode("utf-8", errors="replace")


MODEL_CACHE = Path(os.environ.get("TRUEGLYPH_CACHE") or Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
                   / "trueglyph") / "tessdata"
MODEL_URL = "https://github.com/tesseract-ocr/tessdata_best/raw/main/{}.traineddata"


def _cached_model(name: str, installed_in: Path | None = None) -> bool:
    """Make sure MODEL_CACHE holds the model: copied from where Tesseract has it, else downloaded (unless
    TRUEGLYPH_NO_DOWNLOAD is set). Returns whether it is there."""
    target = MODEL_CACHE / f"{name}.traineddata"
    if target.exists():
        return True
    if not re.fullmatch(r"[a-z]{3}(_[a-z]+)*", name):  # only real model names reach the URL or the file system
        return False
    MODEL_CACHE.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    try:
        if installed_in and (installed_in / target.name).exists():
            shutil.copyfile(installed_in / target.name, part)
        elif os.environ.get("TRUEGLYPH_NO_DOWNLOAD"):
            return False
        else:
            import sys
            import urllib.request
            print(f"trueglyph: downloading the Tesseract model '{name}' (once) into {MODEL_CACHE}", file=sys.stderr)
            with urllib.request.urlopen(MODEL_URL.format(name), timeout=300) as r:
                part.write_bytes(r.read())
        if part.stat().st_size < 100_000:  # an error page, not a model
            part.unlink()
            return False
        part.replace(target)
        return True
    except Exception as e:
        import sys
        print(f"trueglyph: could not get the Tesseract model '{name}': {e}", file=sys.stderr)
        part.unlink(missing_ok=True)
        return False


def _unspaced(ch: str) -> bool:
    from .scripts import SCRIPTS, script_of
    s = SCRIPTS.get(script_of(ch) or "")
    return bool(s) and not s.spaced


def tsv_text(tsv: str) -> tuple[str, float]:
    """Rebuild text from Tesseract TSV (lines and paragraphs kept) and the length-weighted mean word confidence.
    In scripts written without spaces (Thai, Khmer, Burmese, CJK) Tesseract's 'words' are clusters: they are joined
    unless the gap between them is wide (measured on a Thai scan: <= 13 px inside words, >= 34 px between phrases,
    line height 63 px)."""
    lines, cur, total, weight = [], None, 0.0, 0
    line_h, right = 0, 0
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) < 12:
            continue
        if f[0] == "4":
            line_h = int(f[9])
        if f[0] != "5" or not f[11].strip():
            continue
        key = (f[2], f[3], f[4])  # block, paragraph, line
        left = int(f[6])
        if key != cur:
            if cur and key[:2] != cur[:2]:
                lines.append("")
            lines.append(f[11])
            cur = key
        else:
            tight = left - right < 0.3 * line_h
            lines[-1] += ("" if tight and _unspaced(lines[-1][-1]) and _unspaced(f[11][0]) else " ") + f[11]
        right = left + int(f[8])
        conf = float(f[10])
        if conf >= 0:
            total += conf * len(f[11])
            weight += len(f[11])
    return "\n".join(lines), (total / weight if weight else 0.0)

    def pages(self, path):  # not used directly: OCR is chosen per page with a language
        raise NotImplementedError


TEXT_ENGINES = [PyMuPDF(), PDFMiner(), DoclingParse(), PyPDF()]


def available_text_engines() -> list[Engine]:
    return [e for e in TEXT_ENGINES if e.available()]
