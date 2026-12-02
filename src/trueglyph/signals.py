"""Reference-free signals that extracted text is damaged. Each signal counts something that correctly encoded text
in that script does not (or almost never) contain, so it needs no copy of the original."""
import re
import unicodedata
from dataclasses import dataclass, field

from . import lexicon
from .engines import PageInfo
from .languages import normalize
from .scripts import SCRIPTS, ScriptProfile, is_consonant, profile, script_of

PRESENTATION = re.compile("[יִ-﷿ﹰ-﻿]")          # Arabic/Hebrew presentation forms
JUNK = re.compile(r"[�-\x00-\x08\x0b\x0c\x0e-\x1f]|/gid\d+|GLYPH<|\(cid:\d+\)")  # (cid:N): pdfminer
CJK = "\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef"  # incl. punctuation
# Kangxi radicals and vertical/compatibility forms look like 文 人 、 but are other code points (pypdf, vertical)
CJK_COMPAT = re.compile(r"[\u2f00-\u2fdf\ufe10-\ufe1f\ufe30-\ufe4f]")
LIGATURE = re.compile(r"[ﬀ-ﬆ]")
HIDDEN = re.compile(r"(?<=\w)[­​⁠﻿](?=\w)")
HYPHEN_BREAK = re.compile(r"(\w+)-[ \t]*\n[ \t]*(\w+)")
LETTER_RUN = re.compile(r"(?<!\S)(?:\w ){3,}\w(?!\S)")
CJK_SPACED = re.compile(f"[{CJK}] (?=[{CJK}])")
PUNCT_END = tuple(".,;:!?)]}\"'%»”’।॥။။。、，．！？」』）")


class T:
    """Thresholds. Calibration (bench/calibrate.py): on clean UDHR text in 388 languages every structural signal is
    0 except rare legitimate patterns (Tamil pre-base after non-consonant: max 2.3/k, from source-text errors)."""
    junk = 0.5                 # NUL / U+FFFD / private-use / unmapped-glyph markers per 1000 letters
    presentation = 0.01        # share of letters that are presentation-form glyph codes
    orphan_marks = 0.01        # share of tokens starting with a combining mark
    doubled_signs = 1.0        # identical dependent vowel signs in a row, per 1000 letters
    cluster_errors = 5.0       # Thai/Lao vowels and tone marks without the consonant they belong to, per 1000 letters
    vowel_clash = 1.0          # two different dependent vowels on one consonant (Indic), per 1000 letters
    prebase_misorder = 5.0     # pre-base vowel sign not after a consonant, per 1000 letters
    mixed_script = 0.02        # share of tokens mixing Latin letters into a non-Latin script
    cjk_short_lines = 0.3      # share of CJK lines with <= 2 characters
    cjk_spaced = 20.0          # spaces between two CJK characters, per 1000 letters
    wrap_breaks = 2.0          # line breaks inside words in scripts without spaces, per 1000 letters
    split_words = 0.02         # adjacent fragments that form a known word when joined
    rtl_reversed = 0.2         # word validity gain when lines are reversed
    ligatures = 0.5            # ligature code points (ﬁ ﬂ ﬀ...) per 1000 letters
    hidden_chars = 0.5         # soft hyphens / zero-width characters inside words, per 1000 letters
    hyphen_breaks = 0.005      # words hyphenated across lines that are one known word, per token
    glued_words = 0.003        # long unknown tokens that split into known words, per token
    letter_spaced = 0.002      # letter-spaced words (S U M M A R Y) that are known words, per token
    known_words = (0.5, 0.75)  # severe / moderate below these fractions of the language's clean-text coverage
    garble_shape = 0.25        # share of words shaped like legacy-font garble (see garble_shape)
    ocr_confidence = (60, 75)  # severe / moderate below these mean OCR word confidences


