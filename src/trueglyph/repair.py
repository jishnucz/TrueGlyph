"""Deterministic repairs for the extraction failures TrueGlyph detects. Each repair fixes one specific, observed
failure mode and is narrow on purpose: structural repairs only undo patterns that correct text cannot contain, and
vocabulary-based repairs are applied only when they turn non-words into known words."""
import re
import unicodedata
from dataclasses import dataclass, field

from . import lexicon
from .languages import normalize
from .scripts import SCRIPTS, Script, is_consonant, script_of
from .signals import (CJK, CJK_COMPAT, HIDDEN, LIGATURE, PRESENTATION, PUNCT_END, T, _is_mark, hyphen_breaks, letter_spaced,
                      measure, repeated_marks, split_glued)

NUL_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]|\(cid:\d+\)")  # control chars; pdfminer (cid:N)
MIRROR = str.maketrans("()[]{}<>«»", ")(][}{><»«")
GAP = re.compile(r"(?<=(\S))[ \t\n]+(?=(\S))")              # whitespace between two characters
LINE_BREAK = re.compile(r"(?<=(\S))[ \t]*\n[ \t]*(?=(\S))")  # a single line break between two characters


@dataclass
class Repaired:
    text: str
    applied: dict = field(default_factory=dict)   # repair name -> number of changes

    def note(self, name: str, n: int):
        if n:
            self.applied[name] = self.applied.get(name, 0) + n


def remove_control(r: Repaired):
    text, n = NUL_CTRL.subn("", r.text)
    r.text = text
    r.note("removed_control_chars", n)


def ligatures_and_hidden(r: Repaired):
    """ﬁ ﬂ ﬀ ﬃ ﬄ ﬅ ﬆ -> letters; soft hyphens and zero-width characters inside words -> removed."""
    n_lig = len(LIGATURE.findall(r.text))
    if n_lig:
        r.text = LIGATURE.sub(lambda m: unicodedata.normalize("NFKC", m.group()), r.text)
    n_cjk = len(CJK_COMPAT.findall(r.text))
    if n_cjk:  # ⼈ -> 人, ︿ -> 〈, ︑ -> 、
        r.text = CJK_COMPAT.sub(lambda m: unicodedata.normalize("NFKC", m.group()), r.text)
    r.note("normalised_cjk_lookalikes", n_cjk)
    text, n_hid = HIDDEN.subn("", r.text)
    r.text = text
    r.note("expanded_ligatures", n_lig)
    r.note("removed_hidden_chars", n_hid)


def dehyphenate(r: Repaired, lang: str | None):
    """Join 'infor-\\nmation' when the joined form is a known word (and more common than the hyphenated one)."""
    if not lexicon.supported(lang):
        return
    hits = hyphen_breaks(r.text, lang)
    for m in reversed(hits):
        r.text = r.text[:m.start()] + m.group(1) + m.group(2) + r.text[m.end():]
    r.note("joined_hyphenated_words", len(hits))


def split_glued_words(r: Repaired, lang: str | None):
    """'Thequickbrownfox' -> 'The quick brown fox' (only into known words; never in compounding languages)."""
    if not lexicon.supported(lang):
        return
    n = 0

    def fix(m):
        nonlocal n
        parts = split_glued(m.group(), lang)
        if parts:
            n += 1
            return " ".join(parts)
        return m.group()
    r.text = re.sub(r"[^\W\d_]{12,}", fix, r.text)
    r.note("split_glued_words", n)


def join_letter_spaced(r: Repaired, lang: str | None):
    """'S U M M A R Y' -> 'SUMMARY' when the joined form is a known word."""
    if not lexicon.supported(lang):
        return
    hits = letter_spaced(r.text, lang)
    for m in reversed(hits):
        r.text = r.text[:m.start()] + m.group().replace(" ", "") + r.text[m.end():]
    r.note("joined_letter_spaced_words", len(hits))


def tamil_zwnj(r: Repaired):
    """Tesseract emits a zero-width non-joiner after almost every Tamil pulli (virama). In Tamil it changes nothing
    visible, but it breaks search and exact matching."""
    text, n = re.subn("(?<=்)‌", "", r.text)
    r.text = text
    r.note("removed_tamil_zwnj", n)


