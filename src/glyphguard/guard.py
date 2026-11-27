"""The GlyphGuard agent: read a PDF page by page, decide whether each page's text can be trusted, and fix it
(repair, switch extractor, or OCR) until it can - or say plainly that it cannot."""
import re
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import lexicon
from .assess import LEVELS, Assessment, assess
from .engines import PageInfo, PyMuPDF, Tesseract, available_text_engines
from .repair import repair
from .scripts import SCRIPTS

# Tesseract OSD script names -> GlyphGuard script names
OSD_SCRIPTS = {"Latin": "Latin", "Cyrillic": "Cyrillic", "Greek": "Greek", "Arabic": "Arabic", "Hebrew": "Hebrew",
               "Devanagari": "Devanagari", "Bengali": "Bengali", "Gurmukhi": "Gurmukhi", "Gujarati": "Gujarati",
               "Oriya": "Oriya", "Tamil": "Tamil", "Telugu": "Telugu", "Kannada": "Kannada",
               "Malayalam": "Malayalam", "Sinhala": "Sinhala", "Thai": "Thai", "Lao": "Lao", "Khmer": "Khmer",
               "Myanmar": "Myanmar", "Han": "Han", "Japanese": "Kana", "Hangul": "Hangul", "Korean": "Hangul",
               "Ethiopic": "Ethiopic", "Georgian": "Georgian", "Armenian": "Armenian"}
SIMPLE_SCRIPTS = {"Latin", "Cyrillic", "Greek", "Armenian", "Georgian", "Hangul", "None"}
LANG_TO_OCR = {"hi": "hin", "mr": "mar", "ne": "nep", "bn": "ben", "pa": "pan", "gu": "guj", "or": "ori",
               "ta": "tam", "te": "tel", "kn": "kan", "ml": "mal", "si": "sin", "th": "tha", "lo": "lao",
               "km": "khm", "my": "mya", "ar": "ara", "ur": "urd", "fa": "fas", "he": "heb", "ja": "jpn",
               "zh": "chi_sim+chi_tra", "ko": "kor", "ru": "rus", "uk": "ukr", "el": "ell", "am": "amh",
               "ka": "kat", "hy": "hye", "vi": "vie", "en": "eng"}


@dataclass
class Attempt:
    engine: str
    trust: str
    score: float
    repairs: dict

    @property
    def rank(self):
        return (LEVELS.index(self.trust), self.score)


@dataclass
class PageResult:
    page: int                       # 1-based
    text: str
    trust: str
    engine: str
    script: str
    lang: str | None
    checks: str
    repairs: dict = field(default_factory=dict)
    issues: list = field(default_factory=list)
    attempts: list = field(default_factory=list)


@dataclass
class DocumentResult:
    path: str
    pages: list

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)

    @property
    def summary(self) -> dict:
        counts = {level: 0 for level in reversed(LEVELS)}
        for p in self.pages:
            counts[p.trust] += 1
        return counts

    @property
    def trust(self) -> str:
        """Worst page trust: the level an agent can rely on for the whole document."""
        return min((p.trust for p in self.pages), key=LEVELS.index) if self.pages else "none"

    def to_dict(self, include_text=True) -> dict:
        pages = []
        for p in self.pages:
            d = asdict(p)
            if not include_text:
                d.pop("text")
            pages.append(d)
        return {"path": self.path, "trust": self.trust, "summary": self.summary, "pages": pages}


