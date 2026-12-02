"""Build the word lists bundled for languages that wordfreq does not cover, from the dictionaries inside Tesseract's
models (Apache-2.0; tessdata_fast and tessdata_best hold identical dictionaries), and the character-trigram profiles
lexicon.py uses to tell which language a text is in. Needs Tesseract's combine_tessdata and dawg2wordlist tools;
missing models are downloaded from tessdata_fast. Profiles for wordfreq's languages need wordfreq installed.

    python bench/wordlists.py [path/to/tessdata]     # -> src/trueglyph/wordlists/<lang>.txt.xz, profiles.json.xz

Thai, Lao, Khmer and Burmese are written without spaces; their lists are used by segmenting the text (lexicon.py).
"""
import json
import lzma
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

from trueglyph import lexicon
from trueglyph.languages import LANGUAGES
from trueglyph.lexicon import canon  # stored in the form lookups use

HERE = Path(__file__).parent
OUT = HERE.parent / "src" / "trueglyph" / "wordlists"
FAST = HERE / "data" / "tessdata_fast"
CAP = 250_000
CALIBRATED = {"mr", "ne", "ml", "kn", "te", "si", "gu", "pa", "or", "am", "ka", "hy", "as", "th", "lo", "km", "my"}
# every language with a Tesseract model and no wordfreq list, except Tibetan/Dzongkha (dictionary entries span
# syllable separators, which the tokenizer splits on)
MODELS = {code: lang.ocr for code, lang in LANGUAGES.items()
          if lang.ocr and "+" not in lang.ocr and code not in lexicon._LANGS and lang.script != "Tibetan"
          and code not in ("ja", "zh", "ko", "chr", "tt")}  # chr, tt: their dictionaries cover 0% of clean UDHR text


def tool(name):
    found = shutil.which(name) or next((str(p) for p in [Path(r"C:\Program Files\Tesseract-OCR") / f"{name}.exe"]
                                        if p.exists()), None)
    if not found:
        sys.exit(f"{name} not found: install Tesseract with its training tools")
    return found


def model_file(tessdata: Path, model: str) -> Path | None:
    for p in (tessdata / f"{model}.traineddata", FAST / f"{model}.traineddata"):
        if p.exists():
            return p
    FAST.mkdir(parents=True, exist_ok=True)
    url = f"https://github.com/tesseract-ocr/tessdata_fast/raw/main/{model}.traineddata"
    try:
        data = urllib.request.urlopen(url, timeout=120).read()
    except Exception as e:
        print(f"{model}: download failed ({e})")
        return None
    (FAST / f"{model}.traineddata").write_bytes(data)
    return FAST / f"{model}.traineddata"


def profile(weighted_words) -> dict:
    """Top character trigrams of a language's words (word edges marked by spaces), as weights summing to 1."""
    grams = Counter()
    for word, weight in weighted_words:
        for token in lexicon.tokens(word.lower()):  # the same tokens lexicon.similarity sees in text
            w = f" {token} "
            for i in range(len(w) - 2):
                grams[w[i:i + 3]] += weight
    top = grams.most_common(lexicon.PROFILE_SIZE)
    total = sum(n for _, n in top) or 1
    return {g: round(n / total, 6) for g, n in top}


def main(tessdata: Path):
    combine, dawg2wordlist = tool("combine_tessdata"), tool("dawg2wordlist")
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, model in MODELS.items():
        src = model_file(tessdata, model)
        if not src:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            prefix = str(Path(tmp) / model) + "."
            subprocess.run([combine, "-u", str(src), prefix], capture_output=True, check=True)
            words = Path(tmp) / "words.txt"
            if not Path(prefix + "lstm-word-dawg").exists():
                print(f"{lang}: model has no dictionary, skipped")
                continue
            subprocess.run([dawg2wordlist, prefix + "lstm-unicharset", prefix + "lstm-word-dawg", str(words)],
                           capture_output=True, check=True)
            # only letters and marks: the dictionaries hold training-text artifacts such as 'ਹੈ।ਇਸ' (two words
            # joined across a sentence end), which made the split-word repair glue sentences together
            entries = {canon(w) for w in words.read_text(encoding="utf-8").split()}
            kept = sorted(w for w in entries if all(unicodedata.category(c)[0] in "LM" for c in w))
        if len(kept) > CAP and lang not in CALIBRATED:  # keep the wheel small: shortest (most common) forms
            kept = sorted(sorted(kept, key=lambda w: (len(w), w))[:CAP])
        if len(kept) < 1000:
            print(f"{lang}: only {len(kept)} words, skipped")
            continue
        (OUT / f"{lang}.txt.xz").write_bytes(lzma.compress(("\n".join(kept) + "\n").encode("utf-8"), preset=9))
        print(f"{lang}: {len(kept)} words")

    # trigram profiles: wordfreq languages weighted by frequency, bundled lists uniformly
    import wordfreq
    profiles = {}
    for lang in sorted(lexicon._LANGS - lexicon._NO_TOKENIZER):
        profiles[lang] = profile((w, wordfreq.word_frequency(w, lang, wordlist="best"))
                                 for w in wordfreq.top_n_list(lang, 20000, wordlist="best"))
    for f in sorted(OUT.glob("*.txt.xz")):
        lang = f.name.split(".")[0]
        if lang not in profiles:
            profiles[lang] = profile((w, 1) for w in lexicon._bundled.__wrapped__(lang))
    (OUT / "profiles.json.xz").write_bytes(lzma.compress(json.dumps(profiles, ensure_ascii=False).encode("utf-8"),
                                                         preset=9))
    print(f"profiles: {len(profiles)} languages")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / ".tessdata")