def presentation_forms(r: Repaired):
    """Arabic/Hebrew presentation-form glyph codes -> the letters they show (compatibility decomposition)."""
    n = len(PRESENTATION.findall(r.text))
    if n:
        r.text = PRESENTATION.sub(lambda m: unicodedata.normalize("NFKC", m.group()), r.text)
        r.text = re.sub(r" {2,}", " ", r.text)
    r.note("presentation_forms_to_letters", n)


def join_marks(r: Repaired):
    """Remove whitespace that separates a combining mark from the letter it belongs to."""
    n = 0

    def fix(m):
        nonlocal n
        before, mark = m.group(1), m.group(2)
        if _is_mark(mark) and script_of(before) == script_of(mark):
            n += 1
            return ""
        return m.group()
    r.text = GAP.sub(fix, r.text)
    r.note("rejoined_marks", n)


def collapse_doubled(r: Repaired):
    """A letter's marks repeated (ാാ, ംം, ുംും) never occur in correct text: keep one copy. Repeats until none
    are left, working from the end so earlier positions stay valid."""
    n = 0
    while True:
        hits = list(repeated_marks(r.text))
        if not hits:
            break
        text = r.text
        for start, size in reversed(hits):
            text = text[:start + size] + text[start + 2 * size:]
            n += 1
        r.text = text
    r.note("collapsed_repeated_marks", n)


def reorder_prebase(r: Repaired, script: Script):
    """Move a pre-base vowel sign extracted in visual order (before its consonant cluster) to after the cluster.

    Devanagari ि is drawn left of its consonant but stored after it; some extractors emit drawing order."""
    if not script.prebase or not script.consonants:
        return
    text, out, i, n = r.text, [], 0, 0
    nukta = lambda c: unicodedata.name(c, "").endswith("NUKTA")
    while i < len(text):
        ch = text[i]
        prev_ok = out and (is_consonant(out[-1], script) or nukta(out[-1]))
        if ch in script.prebase and not prev_ok and i + 1 < len(text) and is_consonant(text[i + 1], script):
            j = i + 1
            cluster = [text[j]]
            j += 1
            while j < len(text):
                if nukta(text[j]):
                    cluster.append(text[j]); j += 1
                elif text[j] in script.virama and j + 1 < len(text) and is_consonant(text[j + 1], script):
                    cluster += [text[j], text[j + 1]]; j += 2
                else:
                    break
            out += cluster + [ch]
            i, n = j, n + 1
            continue
        out.append(ch)
        i += 1
    r.text = unicodedata.normalize("NFC", "".join(out))
    r.note("reordered_prebase_vowel_signs", n)


def join_wrapped_lines(r: Repaired, main: str, cjk: bool):
    """In scripts written without spaces, a line break inside a sentence splits a word: join the lines.
    For CJK also remove spaces between characters (vertical text, some parsers)."""
    n = 0
    if cjk:
        text, k = re.subn(f"(?<=[{CJK}])[ \t]+(?=[{CJK}])", "", r.text)
        n += k
        r.text = text

    ours = lambda c: script_of(c) == main or (cjk and re.match(f"[{CJK}]", c))
    # A wrap break ends a line that is (nearly) full; a short line is a heading or a paragraph end.
    lens = sorted(len(l.strip()) for l in r.text.split("\n") if l.strip())
    # full width: the widest line on short pages, the 90th percentile on longer ones (robust to one outlier)
    full = (lens[-1] if len(lens) < 10 else lens[int(0.9 * (len(lens) - 1))]) if lens else 0
    lines = r.text.split("\n")
    out = [lines[0]] if lines else []
    prev = lines[0] if lines else ""  # the previous ORIGINAL line: its width decides, not the joined text
    for nxt in lines[1:]:
        cur = out[-1].rstrip()
        b = nxt.lstrip()[:1]
        if cur and b and ours(cur[-1]) and (ours(b) or _is_mark(b)) and not cur.endswith(PUNCT_END) \
                and len(prev.strip()) >= 0.8 * full:
            out[-1] = cur + nxt.lstrip()
            n += 1
        else:
            out.append(nxt)
        prev = nxt
    r.text = "\n".join(out)
    r.note("joined_wrapped_lines", n)