# Share of letters in known words on CLEAN text (UDHR), per language - measured, see README. Agglutinative
# languages (Tamil, Hungarian, Turkish) have long word forms that word lists cover poorly.
CLEAN_COVERAGE = {"en": 1.0, "de": 1.0, "fr": 1.0, "es": 1.0, "it": 1.0, "nl": .99, "pl": 1.0, "tr": .76, "id": .97,
                  "vi": 1.0, "ru": 1.0, "uk": .98, "bg": .92, "el": .93, "he": .96, "ar": .99, "fa": .93, "ur": .95,
                  "hi": .93, "bn": .95, "ta": .48, "mk": .99, "cs": .99, "hu": .73, "fi": .97, "sv": .98, "da": .86,
                  "nb": .99, "ro": .95, "ca": 1.0, "lt": .87, "sk": .84, "sl": .94, "fil": .91, "is": .85,
                  # bundled Tesseract dictionaries (lexicon.py), measured on clean UDHR text
                  "mr": .88, "ne": .86, "ml": .56, "kn": .59, "gu": .88, "pa": .93, "am": .95, "ka": .94, "hy": .92,
                  # no clean text at hand: set low like Kannada/Malayalam, so they flag garble but never clean text
                  "te": .6, "si": .6, "or": .6, "as": .6,
                  # scripts without spaces: share of letters covered by dictionary words of 3+ characters
                  "th": .89, "lo": .97, "km": .98, "my": .97,
                  # added with the full language table: lowest coverage on clean UDHR text in the list's script
                  "af": 1.0, "az": .85, "be": .83, "br": .68, "bs": .95, "ceb": .34, "co": .94, "cy": .97, "dv": .82,
                  "eo": .7, "et": .91, "eu": .65, "fo": .87, "ga": .83, "gd": .96, "gl": .94, "hr": .64, "ht": .91,
                  "jv": .96, "kk": .65, "ky": .34, "la": .79, "lb": .97, "lv": .89, "mi": .97, "mn": .96, "mt": .98,
                  "ps": 1.0, "pt": .99, "qu": .59, "sa": .24, "sq": 1.0, "sr": .94, "su": .97, "sw": .92, "tg": .95,
                  "ti": .25, "to": .89, "ug": .83, "uz": .57, "yi": .61, "yo": .3,
                  # no clean text at hand: conservative
                  "fy": .6, "grc": .6, "iu": .6, "ku": .6, "ms": .6, "oc": .6, "sd": .6, "sh": .6, "syr": .6}


INDIC = {"Devanagari", "Bengali", "Gurmukhi", "Gujarati", "Oriya", "Tamil", "Telugu", "Kannada", "Malayalam",
         "Sinhala"}


MARK_SCRIPTS = INDIC | {"Thai", "Lao", "Khmer", "Myanmar"}


