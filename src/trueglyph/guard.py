"""The TrueGlyph agent: read a PDF page by page, decide whether each page's text can be trusted, and fix it
(repair, switch extractor, or OCR) until it can - or say plainly that it cannot."""
import os
import re
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path


from .assess import LEVELS, Assessment, Issue, assess
from .engines import PageInfo, PyMuPDF, Tesseract, available_text_engines
from .repair import repair
from .scripts import SCRIPTS

# Tesseract OSD script names -> TrueGlyph script names
OSD_SCRIPTS = {"Latin": "Latin", "Cyrillic": "Cyrillic", "Greek": "Greek", "Arabic": "Arabic", "Hebrew": "Hebrew",
               "Devanagari": "Devanagari", "Bengali": "Bengali", "Gurmukhi": "Gurmukhi", "Gujarati": "Gujarati",
               "Oriya": "Oriya", "Tamil": "Tamil", "Telugu": "Telugu", "Kannada": "Kannada",
               "Malayalam": "Malayalam", "Sinhala": "Sinhala", "Thai": "Thai", "Lao": "Lao", "Khmer": "Khmer",
               "Myanmar": "Myanmar", "Han": "Han", "Japanese": "Kana", "Hangul": "Hangul", "Korean": "Hangul",
               "Ethiopic": "Ethiopic", "Georgian": "Georgian", "Armenian": "Armenian"}
# a text layer with these problems may not even be in the right script (legacy fonts map glyphs to Latin codes)
GARBLE = {"lost_glyphs", "few_known_words", "mixed_script_garble", "vowel_clash", "symbol_garble"}
# Measured on real scans: right models scored 0.48-0.95, wrong ones at most 0.34; above this the contest stops
CONTEST_SURE = 0.5
CONTEST_ACCEPT = 0.35  # quality-weighted OCR score a detected script must reach to skip the contest
SHREDDED = 0.5  # share of fragment lines above which a page is re-read as one block
OSD_TRUSTED = 5.0  # below this Tesseract's script detection is a guess (measured: Sinhala detected as Arabic, 2.4)
SIMPLE_SCRIPTS = {"Latin", "Cyrillic", "Greek", "Armenian", "Georgian", "Hangul", "None"}
LANG_TO_OCR = {"hi": "hin", "mr": "mar", "ne": "nep", "bn": "ben", "pa": "pan", "gu": "guj", "or": "ori",
               "ta": "tam", "te": "tel", "kn": "kan", "ml": "mal", "si": "sin", "th": "tha", "lo": "lao",
               "km": "khm", "my": "mya", "ar": "ara", "ur": "urd", "fa": "fas", "he": "heb", "ja": "jpn",
               "zh": "chi_sim+chi_tra", "ko": "kor", "ru": "rus", "uk": "ukr", "el": "ell", "am": "amh",
               "ka": "kat", "hy": "hye", "vi": "vie", "en": "eng", "de": "deu", "fr": "fra", "es": "spa",
               "pt": "por", "it": "ita", "nl": "nld", "pl": "pol", "tr": "tur", "id": "ind", "sw": "swa"}