class Reader:
    def __init__(self, engines=None, ocr: bool = True, lang: str | None = None, log=None):
        self.engines = engines or available_text_engines()
        self.tess = Tesseract()
        self.ocr = ocr and self.tess.available()
        self.lang = lang
        self.log = log or (lambda msg: None)
        self._cache: dict = {}

    def _pages(self, engine, path) -> list[str]:
        key = (engine.name, path)
        if key not in self._cache:
            try:
                self._cache[key] = engine.pages(path)
            except Exception as e:
                self.log(f"{engine.name} failed: {type(e).__name__}: {e}")
                self._cache[key] = []
        return self._cache[key]

    def _evaluate(self, text: str, info: PageInfo | None) -> tuple[str, Assessment, dict]:
        raw = assess(text, info, self.lang)
        fixed = repair(text, self.lang or raw.lang)
        after = assess(fixed.text, info, self.lang or raw.lang, lasting=raw.issues)
        if LEVELS.index(after.trust) < LEVELS.index(raw.trust) or (after.trust == raw.trust and
                                                                    after.score < raw.score):
            return text, raw, {}  # never return a "repair" that scores worse than the original
        return fixed.text, after, fixed.applied

    def read(self, path: str, pages: list[int] | None = None) -> DocumentResult:
        path = str(Path(path))
        infos = PyMuPDF.info(path)
        primary = self.engines[0]
        base = self._pages(primary, path)
        results = []
        for i, info in enumerate(infos):
            if pages and (i + 1) not in pages:
                continue
            best = None
            tried = []
            for engine in self.engines:
                texts = base if engine is primary else self._pages(engine, path)
                if i >= len(texts):
                    continue
                text, a, applied = self._evaluate(texts[i], info)
                att = Attempt(engine.name, a.trust, a.score, applied)
                tried.append(att)
                self.log(f"page {i + 1}: {engine.name} -> {a.trust} ({a.score:.3f})"
                         f"{' after ' + ', '.join(applied) if applied else ''}")
                if best is None or att.rank > best[0].rank:
                    best = (att, text, a)
                # Latin-family text: every engine agrees, stop at the first clean reading. Other scripts: engines
                # differ a lot, so compare them all and keep the best.
                if a.trust == "high" and a.script in SIMPLE_SCRIPTS:
                    break
            if self.ocr and (best is None or best[0].trust in ("none", "low")):
                ocr = self._ocr(path, i, info, best[2] if best else None)
                if ocr:
                    text, a, applied, label = ocr
                    att = Attempt(label, a.trust, a.score, applied)
                    tried.append(att)
                    self.log(f"page {i + 1}: {label} -> {a.trust} ({a.score:.3f})")
                    if best is None or att.rank > best[0].rank:
                        best = (att, text, a)
            att, text, a = best if best else (Attempt("none", "none", 0.0, {}), "", None)
            results.append(PageResult(
                page=i + 1, text=text, trust=att.trust, engine=att.engine,
                script=a.script if a else "None", lang=a.lang if a else None, checks=a.checks if a else "",
                repairs=att.repairs, issues=[asdict(x) for x in (a.issues if a else [])],
                attempts=[asdict(t) for t in tried]))
        return DocumentResult(path, results)

    # ---------------------------------------------------------------- OCR
    def _ocr(self, path, i, info, prior: Assessment | None):
        script = prior.script if prior and prior.letters >= 20 else self._detect_script(path, i)
        s = SCRIPTS.get(script or "", None)
        langs = LANG_TO_OCR.get(self.lang or "", "") or (s.ocr if s else "") or "eng"
        vertical = bool(prior and prior.metrics.get("cjk_short_line_share", 0) >= 0.3) or \
            bool(prior and prior.metrics.get("cjk_spaced_per_k", 0) >= 200)
        if vertical and s and s.ocr_vertical:
            langs = s.ocr_vertical
        try:
            text = self.tess.page(path, i, langs, vertical=vertical)
        except Exception as e:
            self.log(f"OCR failed: {e}")
            return None
        text, a, applied = self._evaluate(text, None)
        return text, a, applied, f"tesseract:{langs}{':vertical' if vertical else ''}"

    def _detect_script(self, path, i) -> str | None:
        """Tesseract orientation-and-script detection on the rendered page."""
        try:
            import pymupdf
            with pymupdf.open(path) as doc, tempfile.TemporaryDirectory() as tmp:
                img = Path(tmp) / "p.png"
                doc[i].get_pixmap(dpi=200).save(img)
                cmd = [self.tess.exe, str(img), "stdout", "--psm", "0"]
                if self.tess.tessdata:
                    cmd += ["--tessdata-dir", str(self.tess.tessdata)]
                out = subprocess.run(cmd, capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
            m = re.search(r"Script:\s*(\w+)", out)
            return OSD_SCRIPTS.get(m.group(1)) if m else None
        except Exception:
            return None


def read(path: str, lang: str | None = None, ocr: bool = True, pages=None, log=None) -> DocumentResult:
    """Read a PDF and say, page by page, how far its text can be trusted."""
    return Reader(ocr=ocr, lang=lang, log=log).read(path, pages)
