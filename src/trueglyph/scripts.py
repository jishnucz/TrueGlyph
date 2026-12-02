"""Unicode script identification and the per-script facts the checks and repairs rely on."""
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

from .languages import of_script

# Unicode character-name prefixes -> script. Order matters only for multi-word prefixes listed first.
_PREFIXES = [
    ("CJK UNIFIED IDEOGRAPH", "Han"), ("CJK COMPATIBILITY IDEOGRAPH", "Han"), ("HIRAGANA", "Kana"),
    ("KATAKANA", "Kana"), ("HANGUL", "Hangul"), ("DEVANAGARI", "Devanagari"), ("BENGALI", "Bengali"),
    ("GURMUKHI", "Gurmukhi"), ("GUJARATI", "Gujarati"), ("ORIYA", "Oriya"), ("TAMIL", "Tamil"),
    ("TELUGU", "Telugu"), ("KANNADA", "Kannada"), ("MALAYALAM", "Malayalam"), ("SINHALA", "Sinhala"),
    ("THAI", "Thai"), ("LAO", "Lao"), ("KHMER", "Khmer"), ("MYANMAR", "Myanmar"), ("TIBETAN", "Tibetan"),
    ("ARABIC", "Arabic"), ("HEBREW", "Hebrew"), ("SYRIAC", "Syriac"), ("THAANA", "Thaana"),
    ("ETHIOPIC", "Ethiopic"), ("GEORGIAN", "Georgian"), ("ARMENIAN", "Armenian"), ("GREEK", "Greek"),
    ("CYRILLIC", "Cyrillic"), ("LATIN", "Latin"), ("FULLWIDTH LATIN", "Latin"), ("CHEROKEE", "Cherokee"),
    ("CANADIAN SYLLABICS", "Canadian_Aboriginal"),
]


@lru_cache(maxsize=65536)
def script_of(ch: str) -> str | None:
    """Script of a letter or mark; None for spaces, digits, punctuation and symbols."""
    cat = unicodedata.category(ch)
    if cat[0] not in "LM":
        return None
    name = unicodedata.name(ch, "")
    for prefix, script in _PREFIXES:
        if name.startswith(prefix):
            return script
    return "Other"


@dataclass(frozen=True)
class Script:
    name: str
    spaced: bool = True                  # words are separated by spaces
    rtl: bool = False
    prebase: str = ""                    # dependent vowel signs drawn BEFORE their consonant (stored after it)
    virama: str = ""
    languages: tuple = ()                # ISO 639-1 codes tried for lexicon checks, most likely first
    ocr: str = ""                        # Tesseract model(s)
    ocr_vertical: str = ""
    consonants: tuple = ()               # inclusive code point ranges of consonant letters


