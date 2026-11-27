"""Drop-in loaders for RAG frameworks. Each page becomes one document whose metadata carries the trust level, so a
pipeline can index only what it can rely on.

LangChain:
    from glyphguard.integrations import GlyphGuardLoader
    docs = GlyphGuardLoader("report.pdf", min_trust="medium").load()

LlamaIndex:
    from glyphguard.integrations import GlyphGuardReader
    docs = GlyphGuardReader(min_trust="medium").load_data("report.pdf")
"""
from collections.abc import Iterator

from .assess import LEVELS
from .guard import Reader


def _pages(path, lang, ocr, min_trust):
    result = Reader(ocr=ocr, lang=lang).read(str(path))
    floor = LEVELS.index(min_trust)
    for p in result.pages:
        meta = {"source": str(path), "page": p.page, "trust": p.trust, "script": p.script, "lang": p.lang,
                "extractor": p.engine, "repairs": ", ".join(p.repairs) or "",
                "issues": "; ".join(i["code"] for i in p.issues)}
        yield p.text, meta, LEVELS.index(p.trust) >= floor


try:
    from langchain_core.document_loaders import BaseLoader
    from langchain_core.documents import Document

    class GlyphGuardLoader(BaseLoader):
        """LangChain document loader. Pages below `min_trust` are skipped (or kept with `keep_untrusted=True`;
        their metadata still says why they are untrusted)."""

        def __init__(self, file_path, lang: str | None = None, ocr: bool = True, min_trust: str = "low",
                     keep_untrusted: bool = False):
            self.file_path, self.lang, self.ocr = file_path, lang, ocr
            self.min_trust, self.keep_untrusted = min_trust, keep_untrusted

        def lazy_load(self) -> Iterator["Document"]:
            for text, meta, ok in _pages(self.file_path, self.lang, self.ocr, self.min_trust):
                if ok or self.keep_untrusted:
                    yield Document(page_content=text, metadata=meta)
except ImportError:  # langchain not installed
    class GlyphGuardLoader:  # type: ignore[no-redef]
        def __init__(self, *a, **k):
            raise ImportError("pip install langchain-core to use GlyphGuardLoader")


try:
    from llama_index.core import Document as LIDocument
    from llama_index.core.readers.base import BaseReader

    class GlyphGuardReader(BaseReader):
        """LlamaIndex reader with the same behaviour as GlyphGuardLoader."""

        def __init__(self, lang: str | None = None, ocr: bool = True, min_trust: str = "low",
                     keep_untrusted: bool = False):
            super().__init__()
            self.lang, self.ocr, self.min_trust, self.keep_untrusted = lang, ocr, min_trust, keep_untrusted

        def load_data(self, file, extra_info: dict | None = None) -> list:
            return [LIDocument(text=text, metadata={**meta, **(extra_info or {})})
                    for text, meta, ok in _pages(file, self.lang, self.ocr, self.min_trust)
                    if ok or self.keep_untrusted]
except ImportError:  # llama-index not installed
    class GlyphGuardReader:  # type: ignore[no-redef]
        def __init__(self, *a, **k):
            raise ImportError("pip install llama-index-core to use GlyphGuardReader")
