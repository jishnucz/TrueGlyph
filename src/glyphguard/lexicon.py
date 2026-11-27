"""Optional word lists (wordfreq). Used to judge whether extracted tokens are real words and to accept repairs only
when they turn non-words into words. Without wordfreq, GlyphGuard falls back to script rules alone."""
import re
from functools import lru_cache

try:
    import wordfreq
    _LANGS = set(wordfreq.available_languages(wordlist="best"))
except Exception:  # not installed, or its data is missing
    wordfreq, _LANGS = None, set()

# wordfreq needs extra tokenizers (MeCab, jieba) for these; we score them by character pairs instead.
_NO_TOKENIZER = {"ja", "zh", "ko"}
TOKEN = re.compile(r"[^\W\d_](?:[\ẁ-ͯऀ-෿฀-໿က-႟ក-៿]*)", re.U)


def supported(lang: str | None) -> bool:
    return bool(lang) and lang in _LANGS and lang not in _NO_TOKENIZER


@lru_cache(maxsize=200_000)
def zipf(word: str, lang: str) -> float:
    """Zipf frequency (0 = unknown, 3 = about once per million words, 7 = 'the')."""
    try:
        return wordfreq.zipf_frequency(word, lang, wordlist="best")
    except Exception:
        return 0.0


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text)


def validity(text: str, lang: str) -> float | None:
    """Share of letters that sit in known words (tokens of 2+ characters). None when the language is unsupported."""
    if not supported(lang):
        return None
    toks = [t for t in tokens(text) if len(t) >= 2]
    total = sum(len(t) for t in toks)
    if not total:
        return None
    return sum(len(t) for t in toks if zipf(t.lower(), lang) >= 1.0) / total


def best_language(text: str, candidates) -> tuple[str | None, float | None]:
    """The supported candidate language under which the text has the most known words."""
    best = (None, None)
    for lang in candidates:
        v = validity(text, lang)
        if v is not None and (best[1] is None or v > best[1]):
            best = (lang, v)
    return best
