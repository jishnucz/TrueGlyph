"""LangChain / LlamaIndex loaders: one document per page, trust in metadata, untrusted pages filtered."""
import pymupdf
import pytest


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "d.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Everyone has the right to life, liberty and security of person. " * 3)
    page = doc.new_page()  # an image-only page: no usable text
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
    pix.set_rect(pix.irect, (180, 180, 180))
    page.insert_image(pymupdf.Rect(72, 72, 300, 300), pixmap=pix)
    doc.save(path)
    return path


def test_langchain_loader(pdf):
    pytest.importorskip("langchain_core")
    from glyphguard.integrations import GlyphGuardLoader
    docs = GlyphGuardLoader(str(pdf), ocr=False, min_trust="medium").load()
    assert len(docs) == 1 and docs[0].metadata["trust"] == "high" and docs[0].metadata["page"] == 1
    kept = GlyphGuardLoader(str(pdf), ocr=False, min_trust="medium", keep_untrusted=True).load()
    assert [d.metadata["trust"] for d in kept] == ["high", "none"]
    assert "no_text_layer" in kept[1].metadata["issues"]


def test_llamaindex_reader(pdf):
    pytest.importorskip("llama_index.core")
    from glyphguard.integrations import GlyphGuardReader
    docs = GlyphGuardReader(ocr=False, min_trust="medium").load_data(str(pdf), extra_info={"tenant": "x"})
    assert len(docs) == 1 and docs[0].metadata["trust"] == "high" and docs[0].metadata["tenant"] == "x"