def reverse_rtl(r: Repaired, lang: str | None):
    """Visual-order extraction reverses every right-to-left line. Reverse back only if that makes far more real
    words (needs a word list for the language)."""
    if not lexicon.supported(lang):
        return
    lines = r.text.splitlines()
    rev = [l[::-1].translate(MIRROR) for l in lines]
    v0, v1 = lexicon.validity(r.text, lang) or 0.0, lexicon.validity("\n".join(rev), lang) or 0.0
    if v1 > v0 + 0.2:
        r.text = "\n".join(rev)
        r.note("reversed_visual_order_lines", len(lines))


SPLIT_PUNCT = ".,;:!?()\"'«»“”।॥"  # + Indic danda / double danda (sentence ends)


def merge_split_words(r: Repaired, lang: str | None):
    """Join two adjacent fragments when at least one is not a word and the joined form is a known word."""
    if not lexicon.supported(lang) or lang in lexicon.SEGMENTED:  # there spaces separate phrases
        return
    out_lines, n = [], 0
    for line in r.text.split("\n"):
        toks = line.split(" ")
        out = []
        for t in toks:
            if out and out[-1] and t:
                a, b = out[-1], t
                core_a, core_b = a.strip(SPLIT_PUNCT), b.strip(SPLIT_PUNCT)
                if core_a == a and core_b and core_b[0] == b[0] and (core_a + core_b).strip():
                    za, zb = lexicon.zipf(core_a.lower(), lang), lexicon.zipf(core_b.lower(), lang)
                    zj = lexicon.zipf((core_a + core_b).lower(), lang)
                    if min(za, zb) < 1.0 and zj >= 2.0:
                        out[-1] = a + b
                        n += 1
                        continue
            out.append(t)
        out_lines.append(" ".join(out))
    r.text = "\n".join(out_lines)
    r.note("merged_split_words", n)


def repair(text: str, lang: str | None = None) -> Repaired:
    """Repair only what was detected: each repair runs when its own signal fires on this page (thresholds from
    calibration on clean text in 388 languages, where these signals stay at or near zero)."""
    r = Repaired(unicodedata.normalize("NFC", text))
    lang = normalize(lang)
    remove_control(r)
    presentation_forms(r)
    ligatures_and_hidden(r)
    tamil_zwnj(r)
    sig = measure(r.text, lang=lang)
    m, prof = sig.metrics, sig.profile
    s = SCRIPTS.get(prof.main, SCRIPTS["Other"])
    lang = lang or sig.lang
    # reorder first: a visual-order sign at the start of a word belongs to that word, not the previous one
    if m.get("prebase_misorder_per_k", 0) >= T.prebase_misorder:
        reorder_prebase(r, s)
    if m.get("orphan_mark_share", 0) >= T.orphan_marks:
        join_marks(r)
    if m.get("doubled_sign_per_k", 0) >= T.doubled_signs:
        collapse_doubled(r)
    if m.get("wrap_breaks_per_k", 0) >= T.wrap_breaks or m.get("cjk_spaced_per_k", 0) >= T.cjk_spaced:
        join_wrapped_lines(r, prof.main, prof.cjk)
    if s.rtl:
        reverse_rtl(r, lang)
    merge_split_words(r, lang)
    # Latin/Cyrillic/Greek defects (word-list verified, so they only fire where a list exists)
    if m.get("hyphen_break_rate", 0) >= T.hyphen_breaks:
        dehyphenate(r, lang)
    if m.get("glued_word_rate", 0) >= T.glued_words:
        split_glued_words(r, lang)
    if m.get("letter_spaced_rate", 0) >= T.letter_spaced:
        join_letter_spaced(r, lang)
    r.text = unicodedata.normalize("NFC", r.text)
    return r
