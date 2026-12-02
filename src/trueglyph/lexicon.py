"""Word lists, used to judge whether extracted tokens are real words and to accept repairs only when they turn
non-words into words. wordfreq (optional) has frequencies for ~40 languages; for 13 more (Marathi, Nepali, Malayalam,
Kannada, Telugu, Sinhala, Gujarati, Punjabi, Odia, Assamese, Amharic, Georgian, Armenian) TrueGlyph bundles the
dictionaries of Tesseract's models (see wordlists/NOTICE). Other languages are checked by script rules alone."""
import lzma
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

try:
    import wordfreq
    _LANGS = set(wordfreq.available_languages(wordlist="best"))
except Exception:  # not installed, or its data is missing
    wordfreq, _LANGS = None, set()

# wordfreq needs extra tokenizers (MeCab, jieba) for these; we score them by character pairs instead.
_NO_TOKENIZER = {"ja", "zh", "ko"}
TOKEN = re.compile(r"[^\W\d_](?:[\ẁ-ͯऀ-෿฀-໿က-႟ក-៿]*)", re.U)


_BUNDLED = Path(__file__).parent / "wordlists"
# Malayalam chillu letters have two encodings (atomic ൻ, or ന + virama + ZWJ); zero-width joiners vary by source
_CHILLU = str.maketrans({"ൺ": "ണ്", "ൻ": "ന്", "ർ": "ര്",
                         "ൽ": "ല്", "ൾ": "ള്", "ൿ": "ക്",
                         "‌": None, "‍": None})
BUNDLED_ZIPF = 3.0  # the bundled lists have no frequencies: a listed word counts as an ordinary word


def canon(word: str) -> str:
    """The form bundled lists are stored in (bench/wordlists.py writes them with this function)."""
    return unicodedata.normalize("NFC", word).translate(_CHILLU)


@lru_cache(maxsize=None)
def _bundled(lang: str) -> frozenset:
    f = _BUNDLED / f"{lang}.txt.xz"
    return frozenset(lzma.decompress(f.read_bytes()).decode("utf-8").split()) if f.exists() else frozenset()


def supported(lang: str | None) -> bool:
    return bool(lang) and lang not in _NO_TOKENIZER and (lang in _LANGS or (_BUNDLED / f"{lang}.txt.xz").exists())


def has_frequencies(lang: str | None) -> bool:
    return lang in _LANGS


@lru_cache(maxsize=200_000)
def zipf(word: str, lang: str) -> float:
    """Zipf frequency (0 = unknown, 3 = about once per million words, 7 = 'the')."""
    if lang not in _LANGS:
        return BUNDLED_ZIPF if canon(word) in _bundled(lang) else 0.0
    try:
        return wordfreq.zipf_frequency(word, lang, wordlist="best")
    except Exception:
        return 0.0


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text)


COMPOUNDING = {"de", "nl", "sv", "da", "nb", "no", "fi", "is", "hu", "et", "af", "lb"}


@lru_cache(maxsize=100_000)
def compound_known(word: str, lang: str) -> bool:
    """In compounding languages a long word missing from the list is normal: accept it if it decomposes into known
    parts of 3+ letters, allowing a linking 's' or 'e(n)' between parts (Donau|dampf|schiff|fahrt|s|gesellschaft)."""
    if lang not in COMPOUNDING or len(word) < 8:
        return False
    w = word.lower()
    ok = [True] + [False] * len(w)
    for i in range(1, len(w) + 1):
        for j in range(max(0, i - 20), i - 2):
            if ok[j] and zipf(w[j:i], lang) >= 2.0:
                ok[i] = True
                for link in ("s", "es", "e", "en", "n"):
                    if w.startswith(link, i) and i + len(link) <= len(w):
                        ok[i + len(link)] = True
                break
    return ok[len(w)]


def known(word: str, lang: str) -> bool:
    return zipf(word.lower(), lang) >= 1.0 or compound_known(word, lang)


# Written without spaces between words: coverage comes from segmenting each run of letters with the dictionary.
SEGMENTED = {"th", "lo", "km", "my"}
SEGMENT_MIN = 3  # shorter dictionary entries (syllables, fragments) cover garbage too: measured, Lao garbage 0.95


def _segmented_validity(text: str, lang: str) -> float | None:
    """Share of letters covered by dictionary words of 3+ characters, choosing the segmentation that covers most.
    Measured on real OCR: right model >= 0.59 (Thai), 0.79 (Khmer), 0.98 (Lao); the wrong models <= 0.27, 0.38,
    0.71; clean UDHR text 0.89-0.98."""
    words, covered, total = _bundled(lang), 0, 0
    for run in tokens(text):
        n = len(run)
        best = [0] * (n + 1)
        for i in range(1, n + 1):
            best[i] = best[i - 1]
            for j in range(max(0, i - 20), i - SEGMENT_MIN + 1):
                if run[j:i] in words:
                    best[i] = max(best[i], best[j] + i - j)
        covered, total = covered + best[n], total + n
    return covered / total if total else None


def validity(text: str, lang: str) -> float | None:
    """Share of letters that sit in known words (tokens of 2+ characters). None when the language is unsupported."""
    if not supported(lang):
        return None
    if lang in SEGMENTED:
        return _segmented_validity(text, lang)
    # Identifiers (caller_id, s41586) are no language's words: code listings scored 0.6. (Mixed case is kept:
    # legacy-font garble looks like 'esckþIRbkasenH'.)
    toks = [t for t in tokens(text) if len(t) >= 2 and "_" not in t and not any(c.isdigit() for c in t)]
    # Capitalised words are mostly names and acronyms (a reference list scored 0.75 on author names alone); judge
    # the lowercase words, where garbled text shows just as clearly. Scripts without case are unaffected.
    lower = [t for t in toks if not t[0].isupper()]
    if len(lower) >= 20 or len(lower) >= len(toks) / 4:
        toks = lower
    total = sum(len(t) for t in toks)
    if not total:
        return None
    return sum(len(t) for t in toks if known(t, lang)) / total


def best_language(text: str, candidates) -> tuple[str | None, float | None]:
    """The supported candidate language under which the text has the most known words. Judged on a sample, and the
    first candidate that clearly fits wins: scoring every page against 11 Latin word lists took seconds per paper."""
    best, sample = (None, None), text[:3000]
    for lang in candidates:
        v = validity(sample, lang)
        if v is not None and (best[1] is None or v > best[1]):
            best = (lang, v)
            if v >= 0.9 or (lang == "en" and english_share(sample) >= 0.04):
                break
    return best


# Measured: English papers score 0.83-1 as English (p10 0.91); other Latin languages <= 0.78. On the English pages
# below 0.9 (references, tables) these words are >= 5% of all words for 90% of pages (median 9.5%); in 13 other
# Latin-script languages <= 1.3%. Recognising English this way saves loading 10 more word lists (~2 s).
_ENGLISH = {"the", "of", "and", "to", "is", "that", "for", "with", "are", "was", "by", "this", "be", "from", "which",
            "we"}


def english_share(text: str) -> float:
    words = re.findall(r"[^\W\d_]+", text.lower())
    return sum(w in _ENGLISH for w in words) / max(len(words), 1)
