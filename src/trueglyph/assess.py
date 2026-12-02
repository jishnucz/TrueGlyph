"""Turn signals into issues, a trust level and a ranking score.

Trust levels (what an AI agent should do with the text):
  high       no damage signal fired; use it.
  medium     moderate signals (e.g. a few split words); usable, but quotes and exact matches may be off.
  low        severe damage (lost glyphs, wrong order, garbled script); do not quote or index without repair/OCR.
  none       the page shows content but has no usable text layer; OCR is required.
"""
from dataclasses import dataclass, field

from .engines import PageInfo
from .signals import CLEAN_COVERAGE, T, Signals, measure
from . import lexicon
from .scripts import SCRIPTS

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
    add("symbol_garble", m.get("symbol_share", 0) >= 0.3 and m.get("symbols", 0) >= 20, "severe",
        m.get("symbol_share", 0), "Symbols (dingbats, private-use codes) where letters should be: broken font.",
        repairable=False)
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
    add("impossible_clusters", m.get("cluster_errors_per_k", 0) >= T.cluster_errors, "severe",
        m.get("cluster_errors_per_k", 0), "Vowels or tone marks without their consonant: not valid Thai/Lao "
        "spelling (an extractor split marks from their letters, or an OCR model read another script).",
        repairable=m.get("orphan_mark_share", 0) >= T.orphan_marks)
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
    add("cjk_lookalikes", m.get("cjk_compat_per_k", 0) >= T.ligatures,
        "severe" if m.get("cjk_compat_per_k", 0) >= 20 else "moderate", m.get("cjk_compat_per_k", 0),
        "Kangxi radicals or vertical forms instead of normal characters (⼈ for 人): search and matching fail.")
    add("ligatures", m.get("ligatures_per_k", 0) >= T.ligatures, "moderate", m.get("ligatures_per_k", 0),
        "Ligature characters (ﬁ ﬂ ﬀ) instead of letters: searching for 'financial' misses 'ﬁnancial'.")
    add("hidden_chars", m.get("hidden_chars_per_k", 0) >= T.hidden_chars, "moderate",
        m.get("hidden_chars_per_k", 0), "Invisible characters (soft hyphens, zero-width spaces) inside words.")
    add("hyphen_breaks", m.get("hyphen_break_rate", 0) >= T.hyphen_breaks, "moderate",
        m.get("hyphen_break_rate", 0), "Words still hyphenated across line breaks ('infor- mation').")
    add("glued_words", m.get("glued_word_rate", 0) >= T.glued_words,
        "severe" if m.get("glued_word_rate", 0) >= 10 * T.glued_words else "moderate",
        m.get("glued_word_rate", 0), "Words run together without spaces ('Thequickbrownfox').")
    add("letter_spaced", m.get("letter_spaced_rate", 0) >= T.letter_spaced, "moderate",
        m.get("letter_spaced_rate", 0), "Letter-spaced words ('S U M M A R Y') that indexes cannot match.")
    if "lexicon_validity" in m and s.lang and m.get("letters", 0) >= 200:  # too noisy on a few words
        rel = m["lexicon_validity"] / CLEAN_COVERAGE.get(s.lang, 0.9)
        # Confident OCR in a script that also writes languages without a word list (Marathi and Nepali next to
        # Hindi) may simply be another language: measured, Marathi OCR at confidence 94 scored 0.31-0.39 as Hindi.
        script = SCRIPTS.get(s.profile.main)
        other_lang = script and any(not lexicon.supported(l) for l in script.languages)
        sure_ocr = m.get("ocr_confidence", 0) >= T.ocr_confidence[1]
        # Few known words alone do not show damage: most of the world's languages have no word list, and their
        # clean text scores low against the nearest one (measured: 239 of 388 clean UDHR translations, Asturian
        # against Spanish, Kapampangan against Filipino). They count when something else says the text is this
        # language or is damaged: a language hint, OCR, a severe structural issue, word shapes no orthography has
        # (garble_shape_share: clean <= 0.05, technical English <= 0.23, legacy-font garble >= 0.30), or a script whose language is certain.
        evidence = (m.get("lang_hinted") or "ocr_confidence" in m or s.lang in lexicon.SEGMENTED
                    or m.get("garble_shape_share", 0) >= T.garble_shape
                    or any(i.severity == "severe" for i in out))
        add("few_known_words", rel < T.known_words[1] and evidence,
            "severe" if rel < T.known_words[0] and not (other_lang and sure_ocr) else "moderate", rel,
            f"Far fewer real {s.lang} words than correct text has: garbled, the wrong OCR model, or a language "
            "without a word list.", repairable=False)
        add("unknown_language", rel < T.known_words[1] and not evidence, "moderate", rel,
            f"The text does not match any word list (nearest: {s.lang}): a language TrueGlyph has no list for, "
            "or unusual text. Checked by script rules only; pass the language if you know it.", repairable=False)
    if "ocr_confidence" in m:
        c = m["ocr_confidence"]
        add("ocr_low_confidence", c < T.ocr_confidence[1], "severe" if c < T.ocr_confidence[0] else "moderate",
            c, f"OCR is unsure of what it read (mean word confidence {c:.0f}/100).", repairable=False)
    return out


