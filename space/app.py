"""Hugging Face Space: upload a PDF, see per page what a plain extractor returns and what TrueGlyph returns."""
import html

from trueglyph import read
from trueglyph.engines import PyMuPDF, PyPDF

COLOR = {"high": "#2e7d32", "medium": "#b26a00", "low": "#c62828", "none": "#555555"}


def analyze(pdf_path: str, lang: str = "", max_pages: int = 5) -> str:
    if not pdf_path:
        return "Upload a PDF."
    try:
        import pymupdf
        with pymupdf.open(pdf_path) as d:
            count = d.page_count
        result = read(pdf_path, lang=lang or None, pages=list(range(1, min(int(max_pages), count) + 1)))
    except ValueError as e:  # TrueGlyph's own message: password-protected, ...
        return f"<p>{html.escape(str(e))}</p>"
    except Exception:
        return "<p>This file is not a readable PDF (empty or damaged).</p>"
    try:
        plain = PyPDF().pages(pdf_path)       # what most RAG loaders use by default
    except Exception:
        plain = PyMuPDF().pages(pdf_path)
    out = [f"<h2>Document trust: <span style='color:{COLOR[result.trust]}'>{result.trust.upper()}</span></h2>",
           "<p><b>high</b> use it · <b>medium</b> verify exact quotes · <b>low</b> do not quote or index · "
           "<b>none</b> no usable text</p>"]
    for p in result.pages:
        issues = "".join(f"<li>{html.escape(i['message'])}</li>" for i in p.issues) or "<li>none</li>"
        repairs = ", ".join(f"{k} ({v})" for k, v in p.repairs.items()) or "none"
        before = html.escape((plain[p.page - 1] if p.page - 1 < len(plain) else "")[:1500]) or "<i>(no text)</i>"
        out.append(f"""
        <h3>Page {p.page}: <span style='color:{COLOR[p.trust]}'>{p.trust}</span> · {p.script} · via {p.engine}</h3>
        <p>Problems found: <ul>{issues}</ul> Repairs: {repairs}</p>
        <table style='width:100%;table-layout:fixed'><tr><th>Plain extraction (pypdf)</th><th>TrueGlyph</th></tr>
        <tr><td style='vertical-align:top;white-space:pre-wrap'>{before}</td>
            <td style='vertical-align:top;white-space:pre-wrap'>{html.escape(p.text[:1500])}</td></tr></table>""")
    return "\n".join(out)


def ui():
    import gradio as gr
    with gr.Blocks(title="TrueGlyph") as demo:
        gr.Markdown("# TrueGlyph\nCan the text extracted from this PDF be trusted? Works for every script: Hindi, "
                    "Bengali, Tamil, Malayalam, Thai, Khmer, Burmese, Arabic, Urdu, Hebrew, Chinese, Japanese...")
        with gr.Row():
            f = gr.File(label="PDF", file_types=[".pdf"], type="filepath")
            lang = gr.Textbox(label="Language hint (optional, e.g. hi, ta, th, ar, ja)")
            n = gr.Slider(1, 10, value=3, step=1, label="Pages to check")
        btn = gr.Button("Check")
        out = gr.HTML()
        btn.click(analyze, [f, lang, n], out)
    return demo


if __name__ == "__main__":
    ui().launch()