SCRIPTS = {s.name: s for s in [
    Script("Latin", languages=of_script("Latin"),
           ocr="eng"),
    Script("Cyrillic", languages=of_script("Cyrillic"), ocr="rus"),
    Script("Greek", languages=of_script("Greek"), ocr="ell"),
    Script("Armenian", languages=of_script("Armenian"), ocr="hye"),
    Script("Georgian", languages=of_script("Georgian"), ocr="kat"),
    Script("Ethiopic", languages=of_script("Ethiopic"), ocr="amh"),
    Script("Hebrew", languages=of_script("Hebrew"), rtl=True, ocr="heb"),
    Script("Arabic", languages=of_script("Arabic"), rtl=True, ocr="ara+urd+fas"),
    Script("Devanagari", languages=of_script("Devanagari"), prebase="िॎ", virama="्",
           ocr="hin+mar+nep", consonants=((0x0915, 0x0939), (0x0958, 0x095F), (0x0978, 0x097F))),
    Script("Bengali", languages=of_script("Bengali"), prebase="িেৈ", virama="্", ocr="ben+asm",
           consonants=((0x0995, 0x09B9), (0x09CE, 0x09CE), (0x09DC, 0x09DF), (0x09F0, 0x09F1))),
    Script("Gurmukhi", languages=of_script("Gurmukhi"), prebase="ਿ", virama="੍", ocr="pan",
           consonants=((0x0A15, 0x0A39), (0x0A59, 0x0A5E))),
    Script("Gujarati", languages=of_script("Gujarati"), prebase="િ", virama="્", ocr="guj",
           consonants=((0x0A95, 0x0AB9),)),
    Script("Oriya", languages=of_script("Oriya"), prebase="େୈ", virama="୍", ocr="ori",
           consonants=((0x0B15, 0x0B39), (0x0B5C, 0x0B5F), (0x0B71, 0x0B71))),
    Script("Tamil", languages=of_script("Tamil"), prebase="ெேை", virama="்", ocr="tam",
           consonants=((0x0B95, 0x0BB9),)),
    Script("Telugu", languages=of_script("Telugu"), virama="్", ocr="tel", consonants=((0x0C15, 0x0C39),)),
    Script("Kannada", languages=of_script("Kannada"), virama="್", ocr="kan", consonants=((0x0C95, 0x0CB9),)),
    Script("Malayalam", languages=of_script("Malayalam"), prebase="െേൈ", virama="്", ocr="mal",
           consonants=((0x0D15, 0x0D3A),)),
    Script("Sinhala", languages=of_script("Sinhala"), prebase="ෙේෛ", virama="්", ocr="sin",
           consonants=((0x0D9A, 0x0DC6),)),
    Script("Thai", languages=of_script("Thai"), spaced=False, ocr="tha"),
    Script("Lao", languages=of_script("Lao"), spaced=False, ocr="lao"),
    Script("Khmer", languages=of_script("Khmer"), spaced=False, ocr="khm"),
    Script("Myanmar", languages=of_script("Myanmar"), spaced=False, ocr="mya"),
    Script("Tibetan", languages=of_script("Tibetan"), spaced=False, ocr="bod"),
    Script("Syriac", languages=of_script("Syriac"), rtl=True, ocr="syr"),
    Script("Thaana", languages=of_script("Thaana"), rtl=True, ocr="div"),
    Script("Cherokee", languages=of_script("Cherokee"), ocr="chr"),
    Script("Canadian_Aboriginal", languages=of_script("Canadian_Aboriginal"), ocr="iku"),
    Script("Han", languages=of_script("Han") + ("ja",), spaced=False, ocr="chi_sim+chi_tra+jpn",
           ocr_vertical="jpn_vert+chi_sim_vert"),
    Script("Kana", languages=of_script("Kana"), spaced=False, ocr="jpn", ocr_vertical="jpn_vert"),
    Script("Hangul", languages=of_script("Hangul"), ocr="kor", ocr_vertical="kor_vert"),
    Script("Other"),
]}


def is_consonant(ch: str, script: Script) -> bool:
    o = ord(ch)
    return any(a <= o <= b for a, b in script.consonants)


@dataclass
class ScriptProfile:
    main: str                     # dominant script among letters
    share: float                  # fraction of letters in the main script
    letters: int
    counts: dict = field(default_factory=dict)

    @property
    def info(self) -> Script:
        return SCRIPTS.get(self.main, SCRIPTS["Other"])

    @property
    def cjk(self) -> bool:
        return self.main in ("Han", "Kana") or (self.counts.get("Han", 0) + self.counts.get("Kana", 0)) > \
            0.5 * self.letters


def profile(text: str) -> ScriptProfile:
    c = Counter(s for s in map(script_of, text) if s)
    letters = sum(c.values())
    if not letters:
        return ScriptProfile("None", 0.0, 0, {})
    # Japanese text mixes Han and Kana; treat them as one writing system when deciding the main script.
    merged = Counter(c)
    if c.get("Kana"):
        merged["Kana"] += merged.pop("Han", 0)
    main, n = merged.most_common(1)[0]
    if main == "Latin" and len(merged) > 1:  # stray Latin (numbers, names) should not hide the real script
        other, m = [kv for kv in merged.most_common(2) if kv[0] != "Latin"][0]
        if m >= 0.3 * letters:
            main, n = other, m
    return ScriptProfile(main, n / letters, letters, dict(c))