# Issues that mean the glyphs themselves were misread outlive any repair: no repair brings the real letters back, and
# repairs can hide the evidence (lost-glyph markers are deleted; reordering vowel signs made a Tamil layer's vowel
# clashes vanish and the garbage passed as 'high'). Measurements a repair can truly fix are judged again (a Hindi page
# whose doubled vowel signs were all repaired kept a stale 'few known words' and was rated medium).
CARRIED = {"lost_glyphs", "vowel_clash", "mixed_script_garble", "symbol_garble"}


def assess(text: str, page: PageInfo | None = None, lang: str | None = None, *, lasting: list | None = None,
           ocr_confidence: float | None = None) -> Assessment:
    """Assess one page of extracted text. `lasting`: the issues found before repair; those whose evidence the repair
    deletes (lost-glyph markers) are carried over, everything else is judged again on the repaired text;
    `ocr_confidence` is Tesseract's mean word confidence when the text came from OCR."""
    s = measure(text, page, lang)
    m = s.metrics
    if ocr_confidence is not None:
        m["ocr_confidence"] = round(ocr_confidence, 1)
    issues = issues_from(s) + [i for i in (lasting or []) if i.code in CARRIED]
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
    elif page is None and not text.strip():  # bare text to check, and nothing in it (a page knows if it is blank)
        trust = "none"
        issues.append(Issue("no_text", "severe", 0, "There is no text to check.", False))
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
    # Only word lists with frequencies rank readings: the bundled dictionaries also hold word fragments, so a reading
    # full of split words scored higher than the intact one (Kannada: 0.565 vs 0.531 known, and no split detected).
    # The bundled lists still drive detection (issues, trust).
    ranked = lexicon.has_frequencies(m.get("lang_used"))
    pen = (m.get("junk_per_k", 0) / 20 + m.get("presentation_share", 0) * 3 + m.get("orphan_mark_share", 0) * 6
           + m.get("doubled_sign_per_k", 0) / 40 + m.get("vowel_clash_per_k", 0) / 20
           + m.get("cluster_errors_per_k", 0) / 20
           + m.get("prebase_misorder_per_k", 0) / 30 + m.get("mixed_script_token_share", 0) * 4
           + m.get("cjk_short_line_share", 0) + m.get("cjk_spaced_per_k", 0) / 400
           + m.get("wrap_breaks_per_k", 0) / 150 + (m.get("split_word_rate", 0) * 4 if ranked else 0)
           + max(0.0, m.get("lexicon_validity_reversed", 0) - m.get("lexicon_validity", 0)) * 2)
    q = max(0.0, 1.0 - pen)
    if "lexicon_validity" in m and ranked:
        q *= 0.5 + 0.5 * min(1.0, m["lexicon_validity"] / CLEAN_COVERAGE.get(m.get("lang_used", ""), 0.9))
    if "ocr_confidence" in m:
        q *= 0.5 + 0.5 * m["ocr_confidence"] / 100
    return round(q, 4)
