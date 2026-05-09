"""
Convert supplementary_information.md to a formatted Word document.
Handles: headings (H1-H3), bold, tables, code blocks, bullet lists, horizontal rules.
"""

import re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def set_font_defaults(doc):
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Times New Roman"
    font.size = Pt(11)


def add_table_style(doc):
    """Ensure a simple grid table style is available."""
    pass  # We use 'Table Grid' built-in


def apply_inline_bold(para, text):
    """Add a paragraph run handling **bold** markers."""
    parts = re.split(r"(\*\*[^*]+\*\*)", text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = para.add_run(part[2:-2])
            run.bold = True
        elif part:
            para.add_run(part)


def parse_table(lines):
    """Parse markdown table lines into list of rows (list of strings)."""
    rows = []
    for line in lines:
        line = line.strip().strip("|")
        if re.match(r"^[-| :]+$", line):
            continue
        cells = [c.strip() for c in line.split("|")]
        rows.append(cells)
    return rows


def add_word_table(doc, rows):
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    # Pad rows to same width
    rows = [r + [""] * (ncols - len(r)) for r in rows]

    table = doc.add_table(rows=len(rows), cols=ncols)
    table.style = "Table Grid"

    for i, row_data in enumerate(rows):
        for j, cell_text in enumerate(row_data):
            cell = table.cell(i, j)
            cell.text = ""
            para = cell.paragraphs[0]
            para.clear()
            apply_inline_bold(para, cell_text)
            # Make header row bold
            if i == 0:
                for run in para.runs:
                    run.bold = True
            for run in para.runs:
                run.font.size = Pt(9)

    doc.add_paragraph()  # spacing after table


def convert_md_to_docx(md_path: Path, docx_path: Path):
    doc = Document()
    set_font_defaults(doc)

    # Set margins
    from docx.shared import Inches
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1.25)
        section.right_margin = Inches(1.25)

    lines = md_path.read_text(encoding="utf-8").splitlines()

    i = 0
    in_code_block = False
    code_lines = []
    table_lines = []
    in_table = False

    while i < len(lines):
        line = lines[i]

        # ── code blocks ──────────────────────────────────────────────────────
        if line.strip().startswith("```"):
            if not in_code_block:
                in_code_block = True
                code_lines = []
            else:
                in_code_block = False
                para = doc.add_paragraph()
                para.style = "Normal"
                run = para.add_run("\n".join(code_lines))
                run.font.name = "Courier New"
                run.font.size = Pt(9)
            i += 1
            continue

        if in_code_block:
            code_lines.append(line)
            i += 1
            continue

        # ── table detection ───────────────────────────────────────────────────
        if line.strip().startswith("|"):
            table_lines.append(line)
            i += 1
            continue
        else:
            if table_lines:
                add_word_table(doc, parse_table(table_lines))
                table_lines = []

        stripped = line.strip()

        # ── horizontal rule ───────────────────────────────────────────────────
        if re.match(r"^---+$", stripped):
            para = doc.add_paragraph()
            pPr = para._p.get_or_add_pPr()
            pBdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "1")
            bottom.set(qn("w:color"), "999999")
            pBdr.append(bottom)
            pPr.append(pBdr)
            i += 1
            continue

        # ── headings ──────────────────────────────────────────────────────────
        h_match = re.match(r"^(#{1,4})\s+(.*)", stripped)
        if h_match:
            level = len(h_match.group(1))
            text = h_match.group(2)
            heading_map = {1: "Heading 1", 2: "Heading 2", 3: "Heading 3", 4: "Heading 4"}
            para = doc.add_paragraph(style=heading_map.get(level, "Heading 3"))
            apply_inline_bold(para, text)
            i += 1
            continue

        # ── bullet list ───────────────────────────────────────────────────────
        bullet_match = re.match(r"^[-*]\s+(.*)", stripped)
        if bullet_match:
            para = doc.add_paragraph(style="List Bullet")
            apply_inline_bold(para, bullet_match.group(1))
            for run in para.runs:
                run.font.size = Pt(11)
            i += 1
            continue

        # ── numbered list ─────────────────────────────────────────────────────
        num_match = re.match(r"^\d+\.\s+(.*)", stripped)
        if num_match:
            para = doc.add_paragraph(style="List Number")
            apply_inline_bold(para, num_match.group(1))
            for run in para.runs:
                run.font.size = Pt(11)
            i += 1
            continue

        # ── blank line ────────────────────────────────────────────────────────
        if stripped == "":
            i += 1
            continue

        # ── normal paragraph ──────────────────────────────────────────────────
        para = doc.add_paragraph()
        apply_inline_bold(para, stripped)
        for run in para.runs:
            run.font.size = Pt(11)
        i += 1

    # flush any remaining table
    if table_lines:
        add_word_table(doc, parse_table(table_lines))

    doc.save(docx_path)
    print(f"Saved: {docx_path}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="reports/supplementary_information.md")
    parser.add_argument("--output", default="reports/supplementary_information.docx")
    args = parser.parse_args()
    convert_md_to_docx(Path(args.input), Path(args.output))
