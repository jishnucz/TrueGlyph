---
license: cc-by-4.0
language: [en, de, ru, el, vi, hi, mr, ne, bn, pa, gu, ta, kn, ml, th, lo, km, my, am, ka, hy, ar, ur, fa, he, ja, zh, ko]
task_categories: [text-generation]
tags: [pdf, text-extraction, ocr, multilingual, rag, benchmark, unicode]
pretty_name: Multi-script PDF text-extraction fidelity
---

# Multi-script PDF text-extraction fidelity

Does the text you extract from a PDF match what is printed? This benchmark measures it for **24 scripts**, with
known ground truth.

- **synthetic/**: the Universal Declaration of Human Rights in 30 languages (Unicode UDHR corpus), rendered to PDF by
  Chromium, including vertical Japanese and Traditional Chinese and four right-to-left languages. Each PDF comes with
  its exact source text.
- **real/**: 32 PDFs of the same declaration as published by the UN Human Rights Office, produced over decades with
  ~20 different tools (Acrobat Distiller 3–10, Word 2007–365, PDFlib, Ghostscript, Skia, ABBYY); 11 are scans
  without a text layer, several use pre-Unicode fonts.
- **results/**: per-document scores of pypdf, pdfminer.six, docling-parse, PyMuPDF and TrueGlyph.

## Metric

The share of the text a search index would see intact: multiset word F1 for scripts written with spaces,
adjacent-character-pair F1 for scripts without (Thai, Lao, Khmer, Burmese, Chinese, Japanese). See
`bench/metrics.py`.

## Known caveats

- Real-world references are the Unicode UDHR texts; some translations differ from the UN PDF versions (Armenian
  scores 0.64 for every reader), and PDFs include headers and page numbers. Compare readers with each other.
- The Unicode UDHR Tamil text itself contains a few vowel signs in visual order.

## Reproduce

`python bench/build.py && python bench/realset.py && python bench/extract_all.py && python bench/run.py`
in the TrueGlyph repository.

## Licence

Code: MIT. Benchmark PDFs are derived from the UDHR texts (public domain / UN) and OHCHR publications; the UDHR may be
freely reproduced.
