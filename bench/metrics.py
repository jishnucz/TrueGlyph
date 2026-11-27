"""Scoring extracted text against the known reference text."""
import difflib
import re
import unicodedata
from collections import Counter


def _norm(t: str) -> str:
    return unicodedata.normalize("NFC", t)


def word_f1(ref: str, out: str) -> float:
    """Multiset F1 over whitespace tokens (punctuation stripped from token edges). Penalises both lost words and
    words split into fragments — what a search index or embedding model actually sees."""
    strip = lambda ts: [w.strip(".,;:!?()[]«»\"'“”‘’،۔।॥、。，") for w in ts]
    split = lambda t: re.split(r"[\s፡]+", _norm(t))  # U+1361 ETHIOPIC WORDSPACE separates words
    r = Counter(w for w in strip(split(ref)) if w)
    o = Counter(w for w in strip(split(out)) if w)
    hit = sum((r & o).values())
    if not hit:
        return 0.0
    p, rec = hit / sum(o.values()), hit / sum(r.values())
    return 2 * p * rec / (p + rec)


def char_similarity(ref: str, out: str) -> float:
    """Similarity of the character sequences with all whitespace removed (content and order, not word breaks)."""
    a, b = re.sub(r"\s+", "", _norm(ref)), re.sub(r"\s+", "", _norm(out))
    if not a and not b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def pair_f1(ref: str, out: str) -> float:
    """Multiset F1 over adjacent character pairs inside tokens. For scripts written without spaces (Thai, Lao,
    Khmer, Burmese, Chinese, Japanese) whitespace 'words' are whole phrases, so this is the fair measure: a word
    split by a stray break loses a pair, two lines wrongly glued gain one."""
    pairs = lambda t: Counter(a + b for tok in _norm(t).split() for a, b in zip(tok, tok[1:]))
    r, o = pairs(ref), pairs(out)
    hit = sum((r & o).values())
    if not hit:
        return 0.0
    p, rec = hit / sum(o.values()), hit / sum(r.values())
    return 2 * p * rec / (p + rec)


def unspaced(ref: str) -> bool:
    from glyphguard.scripts import profile
    prof = profile(ref)
    return prof.cjk or not prof.info.spaced


def score(ref: str, out: str) -> dict:
    """'main' is the headline number: word F1 for scripts with spaces, adjacent-pair F1 for scripts without."""
    w, p = word_f1(ref, out), pair_f1(ref, out)
    return {"main": round(p if unspaced(ref) else w, 4), "word_f1": round(w, 4), "pair_f1": round(p, 4),
            "char_sim": round(char_similarity(ref, out), 4)}
