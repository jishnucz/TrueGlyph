"""Build the word lists bundled for languages that wordfreq does not cover, from the dictionaries inside Tesseract's
tessdata_best models (Apache-2.0). Needs Tesseract's combine_tessdata and dawg2wordlist tools and the models.

    python bench/wordlists.py [path/to/tessdata]     # -> src/trueglyph/wordlists/<lang>.txt.xz

Thai, Lao, Khmer and Burmese are written without spaces; their lists are used by segmenting the text (lexicon.py).
"""
import lzma
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from trueglyph.lexicon import canon  # stored in the form lookups use

HERE = Path(__file__).parent
OUT = HERE.parent / "src" / "trueglyph" / "wordlists"
MODELS = {"mr": "mar", "ne": "nep", "ml": "mal", "kn": "kan", "te": "tel", "si": "sin", "gu": "guj", "pa": "pan",
          "or": "ori", "am": "amh", "ka": "kat", "hy": "hye", "as": "asm",
          "th": "tha", "lo": "lao", "km": "khm", "my": "mya"}  # written without spaces: used by segmentation


def tool(name):
    found = shutil.which(name) or next((str(p) for p in [Path(r"C:\Program Files\Tesseract-OCR") / f"{name}.exe"]
                                        if p.exists()), None)
    if not found:
        sys.exit(f"{name} not found: install Tesseract with its training tools")
    return found


def main(tessdata: Path):
    combine, dawg2wordlist = tool("combine_tessdata"), tool("dawg2wordlist")
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, model in MODELS.items():
        src = tessdata / f"{model}.traineddata"
        if not src.exists():
            print(f"{lang}: {src} missing, skipped")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            prefix = str(Path(tmp) / model) + "."
            subprocess.run([combine, "-u", str(src), prefix], capture_output=True, check=True)
            words = Path(tmp) / "words.txt"
            subprocess.run([dawg2wordlist, prefix + "lstm-unicharset", prefix + "lstm-word-dawg", str(words)],
                           capture_output=True, check=True)
            # only letters and marks: the dictionaries hold training-text artifacts such as 'ਹੈ।ਇਸ' (two words
            # joined across a sentence end), which made the split-word repair glue sentences together
            entries = {canon(w) for w in words.read_text(encoding="utf-8").split()}
            text = "\n".join(sorted(w for w in entries if all(unicodedata.category(c)[0] in "LM" for c in w))) + "\n"
        (OUT / f"{lang}.txt.xz").write_bytes(lzma.compress(text.encode("utf-8"), preset=9))
        print(f"{lang}: {text.count(chr(10))} words")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / ".tessdata")
