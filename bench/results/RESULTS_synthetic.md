## synthetic: 30 documents

| Reader | Mean quality | Worst document | Documents ≥ 0.90 |
|---|---|---|---|
| pymupdf | 0.875 | 0.000 | 23/30 |
| pdfminer | 0.610 | 0.000 | 11/30 |
| docling-parse | 0.814 | 0.000 | 16/30 |
| pypdf | 0.673 | 0.000 | 13/30 |
| pymupdf+repair | 0.970 | 0.627 | 28/30 |
| pdfminer+repair | 0.830 | 0.285 | 16/30 |
| docling-parse+repair | 0.890 | 0.245 | 21/30 |
| pypdf+repair | 0.853 | 0.328 | 18/30 |
| trueglyph | 0.978 | 0.714 | 29/30 |

Best single engine: **pymupdf**. Per document:

| Document | pymupdf | pdfminer | docling-parse | pypdf | TrueGlyph | trust |
|---|---|---|---|---|---|---|
| amh | 1.000 | 0.989 | 1.000 | 0.989 | **1.000** | high |
| arb | 0.876 | 0.006 | 0.961 | 0.103 | **0.961** | high |
| ben | 0.885 | 0.341 | 0.793 | 0.350 | **0.969** | high |
| cmn_hans | 0.994 | 0.994 | 0.992 | 0.994 | **1.000** | medium |
| cmn_hant_vert | 0.000 | 0.000 | 0.000 | 0.000 | **0.972** | high |
| deu | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | high |
| ell | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | high |
| eng | 1.000 | 1.000 | 0.997 | 1.000 | **1.000** | high |
| guj | 0.928 | 0.725 | 0.651 | 0.803 | **0.995** | high |
| heb | 1.000 | 0.019 | 1.000 | 1.000 | **1.000** | high |
| hin | 0.879 | 0.627 | 0.799 | 0.660 | **0.979** | high |
| hye | 1.000 | 0.965 | 1.000 | 0.965 | **1.000** | high |
| jpn | 0.993 | 0.862 | 0.993 | 0.862 | **1.000** | high |
| jpn_vert | 0.006 | 0.000 | 0.006 | 0.011 | **0.980** | high |
| kan | 0.933 | 0.287 | 0.862 | 0.354 | **0.992** | high |
| kat | 0.993 | 0.993 | 0.993 | 0.993 | **0.993** | high |
| khm | 0.961 | 0.556 | 0.938 | 0.548 | **0.985** | medium |
| kor | 0.956 | 0.956 | 0.956 | 0.956 | **0.956** | high |
| lao | 0.997 | 0.865 | 0.868 | 0.975 | **0.999** | high |
| mal | 0.447 | 0.225 | 0.714 | 0.225 | **0.714** | high |
| mar | 0.774 | 0.534 | 0.609 | 0.582 | **0.995** | low |
| mya | 0.964 | 0.606 | 0.824 | 0.609 | **0.998** | high |
| nep | 0.930 | 0.600 | 0.835 | 0.625 | **0.973** | medium |
| pan | 0.925 | 0.654 | 0.654 | 0.756 | **1.000** | high |
| pes | 0.929 | 0.098 | 0.935 | 0.209 | **0.942** | high |
| rus | 0.995 | 0.995 | 0.995 | 0.995 | **0.995** | high |
| tam | 0.985 | 0.474 | 0.245 | 0.579 | **0.970** | high |
| tha | 0.997 | 0.926 | 0.880 | 0.933 | **0.999** | medium |
| urd | 0.906 | 0.008 | 0.909 | 0.106 | **0.969** | high |
| vie | 1.000 | 1.000 | 1.000 | 1.000 | **1.000** | high |

### What each trust level means in practice (raw engine readings, judged without the reference)

| Trust assigned | Readings | Mean true quality | Lowest | Share below 0.90 |
|---|---|---|---|---|
| high | 42 | 0.978 | 0.714 | 5% |
| medium | 13 | 0.952 | 0.651 | 15% |
| low | 65 | 0.549 | 0.000 | 82% |

### Does the trust level flag damaged readings? (no reference text used)

- Damaged readings (quality < 0.9): 57; flagged as not-high: **55** (96%)
- Badly damaged (quality < 0.5): 24; flagged: **24**
- Intact readings (quality ≥ 0.9): 63; wrongly flagged: **23** (37%)

Missed damaged readings:
- kan / docling-parse: quality 0.862, trust high
- mal / docling-parse: quality 0.714, trust high

Intact readings flagged anyway:
- amh / pdfminer: quality 0.989, trust low
- amh / pypdf: quality 0.989, trust low
- cmn_hans / pymupdf: quality 0.994, trust medium
- cmn_hans / pdfminer: quality 0.994, trust medium
- cmn_hans / docling-parse: quality 0.992, trust medium
- cmn_hans / pypdf: quality 0.994, trust medium
- guj / pymupdf: quality 0.928, trust low
- jpn / pymupdf: quality 0.993, trust medium
- jpn / docling-parse: quality 0.993, trust medium
- kan / pymupdf: quality 0.933, trust low
- khm / pymupdf: quality 0.961, trust low
- khm / docling-parse: quality 0.938, trust low
- lao / pymupdf: quality 0.997, trust medium
- lao / pypdf: quality 0.975, trust medium
- mya / pymupdf: quality 0.964, trust low
- nep / pymupdf: quality 0.930, trust low
- pan / pymupdf: quality 0.925, trust low
- pes / pymupdf: quality 0.929, trust medium
- tam / pymupdf: quality 0.985, trust medium
- tha / pymupdf: quality 0.997, trust medium
- tha / pdfminer: quality 0.926, trust low
- tha / pypdf: quality 0.933, trust low
- urd / pymupdf: quality 0.906, trust low
