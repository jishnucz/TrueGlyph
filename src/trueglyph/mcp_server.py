"""MCP server: gives any MCP-capable agent (Claude Code, Claude Desktop, OpenClaw, Cursor...) two tools.

    read_pdf(path, lang?, pages?, ocr?)   best text per page + trust level, issues and repairs
    check_text(text, lang?, repair?)      assess text that came from any other extractor

Run:  trueglyph-mcp            (stdio)   or   python -m trueglyph.mcp_server
"""
import json

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as Server
except ImportError:  # 1.x
    try:
        from mcp.server.fastmcp import FastMCP as Server
    except ImportError:
        raise SystemExit('The MCP server needs the MCP SDK: pip install "trueglyph[mcp]" '
                         '(or run it without installing: uvx --from "trueglyph[all]" trueglyph-mcp)') from None

from .assess import assess
from .guard import Reader
from .repair import repair

GUIDE = ("High means the checks that ran detected no issue. Medium means review the reported warnings. "
         "Verify exact quotes against the PDF even at high trust. Do not quote or index low-trust pages or pages "
         "with no usable text. The checks field indicates whether word-list checks ran.")

mcp = Server("trueglyph", instructions="Use read_pdf to extract PDF text and check for damage. Use check_text to "
             "assess text from other extractors. " + GUIDE)


@mcp.tool()
def read_pdf(path: str, lang: str | None = None, pages: list[int] | None = None, ocr: bool = True) -> str:
    """Read a PDF and return the most faithful text for each page, with a trust level, the problems found and the
    repairs made. Use this instead of a plain PDF-to-text tool whenever the document may contain non-Latin
    scripts (Indic, Thai, Arabic, Hebrew, Chinese, Japanese...), scans, or unusual fonts. `lang` is an optional
    ISO 639-1 hint such as 'hi', 'ta', 'th', 'ar', 'ja'."""
    result = Reader(ocr=ocr, lang=lang).read(path, pages)
    out = result.to_dict()
    out["guide"] = GUIDE
    return json.dumps(out, ensure_ascii=False)


@mcp.tool()
def check_text(text: str, lang: str | None = None, repair_text: bool = False) -> str:
    """Check text that was extracted by any other tool (a PDF loader, a RAG chunk, OCR output) for silent
    damage: lost glyphs, split words, vowel signs out of order, reversed right-to-left text, presentation-form
    glyph codes, CJK split one character per line. Optionally returns a repaired version."""
    a = assess(text, lang=lang)
    out = {"trust": a.trust, "script": a.script, "lang": a.lang, "checks": a.checks,
           "issues": [vars(i) for i in a.issues], "guide": GUIDE}
    if repair_text:
        r = repair(text, lang)
        out.update(repairs=r.applied, repaired_trust=assess(r.text, lang=lang, lasting=a.issues).trust,
                   text=r.text)
    return json.dumps(out, ensure_ascii=False)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
