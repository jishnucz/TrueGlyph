"""Unicode script identification and the per-script facts the checks and repairs rely on."""
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

# Unicode character-name prefixes -> script. Order matters only for multi-word prefixes listed first.
_PREFIXES = [
    ("CJK UNIFIED IDEOGRAPH", "Han"), ("CJK COMPATIBILITY IDEOGRAPH", "Han"), ("HIRAGANA", "Kana"),
    ("KATAKANA", "Kana"), ("HANGUL", "Hangul"), ("DEVANAGARI", "Devanagari"), ("BENGALI", "Bengali"),
    ("GURMUKHI", "Gurmukhi"), ("GUJARATI", "Gujarati"), ("ORIYA", "Oriya"), ("TAMIL", "Tamil"),
    ("TELUGU", "Telugu"), ("KANNADA", "Kannada"), ("MALAYALAM", "Malayalam"), ("SINHALA", "Sinhala"),
    ("THAI", "Thai"), ("LAO", "Lao"), ("KHMER", "Khmer"), ("MYANMAR", "Myanmar"), ("TIBETAN", "Tibetan"),
    ("ARABIC", "Arabic"), ("HEBREW", "Hebrew"), ("SYRIAC", "Syriac"), ("THAANA", "Thaana"),
    ("ETHIOPIC", "Ethiopic"), ("GEORGIAN", "Georgian"), ("ARMENIAN", "Armenian"), ("GREEK", "Greek"),
    ("CYRILLIC", "Cyrillic"), ("LATIN", "Latin"), ("FULLWIDTH LATIN", "Latin"),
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
    Script("Latin", languages=("en", "de", "fr", "es", "vi", "pt", "it", "nl", "pl", "tr", "id", "sw"),
           ocr="eng"),
    Script("Cyrillic", languages=("ru", "uk", "bg", "sr", "mk"), ocr="rus"),
    Script("Greek", languages=("el",), ocr="ell"),
    Script("Armenian", languages=("hy",), ocr="hye"),
    Script("Georgian", languages=("ka",), ocr="kat"),
    Script("Ethiopic", languages=("am",), ocr="amh"),
    Script("Hebrew", rtl=True, languages=("he",), ocr="heb"),
    Script("Arabic", rtl=True, languages=("ar", "fa", "ur"), ocr="ara+urd+fas"),
    Script("Devanagari", prebase="िॎ", virama="्", languages=("hi", "mr", "ne"),
           ocr="hin+mar+nep", consonants=((0x0915, 0x0939), (0x0958, 0x095F), (0x0978, 0x097F))),
    Script("Bengali", prebase="িেৈ", virama="্", languages=("bn", "as"), ocr="ben+asm",
           consonants=((0x0995, 0x09B9), (0x09CE, 0x09CE), (0x09DC, 0x09DF), (0x09F0, 0x09F1))),
    Script("Gurmukhi", prebase="ਿ", virama="੍", languages=("pa",), ocr="pan",
           consonants=((0x0A15, 0x0A39), (0x0A59, 0x0A5E))),
    Script("Gujarati", prebase="િ", virama="્", languages=("gu",), ocr="guj",
           consonants=((0x0A95, 0x0AB9),)),
    Script("Oriya", prebase="େୈ", virama="୍", languages=("or",), ocr="ori",
           consonants=((0x0B15, 0x0B39), (0x0B5C, 0x0B5F), (0x0B71, 0x0B71))),
    Script("Tamil", prebase="ெேை", virama="்", languages=("ta",), ocr="tam",
           consonants=((0x0B95, 0x0BB9),)),
    Script("Telugu", virama="్", languages=("te",), ocr="tel", consonants=((0x0C15, 0x0C39),)),
    Script("Kannada", virama="್", languages=("kn",), ocr="kan", consonants=((0x0C95, 0x0CB9),)),
    Script("Malayalam", prebase="െേൈ", virama="്", languages=("ml",), ocr="mal",
           consonants=((0x0D15, 0x0D3A),)),
    Script("Sinhala", prebase="ෙේෛ", virama="්", languages=("si",), ocr="sin",
           consonants=((0x0D9A, 0x0DC6),)),
    Script("Thai", spaced=False, languages=("th",), ocr="tha"),
    Script("Lao", spaced=False, languages=("lo",), ocr="lao"),
    Script("Khmer", spaced=False, languages=("km",), ocr="khm"),
    Script("Myanmar", spaced=False, languages=("my",), ocr="mya"),
    Script("Tibetan", spaced=False),
    Script("Han", spaced=False, languages=("zh", "ja"), ocr="chi_sim+chi_tra+jpn",
           ocr_vertical="jpn_vert+chi_sim_vert"),
    Script("Kana", spaced=False, languages=("ja",), ocr="jpn", ocr_vertical="jpn_vert"),
    Script("Hangul", languages=("ko",), ocr="kor", ocr_vertical="kor_vert"),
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
