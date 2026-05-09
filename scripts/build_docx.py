"""
Convert Markdown manuscripts to DOCX using python-docx.
Applies Science-journal-style formatting.
"""
from __future__ import annotations
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "Manuscript"


def add_horizontal_rule(doc: Document) -> None:
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "AAAAAA")
    pBdr.append(bottom)
    pPr.append(pBdr)


def set_narrow_margins(doc: Document) -> None:
    for section in doc.sections:
        section.top_margin    = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)


def style_normal(doc: Document) -> None:
    style = doc.styles["Normal"]
    font  = style.font
    font.name = "Arial"
    font.size = Pt(10)


def add_title_block(doc: Document, md_text: str) -> str:
    """Parse and render the title block (title + authors + affiliations), return remainder."""
    lines = md_text.split("\n")
    i = 0

    # H1 title
    while i < len(lines) and not lines[i].startswith("# "):
        i += 1
    if i < len(lines):
        title = lines[i].lstrip("# ").strip()
        p = doc.add_paragraph()
        run = p.add_run(title)
        run.bold = True
        run.font.size = Pt(14)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(6)
        i += 1

    # Skip blank lines, collect author/affil block until "---"
    block_lines = []
    while i < len(lines) and lines[i].strip() != "---":
        block_lines.append(lines[i])
        i += 1
    i += 1  # skip ---

    for ln in block_lines:
        if not ln.strip():
            continue
        p = doc.add_paragraph(ln.strip())
        p.style.font.size = Pt(9)
        p.paragraph_format.space_after = Pt(2)

    doc.add_paragraph()
    return "\n".join(lines[i:])


def parse_inline(run_holder, text: str) -> None:
    """Add a run with bold/italic inline markup parsed."""
    # Pattern: **bold**, *italic*
    pattern = re.compile(r"(\*\*(.+?)\*\*|\*(.+?)\*)")
    pos = 0
    for m in pattern.finditer(text):
        # text before match
        if m.start() > pos:
            run_holder.add_run(text[pos:m.start()])
        if m.group(0).startswith("**"):
            r = run_holder.add_run(m.group(2))
            r.bold = True
        else:
            r = run_holder.add_run(m.group(3))
            r.italic = True
        pos = m.end()
    if pos < len(text):
        run_holder.add_run(text[pos:])


def render_table(doc: Document, rows: list[str]) -> None:
    """Render a markdown table into a DOCX table."""
    # rows[0] = header, rows[1] = separator, rows[2:] = data
    if len(rows) < 2:
        return
    header_cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    data_rows    = [
        [c.strip() for c in r.strip().strip("|").split("|")]
        for r in rows[2:] if r.strip() and not r.strip().startswith("|---")
    ]
    n_cols = len(header_cells)
    table = doc.add_table(rows=1 + len(data_rows), cols=n_cols)
    table.style = "Table Grid"
    # Header row
    hrow = table.rows[0]
    for j, cell_text in enumerate(header_cells):
        cell = hrow.cells[j]
        cell.text = cell_text
        for run in cell.paragraphs[0].runs:
            run.bold = True
        cell.paragraphs[0].paragraph_format.space_after = Pt(2)
    # Data rows
    for i, drow in enumerate(data_rows):
        trow = table.rows[i + 1]
        for j, cell_text in enumerate(drow[:n_cols]):
            cell = trow.cells[j]
            cell.text = cell_text
            cell.paragraphs[0].paragraph_format.space_after = Pt(2)
    doc.add_paragraph()


def render_md_to_doc(doc: Document, md: str) -> None:
    """Render Markdown body text to a DOCX document, section by section."""
    lines = md.split("\n")
    i = 0
    table_rows: list[str] = []

    while i < len(lines):
        line = lines[i]

        # Collect table rows
        if line.strip().startswith("|"):
            table_rows.append(line)
            i += 1
            continue
        else:
            if table_rows:
                render_table(doc, table_rows)
                table_rows = []

        # Horizontal rule
        if line.strip() == "---":
            add_horizontal_rule(doc)
            i += 1
            continue

        # H2
        if line.startswith("## "):
            heading_text = line[3:].strip()
            p = doc.add_heading(heading_text, level=2)
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after  = Pt(4)
            i += 1
            continue

        # H3
        if line.startswith("### "):
            heading_text = line[4:].strip()
            p = doc.add_heading(heading_text, level=3)
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after  = Pt(2)
            i += 1
            continue

        # H4
        if line.startswith("#### "):
            heading_text = line[5:].strip()
            p = doc.add_paragraph()
            run = p.add_run(heading_text)
            run.bold = True
            run.font.size = Pt(10)
            i += 1
            continue

        # Code block
        if line.strip().startswith("```"):
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            p = doc.add_paragraph("\n".join(code_lines))
            p.style = doc.styles["Normal"]
            for run in p.runs:
                run.font.name = "Courier New"
                run.font.size = Pt(8)
            p.paragraph_format.left_indent = Cm(1)
            continue

        # Bullet
        if line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            parse_inline(p, line[2:].strip())
            p.paragraph_format.space_after = Pt(2)
            i += 1
            continue

        # Numbered list
        m = re.match(r"^(\d+)\.\s+(.*)", line)
        if m:
            p = doc.add_paragraph(style="List Number")
            parse_inline(p, m.group(2).strip())
            p.paragraph_format.space_after = Pt(2)
            i += 1
            continue

        # Blank line
        if not line.strip():
            i += 1
            continue

        # Normal paragraph
        p = doc.add_paragraph()
        parse_inline(p, line.strip())
        p.paragraph_format.space_after = Pt(6)
        i += 1

    if table_rows:
        render_table(doc, table_rows)


def build_main_docx() -> Path:
    md_path  = MANUSCRIPT / "2-Main Text_Science Forum_real_data_revision.md"
    out_path = MANUSCRIPT / "2-Main Text_Science Forum_real_data_revision.docx"

    md_text = md_path.read_text(encoding="utf-8")
    doc = Document()
    set_narrow_margins(doc)
    style_normal(doc)

    # Title block
    body = add_title_block(doc, md_text)

    # Body
    render_md_to_doc(doc, body)

    doc.save(out_path)
    print(f"[docx] saved → {out_path}")
    return out_path


def build_supp_docx() -> Path:
    md_path  = MANUSCRIPT / "Supplementary_Information_real_data_revision.md"
    out_path = MANUSCRIPT / "Supplementary_Information_real_data_revision.docx"

    md_text = md_path.read_text(encoding="utf-8")
    doc = Document()
    set_narrow_margins(doc)
    style_normal(doc)

    # H1 title (first line)
    lines = md_text.split("\n")
    i = 0
    while i < len(lines) and not lines[i].startswith("# "):
        i += 1
    if i < len(lines):
        title = lines[i].lstrip("# ").strip()
        p = doc.add_paragraph()
        run = p.add_run(title)
        run.bold = True
        run.font.size = Pt(13)
        p.paragraph_format.space_after = Pt(6)
        i += 1

    # Subtitle line (author + paper reference)
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and not lines[i].startswith("#"):
        p = doc.add_paragraph(lines[i].strip())
        p.paragraph_format.space_after = Pt(4)
        i += 1

    body = "\n".join(lines[i:])
    render_md_to_doc(doc, body)

    doc.save(out_path)
    print(f"[docx] saved → {out_path}")
    return out_path


if __name__ == "__main__":
    build_main_docx()
    build_supp_docx()
    print("[done]")
