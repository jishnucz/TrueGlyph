"""Turn signals into issues, a trust level and a ranking score.

Trust levels (what an AI agent should do with the text):
  high       no damage signal fired; use it.
  medium     moderate signals (e.g. a few split words); usable, but quotes and exact matches may be off.
  low        severe damage (lost glyphs, wrong order, garbled script); do not quote or index without repair/OCR.
  none       the page shows content but has no usable text layer; OCR is required.
"""
from dataclasses import dataclass, field

from .engines import PageInfo
from .signals import T, Signals, measure

LEVELS = ["none", "low", "medium", "high"]


@dataclass
class Issue:
    code: str
    severity: str            # "severe" | "moderate"
    value: float
    message: str
    repairable: bool = True  # False when the original characters are lost (repair cannot restore them)


@dataclass
class Assessment:
    trust: str
    score: float
    script: str
    lang: str | None
    letters: int
    issues: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    checks: str = "structural"  # "structural+lexicon" when a word list was available


def issues_from(s: Signals) -> list[Issue]:
    m, out = s.metrics, []

    def add(code, cond, sev, value, msg, repairable=True):
        if cond:
            out.append(Issue(code, sev, round(value, 4), msg, repairable))

    add("lost_glyphs", m.get("junk_per_k", 0) >= T.junk, "severe", m.get("junk_per_k", 0),
        "Glyphs the extractor could not map (NUL/U+FFFD/private-use): characters are missing.", repairable=False)
    add("presentation_forms", m.get("presentation_share", 0) >= T.presentation, "severe",
        m.get("presentation_share", 0), "Arabic/Hebrew glyph codes instead of letters: search and quotes fail.")
    add("orphan_marks", m.get("orphan_mark_share", 0) >= T.orphan_marks,
        "severe" if m.get("orphan_mark_share", 0) >= 3 * T.orphan_marks else "moderate",
        m.get("orphan_mark_share", 0), "Vowel signs or marks separated from their letters (words split).")
    add("doubled_vowel_signs", m.get("doubled_sign_per_k", 0) >= T.doubled_signs,
        "severe" if m.get("doubled_sign_per_k", 0) >= 5 * T.doubled_signs else "moderate",
        m.get("doubled_sign_per_k", 0), "The same vowel sign repeated: words are misspelled.")
    add("vowel_clash", m.get("vowel_clash_per_k", 0) >= T.vowel_clash, "severe", m.get("vowel_clash_per_k", 0),
        "Two vowel signs on one consonant: glyphs were misread.", repairable=False)
    add("visual_order_vowels", m.get("prebase_misorder_per_k", 0) >= T.prebase_misorder, "severe",
        m.get("prebase_misorder_per_k", 0), "Vowel signs in drawing order instead of reading order.")
    add("mixed_script_garble", m.get("mixed_script_token_share", 0) >= T.mixed_script, "severe",
        m.get("mixed_script_token_share", 0), "Latin letters inside non-Latin words: broken font mapping.",
        repairable=False)
    add("cjk_fragmented", m.get("cjk_short_line_share", 0) >= T.cjk_short_lines or
        m.get("cjk_spaced_per_k", 0) >= T.cjk_spaced, "severe",
        max(m.get("cjk_short_line_share", 0), m.get("cjk_spaced_per_k", 0) / 1000),
        "CJK text split one character per line or by spaces (typical of vertical text).")
    add("wrap_breaks", m.get("wrap_breaks_per_k", 0) >= T.wrap_breaks,
        "severe" if m.get("wrap_breaks_per_k", 0) >= 25 * T.wrap_breaks else "moderate",
        m.get("wrap_breaks_per_k", 0), "Line breaks inside words (script written without spaces).")
    add("split_words", m.get("split_word_rate", 0) >= T.split_words,
        "severe" if m.get("split_word_rate", 0) >= 3 * T.split_words else "moderate",
        m.get("split_word_rate", 0), "Words split into fragments that only make sense when joined.")
    gain = m.get("lexicon_validity_reversed", 0) - m.get("lexicon_validity", 0)
    add("reversed_rtl", "lexicon_validity_reversed" in m and gain >= T.rtl_reversed, "severe", gain,
        "Right-to-left lines extracted in reverse (visual) order.")
    return out


def assess(text: str, page: PageInfo | None = None, lang: str | None = None, *, lasting: list | None = None
           ) -> Assessment:
    """Assess one page of extracted text. `lasting` carries unrepairable issues found before repair."""
    s = measure(text, page, lang)
    m = s.metrics
    issues = issues_from(s) + [i for i in (lasting or []) if not i.repairable]
    # dedupe by code, keep the worst
    seen = {}
    for i in issues:
        if i.code not in seen or (i.severity == "severe" and seen[i.code].severity != "severe"):
            seen[i.code] = i
    issues = list(seen.values())
    has_content = page is not None and (page.images > 0 or page.drawings > 20)
    if s.profile.letters < 20 and has_content:
        trust = "none"
        issues.append(Issue("no_text_layer", "severe", s.profile.letters,
                            "The page shows content but has (almost) no text layer: OCR is required.", False))
    elif any(i.severity == "severe" for i in issues):
        trust = "low"
    elif issues:
        trust = "medium"
    else:
        trust = "high"
    return Assessment(trust, quality(m, issues), s.profile.main, s.lang, s.profile.letters, issues, m,
                      "structural+lexicon" if "lexicon_validity" in m else "structural")


def quality(m: dict, issues: list) -> float:
    """A 0..1 number to rank alternative readings of the same page (higher is better). Not a probability."""
    if m.get("letters", 0) < 20:
        return 0.0
    pen = (m.get("junk_per_k", 0) / 20 + m.get("presentation_share", 0) * 3 + m.get("orphan_mark_share", 0) * 6
           + m.get("doubled_sign_per_k", 0) / 40 + m.get("vowel_clash_per_k", 0) / 20
           + m.get("prebase_misorder_per_k", 0) / 30 + m.get("mixed_script_token_share", 0) * 4
           + m.get("cjk_short_line_share", 0) + m.get("cjk_spaced_per_k", 0) / 400
           + m.get("wrap_breaks_per_k", 0) / 150 + m.get("split_word_rate", 0) * 4
           + max(0.0, m.get("lexicon_validity_reversed", 0) - m.get("lexicon_validity", 0)) * 2)
    q = max(0.0, 1.0 - pen)
    if "lexicon_validity" in m:
        q *= 0.5 + 0.5 * m["lexicon_validity"]
    return round(q, 4)
