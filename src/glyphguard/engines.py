"""Text extraction engines, page by page. Every engine is optional: GlyphGuard uses whatever is installed."""
import os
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


class Tesseract(Engine):
    """OCR: renders a page and runs Tesseract with the script's own model. Used when the text layer is missing or
    untrustworthy. Models are looked up in GLYPHGUARD_TESSDATA, ./.tessdata, then Tesseract's own folder."""
    name = "tesseract"
    is_ocr = True
    DPI = 300

    def __init__(self):
        self.exe = (os.environ.get("GLYPHGUARD_TESSERACT") or shutil.which("tesseract")
                    or next((p for p in [r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                                         "/usr/bin/tesseract", "/opt/homebrew/bin/tesseract"] if Path(p).exists()),
                            None))
        tessdata = os.environ.get("GLYPHGUARD_TESSDATA") or (ROOT / ".tessdata")
        self.tessdata = Path(tessdata) if Path(tessdata).exists() else None

    def available(self):
        return bool(self.exe)

    def models(self) -> set[str]:
        folder = self.tessdata or (Path(self.exe).parent / "tessdata" if self.exe else None)
        return {p.stem for p in folder.glob("*.traineddata")} if folder and folder.exists() else set()

    def page(self, path: str, index: int, langs: str, vertical: bool = False) -> str:
        import pymupdf
        have = self.models()
        langs = "+".join(l for l in langs.split("+") if l in have) or "eng"
        with pymupdf.open(path) as doc, tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "page.png"
            doc[index].get_pixmap(dpi=self.DPI).save(img)
            cmd = [self.exe, str(img), "stdout", "-l", langs, "--psm", "5" if vertical else "3"]
            if self.tessdata:
                cmd += ["--tessdata-dir", str(self.tessdata)]
            r = subprocess.run(cmd, capture_output=True, timeout=300)
        return r.stdout.decode("utf-8", errors="replace")

    def pages(self, path):  # not used directly: OCR is chosen per page with a language
        raise NotImplementedError


TEXT_ENGINES = [PyMuPDF(), PDFMiner(), DoclingParse(), PyPDF()]


def available_text_engines() -> list[Engine]:
    return [e for e in TEXT_ENGINES if e.available()]