def repeated_marks(text: str):
    """Yield (start, length) of a mark sequence that is immediately repeated within one letter's marks, in scripts
    where that cannot happen (a consonant takes one vowel sign, one anusvara...)."""
    i, n = 0, len(text)
    while i < n:
        if _is_mark(text[i]):
            j = i
            while j < n and _is_mark(text[j]):
                j += 1
            run = text[i:j]
            if script_of(run[0]) in MARK_SCRIPTS:
                for size in range(1, len(run) // 2 + 1):
                    k = next((k for k in range(len(run) - 2 * size + 1)
                              if run[k:k + size] == run[k + size:k + 2 * size]), None)
                    if k is not None:
                        yield i + k, size
                        break
            i = j
        else:
            i += 1


# Thai spelling (Lao is the same layout, 0x80 higher): a leading vowel needs a consonant after it; an above/below
# vowel, a tone mark or sara am needs a consonant (or a vowel) before it.
_CONS = {chr(c) for c in range(0x0E01, 0x0E2F)} | {"฼"}  # + Lao subscript lo (part of its consonant)
_LEAD = set("เแโใไ")
_ABOVE = set("ัิีึืฺุู฻็ํ")
_TONE = set("่้๊๋์")


def cluster_errors(text: str) -> int:
    """Thai/Lao spelling impossibilities. Clean UDHR Thai and Lao: 0; noisy Thai scans read by the Thai model: <= 2
    per 1000 letters; the Thai model reading Burmese or Urdu: 11-37 (bench/results/raw/ocr_tsv)."""
    t = "".join(chr(ord(c) - 0x80) if "຀" <= c <= "໿" else c for c in text)
    t = t.replace("๜", "ห").replace("๝", "ห")  # Lao ໜ ໝ are consonants
    bad = 0
    for i, c in enumerate(t):
        p, q = (t[i - 1] if i else " "), (t[i + 1] if i + 1 < len(t) else " ")
        if (c in _LEAD and q not in _CONS) or (c in _ABOVE and p not in _CONS) or                 (c in _TONE and p not in _CONS | _ABOVE) or (c == "ำ" and p not in _CONS | _TONE):
            bad += 1
    return bad


def _is_mark(ch: str) -> bool:
    return unicodedata.category(ch) in ("Mn", "Mc", "Me")


def _dependent_vowel(ch: str) -> bool:
    """Indic/Southeast-Asian dependent vowel sign (a mark that is not a virama, nukta or nasal sign)."""
    if not _is_mark(ch):
        return False
    name = unicodedata.name(ch, "")
    return "VOWEL SIGN" in name or "AU LENGTH MARK" in name


@dataclass
class Signals:
    profile: ScriptProfile
    lang: str | None = None
    metrics: dict = field(default_factory=dict)


def measure(text: str, page: PageInfo | None = None, lang: str | None = None) -> Signals:
    text = unicodedata.normalize("NFC", text)
    lang = normalize(lang)
    prof = profile(text)
    s = SCRIPTS.get(prof.main, SCRIPTS["Other"])
    m: dict = {"letters": prof.letters, "main_script": prof.main, "script_share": round(prof.share, 3)}
    if lang:
        m["lang_hinted"] = True
    if page is not None:
        m["page_images"], m["page_drawings"] = page.images, page.drawings
    per_k = 1000 / max(prof.letters, 1)
    toks = text.split()

    m["junk_per_k"] = len(JUNK.findall(text)) * per_k
    # dingbats / private-use / symbol codes where letters should be (an old Hebrew font came out as ✿✠✑✭)
    visible = [c for c in text if not c.isspace()]
    symbols = sum(1 for c in visible if unicodedata.category(c) in ("So", "Co"))
    m["symbol_share"] = symbols / max(len(visible), 1)
    m["garble_shape_share"] = garble_shape(text)
    m["symbols"] = symbols
    m["ligatures_per_k"] = len(LIGATURE.findall(text)) * per_k
    m["cjk_compat_per_k"] = len(CJK_COMPAT.findall(text)) * per_k
    m["hidden_chars_per_k"] = len(HIDDEN.findall(text)) * per_k
    m["presentation_share"] = len(PRESENTATION.findall(text)) / max(prof.letters, 1)

    # tokens that begin with a combining mark: a mark always follows the letter it belongs to
    starts = [t for t in toks if t and _is_mark(t[0]) and script_of(t[0]) not in (None, "Latin", "Greek",
                                                                                  "Cyrillic", "Other")]
    m["orphan_mark_share"] = len(starts) / max(len(toks), 1)

    # a letter's marks repeated (ാാ, ംം, ുംും): never in correct text; two different vowel signs on one consonant
    doubled = sum(1 for _ in repeated_marks(text))
    mixed = 0
    for a, b in zip(text, text[1:]):
        if a != b and _dependent_vowel(a) and _dependent_vowel(b) and script_of(a) == script_of(b) in INDIC \
                and unicodedata.normalize("NFC", a + b) == a + b:  # pairs that compose (two-part vowels) are fine
            mixed += 1
    m["doubled_sign_per_k"] = doubled * per_k
    m["vowel_clash_per_k"] = mixed * per_k

    # a pre-base vowel sign (e.g. Devanagari ि) is stored after its consonant; after anything else it is misordered
    if s.prebase:
        bad = 0
        for i, ch in enumerate(text):
            if ch in s.prebase:
                j = i - 1
                while j >= 0 and unicodedata.name(text[j], "").endswith("NUKTA"):
                    j -= 1
                if j < 0 or not is_consonant(text[j], s):
                    bad += 1
        m["prebase_misorder_per_k"] = bad * per_k

    if prof.main in ("Thai", "Lao"):
        m["cluster_errors_per_k"] = cluster_errors(text) * per_k

    # tokens mixing Latin letters with the page's non-Latin script: typical of broken legacy-font mappings. Not in
    # CJK/Korean, where Latin inside words is normal ('第217A(III)号', 'UN의') and unspaced text makes long tokens.
    if prof.main not in ("Latin", "Cyrillic", "Greek", "Armenian", "Georgian", "None", "Other", "Hangul")             and not prof.cjk:
        mixed_tok = [t for t in toks if any(script_of(c) == "Latin" for c in t) and
                     any(script_of(c) == prof.main for c in t)]
        m["mixed_script_token_share"] = len(mixed_tok) / max(len(toks), 1)

    # CJK split one character per line, or a space between every character (vertical text, docling)
    if prof.cjk:
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        m["cjk_short_line_share"] = sum(1 for l in lines if len(l) <= 2) / max(len(lines), 1)
        m["cjk_spaced_per_k"] = len(CJK_SPACED.findall(text)) * per_k

    # scripts without spaces: a line break between two letters splits a word for any downstream tokenizer
    if not s.spaced or prof.cjk:
        breaks = 0
        for match in re.finditer(r"\S(\n)\S", text):
            a, b = text[match.start()], text[match.end() - 1]
            if script_of(a) == prof.main and script_of(b) == prof.main and not a.endswith(PUNCT_END):
                breaks += 1
        m["wrap_breaks_per_k"] = breaks * per_k

    # word-list checks (only where a list exists for the language)
    if lang is None and s.languages:
        lang, _ = lexicon.best_language(text, s.languages)
    if lexicon.supported(lang):
        v = lexicon.validity(text, lang)
        if v is not None:
            m["lexicon_validity"], m["lang_used"] = v, lang
            m["lang_similarity"] = round(lexicon.similarity(text[:3000], lang), 3)
            if s.rtl:  # visual-order extraction reverses each line; reversed text then has far fewer real words
                rev = "\n".join(l[::-1] for l in text.splitlines())
                m["lexicon_validity_reversed"] = lexicon.validity(rev, lang) or 0.0
            if lang in lexicon.SEGMENTED:  # spaces separate phrases, not words: the checks below do not apply
                return Signals(prof, lang, m)
            m["split_word_rate"] = _split_rate(text, lang)
            n_tok = max(len(toks), 1)
            m["hyphen_break_rate"] = len(hyphen_breaks(text, lang)) / n_tok
            m["glued_word_rate"] = sum(1 for t in set(lexicon.tokens(text)) if split_glued(t, lang)) / n_tok
            m["letter_spaced_rate"] = len(letter_spaced(text, lang)) / n_tok
    return Signals(prof, lang if lexicon.supported(lang) else None, m)


# inside a word these never occur in real orthographies; ':' (vowel length), '´' and quote-like letters do
_GARBLE_CATS = {"Nd", "Sm", "Sc", "So", "Ps", "Pe"}


def garble_shape(text: str) -> float:
    """Share of words shaped like legacy-font garble: a capital after a small letter inside the word
    ('esckþIRbkas') or a digit, bracket, comma or symbol between its letters (',fh,fhjcekb', 'cbylbcc7'). Measured:
    clean UDHR text in 310 Latin-script languages <= 0.05; technical English (S2E, AdaQ, ProbFaS, Qwen3) <= 0.23
    on 614 arXiv pages; legacy-font readings 0.30-0.98."""
    words = [w.strip(".,;:!?()[]{}\"'«»“”„<>") for w in text.split()]
    words = [w for w in words if sum(c.isalpha() for c in w) >= 2]
    if not words:
        return 0.0
    odd = 0
    for w in words:
        if w.isalpha() and (w.islower() or w.istitle() or w.isupper()):  # ordinary words: the common case, fast
            continue
        flip = any(a.islower() and b.isupper() for a, b in zip(w, w[1:]))
        inner = any(unicodedata.category(c) in _GARBLE_CATS or c in ",;" for c in w[1:-1])
        odd += flip or inner
    return odd / len(words)


def _split_rate(text: str, lang: str) -> float:
    """Share of adjacent token pairs where one part is not a word but the two joined are a known word."""
    toks = [t for t in text.split() if t]
    pairs = hits = 0
    for a, b in zip(toks, toks[1:]):
        if not (a[-1:].isalpha() or _is_mark(a[-1:] or " ")) or not (b[:1].isalpha() or _is_mark(b[:1] or " ")):
            continue
        pairs += 1
        za, zb = lexicon.zipf(a.lower(), lang), lexicon.zipf(b.lower(), lang)
        if min(za, zb) < 1.0 and lexicon.zipf((a + b).lower(), lang) >= 2.0:
            hits += 1
    return hits / max(pairs, 1)


def hyphen_breaks(text: str, lang: str) -> list:
    """Words hyphenated across a line break that are one known word when joined ('infor-' + 'mation')."""
    out = []
    for m in HYPHEN_BREAK.finditer(text):
        a, b = m.group(1), m.group(2)
        joined = (a + b).lower()
        zj = lexicon.zipf(joined, lang)
        # a common joined word decides (wordfreq scores 'ex-act' by its frequent parts); otherwise the joined form
        # must beat the hyphenated one. Measured on 24 arXiv papers: sampled joins all correct.
        if b[:1].islower() and (zj >= 3.0 or (zj >= 2.0 and zj > lexicon.zipf(f"{a}-{b}".lower(), lang))):
            out.append(m)
    return out


# Languages that do not build long closed compounds. In German, Dutch, Finnish, Swedish, Hungarian, Turkish... a long
# word missing from the word list is normal ('Donaudampfschifffahrt'), so glued-word detection would damage text.
NO_COMPOUNDS = {"en", "fr", "es", "it", "pt", "ca", "ro", "id", "ms", "fil", "vi"}


def split_glued(token: str, lang: str) -> list | None:
    """Split an unknown token of 12+ letters into 2-4 known words (each zipf >= 3.5), e.g. 'thequickbrownfox'.
    Returns the parts, or None. Prefers the split with the fewest, most frequent words."""
    t = token
    low = t.lower()
    # Measured on arXiv: long unknown tokens are mostly names, terms and identifiers (Gilitschenski, backpropagate,
    # FlashAttention). Real glued text is several everyday words including a function word ('Inthispaperwe...').
    if lang not in NO_COMPOUNDS or len(low) < 15 or not low.isalpha() or lexicon.zipf(low, lang) > 0:
        return None
    if any(c.isupper() for c in t[1:]):  # CamelCase / ALLCAPS: identifiers and product names
        return None
    # Most probable segmentation (unigram model: log10 P(word) = zipf - 9), Viterbi over pieces of 1-20 letters.
    best = [0.0] + [float("-inf")] * len(low)
    back = [0] * (len(low) + 1)
    for i in range(1, len(low) + 1):
        for j in range(max(0, i - 20), i):
            piece = low[j:i]
            zp = lexicon.zipf(piece, lang)
            if zp <= 0 or (len(piece) == 1 and piece not in ("a", "i")):
                continue
            score = best[j] + zp - 9
            if score > best[i]:
                best[i], back[i] = score, j
    if best[-1] == float("-inf"):
        return None
    cuts, i = [], len(low)
    while i > 0:
        cuts.append((back[i], i))
        i = back[i]
    parts = [t[a:b] for a, b in reversed(cuts)]
    func = lambda p: lexicon.zipf(p.lower(), lang) >= 5.5  # the, of, in, we, a, is...
    if len(parts) < 3 or not any(func(p) for p in parts):
        return None
    if any(len(p) <= 2 and not func(p) for p in parts):  # 'st', 'ab', 'hi' fragments: not a real split
        return None
    if any(lexicon.zipf(p.lower(), lang) < 3.0 for p in parts):  # rare pieces: a name ('Adithya|vair|a|van')
        return None
    return parts


def letter_spaced(text: str, lang: str) -> list:
    """Runs like 'S U M M A R Y' that are a known word once the spaces are removed."""
    return [m for m in LETTER_RUN.finditer(text) if lexicon.zipf(m.group().replace(" ", "").lower(), lang) >= 2.5]
