"""End-to-end MCP check: start the server over stdio with the official client, list tools, call both."""
import asyncio
import json
import sys

import pytest

mcp = pytest.importorskip("mcp")
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402


async def _session(fn, args):
    params = StdioServerParameters(command=sys.executable, args=args)
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        return await fn(s)


@pytest.mark.parametrize("args", [["-m", "trueglyph.mcp_server"], ["-m", "trueglyph.cli", "mcp"]])
def test_mcp_tools(tmp_path, args):
    import pymupdf
    pdf = tmp_path / "a.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Everyone has the right to education. " * 4)
    doc.save(pdf)

    async def run(s):
        tools = {t.name for t in (await s.list_tools()).tools}
        read = await s.call_tool("read_pdf", {"path": str(pdf), "ocr": False})
        check = await s.call_tool("check_text", {"text": "ﺍﻟﺴﻼﻡ ﻋﻠﻴﻜﻢ ﻭﺭﺣﻤﺔ ﺍﻟﻠﻪ", "repair_text": True})
        return tools, json.loads(read.content[0].text), json.loads(check.content[0].text)

    tools, read, check = asyncio.run(_session(run, args))
    assert {"read_pdf", "check_text"} <= tools
    assert read["trust"] == "high" and "right to education" in read["pages"][0]["text"]
    assert check["trust"] == "low" and check["repaired_trust"] == "high"
    assert check["text"].strip() == "السلام عليكم ورحمة الله"