@dataclass
class Attempt:
    engine: str
    trust: str
    score: float
    repairs: dict
    stale_issues: list = field(default_factory=list)  # unrepairable-looking issues that vanished after repair

    @property
    def rank(self):
        # At equal USABLE trust prefer the PDF's own text (exact characters) over OCR (recognised characters).
        # Between unusable readings (low/none) only the score counts: a garbled text layer must not beat OCR.
        usable = self.trust in ("high", "medium")
        return (LEVELS.index(self.trust), usable and not self.engine.startswith("tesseract"), not self.stale_issues,
                self.score)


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

    def _page(self, engine, path, i) -> str | None:
        """Page i from one engine: from a whole-document read if one exists, otherwise just that page (a slow engine
        parsing a whole paper to re-read one page took 12 s)."""
        full = self._cache.get((engine.name, path))
        if full is not None:
            return full[i] if i < len(full) else None
        key = (engine.name, path, i)
        if key not in self._cache:
            try:
                self._cache[key] = engine.page(path, i)
            except Exception as e:
                self.log(f"{engine.name} failed on page {i + 1}: {type(e).__name__}: {e}")
                self._cache[key] = None
        return self._cache[key]

    def _evaluate(self, text: str, info: PageInfo | None, ocr_conf: float | None = None
                  ) -> tuple[str, Assessment, dict]:
        raw = assess(text, info, self.lang, ocr_confidence=ocr_conf)
        fixed = repair(text, self.lang or raw.lang)
        after = assess(fixed.text, info, self.lang or raw.lang, lasting=raw.issues, ocr_confidence=ocr_conf)
        if LEVELS.index(after.trust) < LEVELS.index(raw.trust) or (after.trust == raw.trust and
                                                                    after.score < raw.score):
            return text, raw, {}  # never return a "repair" that scores worse than the original
        # Issues no repair really fixes (few known words, vowel clashes, garble) that vanished after repair: the trust
        # follows the repaired text, but between equally trusted readings the one that never had them is safer
        # (measured: Tamil, pdfminer's repaired text looked as good as PyMuPDF's but scored 0.75 vs 0.97).
        after.metrics["stale_issues"] = sorted({i.code for i in raw.issues if not i.repairable}
                                               - {i.code for i in after.issues})
        return fixed.text, after, fixed.applied

    def read(self, path: str, pages: list[int] | None = None) -> DocumentResult:
        path = str(Path(path))
        _check_pdf(path)
        infos = PyMuPDF.info(path)
        if pages is not None:
            bad = [p for p in pages if not 1 <= p <= len(infos)]
            if bad or not pages:
                raise ValueError(f"{path} has {len(infos)} page(s); "
                                 f"{f'there is no page {bad[0]}' if bad else 'no page was selected'}.")
        primary = self.engines[0]
        base = self._pages(primary, path)
        # pass 1: every page through the text-layer engines (fast)
        work = {}
        for i, info in enumerate(infos):
            if pages and (i + 1) not in pages:
                continue
            work[i] = self._read_text_layer(path, i, info, base, primary)
        # pass 2: OCR the pages that need it. One page settles the OCR model for the document (script check or
        # contest, at most once) - a middle one, since covers are often pictures; the rest run in parallel.
        # Also OCR (a) a page with an image under a short text layer - a scanned body below a typed header (measured:
        # Bengali, 40 letters of English title over a scanned page) - and (b) every page when the text layer is
        # broken on at least half of them: the same font is then broken where no signal fired (measured: Kannada).
        textful = [i for i, (b, _) in work.items() if _letters(b) >= 20]
        doubt = len(textful) >= 3 and 2 * sum(work[i][0][0].trust in ("none", "low") for i in textful) >= len(textful)
        need = [i for i, (b, _) in work.items() if self.ocr and (
            b is None or b[0].trust in ("none", "low") or doubt or (infos[i].images and _letters(b) < 200))]
        if need:
            first = need[len(need) // 2]
            self._ocr_into(work, path, first, infos, doubt)
            rest = [i for i in need if i != first]
            if rest:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=max(1, min(4, (os.cpu_count() or 2) // 2))) as pool:
                    list(pool.map(lambda i: self._ocr_into(work, path, i, infos, doubt), rest))
        results = []
        for i, (best, tried) in work.items():
            att, text, a = best if best else (Attempt("none", "none", 0.0, {}), "", None)
            results.append(PageResult(
                page=i + 1, text=text, trust=att.trust, engine=att.engine,
                script=a.script if a else "None", lang=a.lang if a else None, checks=a.checks if a else "",
                repairs=att.repairs, issues=[asdict(x) for x in (a.issues if a else [])],
                attempts=[asdict(t) for t in tried]))
        return DocumentResult(path, results)

    def _ocr_into(self, work, path, i, infos, doubt=False):
        best, tried = work[i]
        ocr = self._ocr(path, i, infos[i], best[2] if best else None)
        if ocr:
            text, a, applied, label = ocr
            att = Attempt(label, a.trust, a.score, applied, a.metrics.get("stale_issues", []))
            tried.append(att)
            self.log(f"page {i + 1}: {label} -> {a.trust} ({a.score:.3f})")
            usable = att.trust in ("high", "medium")
            if best is None or att.rank > best[0].rank                     or (usable and a.letters >= 3 * _letters(best) + 100)                     or (doubt and LEVELS.index(att.trust) >= LEVELS.index(best[0].trust)):  # layer's score means little here
                work[i] = ((att, text, a), tried)

    def _read_text_layer(self, path, i, info, base, primary):
        """Best reading of page i from the PDF's own text layer, trying the engines in turn."""
        best, tried = None, []
        # how much text does any engine see on this page? An engine that returns (almost) nothing while
        # another one finds text has failed - it must not pass for a blank page.
        def seen():  # only asked when an engine returns almost nothing: running every engine costs seconds
            return max((sum(c.isalpha() for c in t) for t in (page(e) for e in self.engines) if t), default=0)

        def page(e):
            return (base[i] if i < len(base) else None) if e is primary else self._page(e, path, i)
        for engine in self.engines:
            raw = page(engine)
            if raw is None:
                continue
            text, a, applied = self._evaluate(raw, info)
            if a.letters < 20 and (found := seen()) >= 50:
                a.trust, a.score = "none", 0.0
                a.issues.append(Issue("engine_returned_nothing", "severe", a.letters,
                                      f"This extractor returned almost no text where another found {found} "
                                      "letters.", False))
            att = Attempt(engine.name, a.trust, a.score, applied, a.metrics.get("stale_issues", []))
            tried.append(att)
            self.log(f"page {i + 1}: {engine.name} -> {a.trust} ({a.score:.3f})"
                     f"{' after ' + ', '.join(applied) if applied else ''}")
            if best is None or att.rank > best[0].rank:
                best = (att, text, a)
            # Latin-family text: every engine agrees, stop at the first clean reading. Other scripts: engines
            # differ a lot, so compare them all and keep the best.
            if a.trust == "high" and a.script in SIMPLE_SCRIPTS:
                break
        return best, tried

    # ---------------------------------------------------------------- OCR
    def _ocr(self, path, i, info, prior: Assessment | None):
        vertical = bool(prior and (prior.metrics.get("cjk_short_line_share", 0) >= 0.3 or
                                   prior.metrics.get("cjk_spaced_per_k", 0) >= 200))
        langs = self._ocr_models(path, i, prior)
        s = next((x for x in SCRIPTS.values() if x.ocr and x.ocr == langs), None)
        if vertical and s and s.ocr_vertical:
            langs = s.ocr_vertical
        try:
            text, conf = self._tesseract(path, i, langs, vertical=vertical)
        except Exception as e:
            self.log(f"OCR failed: {e}")
            return None
        text, a, applied = self._evaluate(text, None, conf)
        return text, a, applied, f"tesseract:{langs}{':vertical' if vertical else ''}"

    def _ocr_models(self, path, i, prior: Assessment | None) -> str:
        """Which Tesseract models to use. Order: the caller's language hint; the script of the page's own (damaged)
        text; Tesseract's script detection when it is confident; otherwise a contest - OCR a strip of the page
        with every installed script model and keep the one Tesseract is most confident in. The result is reused
        for the rest of the document."""
        if self.lang and self.lang in LANG_TO_OCR:
            return LANG_TO_OCR[self.lang]
        doc_key = ("ocr_models", path)
        # The page's own (damaged) text shows its script - unless it is a Latin-looking layer that is fine: then it
        # may be a typed title over a scan in another script (measured: English title over a Bengali page).
        if prior and prior.letters >= 20 and self._script_believable(prior) and                 (prior.trust in ("low", "none") or prior.script not in SIMPLE_SCRIPTS):
            models = SCRIPTS[prior.script].ocr
            self._cache.setdefault(doc_key, models)  # pages without a usable layer then follow the document
            return models
        if doc_key in self._cache:
            return self._cache[doc_key]
        script, conf = self._detect_script(path, i)
        models = None
        detected = script and conf >= OSD_TRUSTED and SCRIPTS.get(script) and SCRIPTS[script].ocr
        if detected:
            # Detection can be confidently wrong (a Burmese page came back 'Arabic'): check what the model reads.
            first = SCRIPTS[script].ocr.split("+")[0]
            check = self._crop_score(path, i, first)
            self.log(f"page {i + 1}: script detection says {script} ({conf:.1f}); {first} reads it at {check:.3f}")
            if check >= CONTEST_ACCEPT:
                models = SCRIPTS[script].ocr
        if models is None:
            self.log(f"page {i + 1}: script unclear ({script}, {conf:.1f}); trying every installed model")
            models, top = self._model_contest(path, i, script)
            if top < CONTEST_ACCEPT and detected:
                # no model reads the page well (an Urdu Nastaliq scan): a noisy winner in another script is worse
                # than the confident detection
                self.log(f"page {i + 1}: no model reads it well ({top:.3f}); keeping the detected script {script}")
                models = SCRIPTS[script].ocr
        if models == SCRIPTS["Latin"].ocr:
            models = self._latin_language(path, i)
        self._cache[doc_key] = models
        return models

    @staticmethod
    def _script_believable(prior: Assessment) -> bool:
        """A damaged non-Latin text layer still shows the page's script (Kannada with mapping errors is Kannada).
        A Latin-looking layer with garble is often a legacy font that stores other scripts as Latin codes
        (Burmese, Khmer, Georgian, Amharic), so its 'script' says nothing."""
        s = SCRIPTS.get(prior.script)
        if not s or not s.ocr:
            return False
        codes = {i.code for i in prior.issues}
        if codes & {"mixed_script_garble", "symbol_garble"}:
            return False
        return prior.script not in ("Latin", "Other") or not (codes & GARBLE)

    def _tesseract(self, path, i, langs, vertical=False, dpi=None, clip=None) -> tuple[str, float]:
        """Tesseract with automatic layout; if that shreds the page into fragments (measured: Burmese, whose
        stacked glyphs break layout analysis - 56-80% of lines with <= 3 letters, every other real document <= 30%
        on average), read it again as one block of text and keep the better reading."""
        text, conf = self.tess.page(path, i, langs, vertical=vertical, dpi=dpi, clip=clip)
        if vertical or _shredded(text) < SHREDDED:
            return text, conf
        text2, conf2 = self.tess.page(path, i, langs, dpi=dpi, clip=clip, psm="6")
        if conf2 * assess(text2, ocr_confidence=conf2).score > conf * assess(text, ocr_confidence=conf).score:
            self.log(f"page {i + 1}: layout analysis shredded the page; read as one block instead")
            return text2, conf2
        return text, conf

    def _crop_score(self, path, i, model) -> float:
        try:
            text, conf = self._tesseract(path, i, model, dpi=150, clip=(0.0, 0.15, 1.0, 0.55))
        except Exception:
            return 0.0
        letters = sum(c.isalpha() for c in text)
        return conf / 100 * assess(text, ocr_confidence=conf).score if letters >= 20 else 0.0

    def _latin_language(self, path, i) -> str:
        """The English model drops diacritics (Vietnamese 'Điều' came out 'Diéu'). Compare it with the other
        installed Latin-script language models on a strip of the page; switch only on a clear win."""
        have, base = self.tess.models(), SCRIPTS["Latin"].ocr
        best, top = base, self._crop_score(path, i, base)
        for lang in SCRIPTS["Latin"].languages:
            m = LANG_TO_OCR.get(lang)
            if m and m != base and m in have:
                score = self._crop_score(path, i, m)
                self.log(f"    {m:8} quality-weighted OCR score {score:.3f} (English: {top:.3f})")
                if score > top + 0.05:
                    best, top = m, score
        return best

    def _model_contest(self, path, i, guess: str | None = None) -> tuple[str, float]:
        """OCR a strip of the page with each installed script model. Raw OCR confidence alone is biased (the Thai
        model is confident on scripts it does not know), so each candidate is scored by confidence x TrueGlyph's
        own quality score of what it read. The guessed script goes first, and a clear winner ends the contest."""
        have = self.tess.models()
        best = ("eng", -1.0)
        for s in sorted(SCRIPTS.values(), key=lambda s: s.name != guess):
            # every model of the script: 'ara' cannot read an Urdu Nastaliq scan that 'urd' can
            for model in [m for m in (s.ocr or "").split("+") if m in have]:
                score = self._crop_score(path, i, model)
                self.log(f"    {model:8} quality-weighted OCR score {score:.3f}")
                if score > best[1]:
                    best = (s.ocr, score)
                if score >= CONTEST_SURE:
                    return best
        return best

    def _detect_script(self, path, i) -> tuple[str | None, float]:
        """Tesseract orientation-and-script detection on the rendered page: (script, confidence)."""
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
            c = re.search(r"Script confidence:\s*([\d.]+)", out)
            return (OSD_SCRIPTS.get(m.group(1)) if m else None), (float(c.group(1)) if c else 0.0)
        except Exception:
            return None, 0.0


def _check_pdf(path: str):
    """Fail early with a message a person or an agent can act on, instead of a library traceback."""
    if not Path(path).is_file():
        raise FileNotFoundError(f"No such file: {path}")
    import pymupdf
    try:
        doc = pymupdf.open(path)
    except Exception:
        raise ValueError(f"{path} is not a readable PDF (empty or damaged).") from None
    with doc:
        if doc.needs_pass:
            raise ValueError(f"{path} is password-protected; remove the password first.")


def _letters(best) -> int:
    return best[2].letters if best and best[2] else 0


def _shredded(text: str) -> float:
    """Share of a page's lines with at most 3 letters (pages with fewer than 5 lines: 0)."""
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) < 5:
        return 0.0
    return sum(1 for l in lines if sum(c.isalpha() for c in l) <= 3) / len(lines)


def read(path: str, lang: str | None = None, ocr: bool = True, pages=None, log=None) -> DocumentResult:
    """Read a PDF and say, page by page, how far its text can be trusted."""
    return Reader(ocr=ocr, lang=lang, log=log).read(path, pages)
