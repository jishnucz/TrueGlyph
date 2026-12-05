"""Hugging Face Space: upload a PDF, see per page what a plain extractor returns and what TrueGlyph returns."""
import html
from importlib.resources import as_file, files

from trueglyph import read
from trueglyph.engines import PyMuPDF, PyPDF

COLOR = {"high": "#2e7d32", "medium": "#b26a00", "low": "#c62828", "none": "#555555"}


def analyze(pdf_path: str, lang: str = "", max_pages: int = 5, *, ocr: bool = True) -> str:
    if not pdf_path:
        return "Upload a PDF."
    try:
        import pymupdf
        with pymupdf.open(pdf_path) as d:
            count = d.page_count
        pages = list(range(1, min(int(max_pages), count) + 1))
        result = read(pdf_path, lang=lang or None, pages=pages, ocr=ocr)
    except ValueError as e:  # TrueGlyph's own message: password-protected, ...
        return f"<p>{html.escape(str(e))}</p>"
    except Exception:
        return "<p>This file is not a readable PDF (empty or damaged).</p>"
    try:
        plain = PyPDF().pages(pdf_path)
        baseline = "pypdf"
    except Exception:
        plain = PyMuPDF().pages(pdf_path)
        baseline = "PyMuPDF"
    out = [
        (f"<h2><span style='color:{COLOR[result.trust]}'>{result.trust.upper()}</span> "
         f"trust across {len(result.pages)} of {count} pages</h2>"),
        ("<p><b>high</b> no issue detected · <b>medium</b> review warning · "
         "<b>low</b> do not quote or index · <b>none</b> no usable text</p>"),
    ]
    for p in result.pages:
        issues = "".join(f"<li>{html.escape(i['message'])}</li>" for i in p.issues) or "<li>none</li>"
        repairs = ", ".join(f"{k} ({v})" for k, v in p.repairs.items()) or "none"
        before = html.escape((plain[p.page - 1] if p.page - 1 < len(plain) else "")[:1500]) or "<i>(no text)</i>"
        out.append(f"""
        <h3>Page {p.page}: <span style='color:{COLOR[p.trust]}'>{p.trust}</span> · {p.script} · via {p.engine}</h3>
        <p>Problems found</p><ul>{issues}</ul><p>Repairs: {repairs}</p>
        <table style='width:100%;table-layout:fixed'><tr><th>Plain extraction ({baseline})</th><th>TrueGlyph</th></tr>
        <tr><td dir='auto' style='vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere'>{before}</td>
            <td dir='auto' style='vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere'>{html.escape(p.text[:1500])}</td></tr></table>""")
    return "\n".join(out)


def analyze_sample() -> str:
    with as_file(files("trueglyph") / "data" / "demo.pdf") as sample:
        return analyze(str(sample), max_pages=4, ocr=False)


def ui():
    import gradio as gr
    with gr.Blocks(title="TrueGlyph") as demo:
        gr.Markdown("# TrueGlyph\nCompare plain PDF extraction with TrueGlyph's repairs and page trust ratings. "
                    "The sample covers Hindi, Urdu, Thai and vertical Japanese.")
        with gr.Row():
            f = gr.File(label="PDF", file_types=[".pdf"], type="filepath")
            lang = gr.Textbox(label="Language hint (optional, e.g. hi, ta, th, ar, ja)")
            n = gr.Slider(1, 10, value=3, step=1, label="Pages to check")
        with gr.Row():
            btn = gr.Button("Check PDF", variant="primary")
            sample = gr.Button("Try sample PDF")
        out = gr.HTML()
        btn.click(analyze, [f, lang, n], out)
        sample.click(analyze_sample, outputs=out)
    return demo


if __name__ == "__main__":
    ui().launch()
