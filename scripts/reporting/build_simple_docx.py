from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape


EMU_PER_INCH = 914400


@dataclass
class ImagePart:
    path: Path
    rel_id: str
    name: str
    width_emu: int
    height_emu: int


def build_docx_from_markdown(markdown_path: Path, output_path: Path) -> None:
    markdown = markdown_path.read_text(encoding="utf-8")
    blocks = parse_markdown_blocks(markdown)
    images = collect_images(blocks)
    document_xml = render_document_xml(blocks, images)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml(images))
        zf.writestr("_rels/.rels", package_rels_xml())
        zf.writestr("docProps/app.xml", app_props_xml())
        zf.writestr("docProps/core.xml", core_props_xml())
        zf.writestr("word/document.xml", document_xml)
        zf.writestr("word/styles.xml", styles_xml())
        zf.writestr("word/_rels/document.xml.rels", document_rels_xml(images))
        for image in images:
            zf.write(image.path, f"word/media/{image.name}")


def parse_markdown_blocks(markdown: str) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    buffer: list[str] = []

    def flush_paragraph() -> None:
        nonlocal buffer
        text = "\n".join(buffer).strip()
        if text:
            blocks.append({"type": "paragraph", "text": text})
        buffer = []

    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not line:
            flush_paragraph()
            continue
        if line.startswith("# "):
            flush_paragraph()
            blocks.append({"type": "heading1", "text": line[2:].strip()})
        elif line.startswith("## "):
            flush_paragraph()
            blocks.append({"type": "heading2", "text": line[3:].strip()})
        elif line.startswith("![") and "](" in line:
            flush_paragraph()
            alt = line[line.find("[") + 1 : line.find("]")]
            path = line[line.find("(") + 1 : line.rfind(")")]
            blocks.append({"type": "image", "alt": alt, "path": path})
        else:
            buffer.append(line)
    flush_paragraph()
    return blocks


def collect_images(blocks: list[dict[str, str]]) -> list[ImagePart]:
    images: list[ImagePart] = []
    counter = 1
    for block in blocks:
        if block["type"] != "image":
            continue
        path = Path(block["path"])
        width_px, height_px = png_dimensions(path)
        target_width_in = 6.9
        width_emu = int(target_width_in * EMU_PER_INCH)
        height_emu = int(width_emu * height_px / width_px)
        images.append(
            ImagePart(
                path=path,
                rel_id=f"rId{counter + 1}",
                name=f"image{counter}{path.suffix.lower()}",
                width_emu=width_emu,
                height_emu=height_emu,
            )
        )
        counter += 1
    return images


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        header = file.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Unsupported image format for {path}")
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    return width, height


def render_document_xml(blocks: list[dict[str, str]], images: list[ImagePart]) -> str:
    image_map = {str(image.path): image for image in images}
    body_parts = []
    image_counter = 1
    for block in blocks:
        if block["type"] == "heading1":
            body_parts.append(paragraph_xml(parse_inline_runs(block["text"]), style="Heading1"))
        elif block["type"] == "heading2":
            body_parts.append(paragraph_xml(parse_inline_runs(block["text"]), style="Heading2"))
        elif block["type"] == "image":
            image = image_map[block["path"]]
            body_parts.append(image_paragraph_xml(image, image_counter))
            image_counter += 1
        else:
            style = "Caption" if block["text"].startswith("*Figure") and block["text"].endswith("*") else None
            text = block["text"].strip("*") if style == "Caption" else block["text"]
            body_parts.append(paragraph_xml(parse_inline_runs(text), style=style))

    body_parts.append(
        '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
    )
    body_xml = "".join(body_parts)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:v="urn:schemas-microsoft-com:vml" '
        'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:w10="urn:schemas-microsoft-com:office:word" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
        'xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk" '
        'xmlns:wne="http://schemas.microsoft.com/office/2006/wordml" '
        'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" mc:Ignorable="w14 wp14">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )


def parse_inline_runs(text: str) -> list[dict[str, str | bool]]:
    runs: list[dict[str, str | bool]] = []
    pattern = re.compile(r"(\*\*.*?\*\*|\*.*?\*)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            runs.append({"text": text[pos : match.start()], "bold": False, "italic": False})
        token = match.group(0)
        if token.startswith("**"):
            runs.append({"text": token[2:-2], "bold": True, "italic": False})
        else:
            runs.append({"text": token[1:-1], "bold": False, "italic": True})
        pos = match.end()
    if pos < len(text):
        runs.append({"text": text[pos:], "bold": False, "italic": False})
    if not runs:
        runs.append({"text": text, "bold": False, "italic": False})
    return runs


def paragraph_xml(runs: list[dict[str, str | bool]], style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    run_xml = "".join(run_to_xml(run) for run in runs)
    return f"<w:p>{ppr}{run_xml}</w:p>"


def run_to_xml(run: dict[str, str | bool]) -> str:
    text = escape(str(run["text"]))
    props = []
    if run.get("bold"):
        props.append("<w:b/>")
    if run.get("italic"):
        props.append("<w:i/>")
    rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
    preserve = ' xml:space="preserve"' if text.startswith(" ") or text.endswith(" ") or "  " in text else ""
    return f"<w:r>{rpr}<w:t{preserve}>{text}</w:t></w:r>"


def image_paragraph_xml(image: ImagePart, docpr_id: int) -> str:
    return (
        "<w:p><w:r><w:drawing>"
        '<wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{image.width_emu}" cy="{image.height_emu}"/>'
        f'<wp:docPr id="{docpr_id}" name="Picture {docpr_id}"/>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:nvPicPr><pic:cNvPr id="0" name="Generated Figure"/><pic:cNvPicPr/></pic:nvPicPr>'
        '<pic:blipFill>'
        f'<a:blip r:embed="{image.rel_id}"/>'
        '<a:stretch><a:fillRect/></a:stretch>'
        '</pic:blipFill>'
        '<pic:spPr>'
        '<a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{image.width_emu}" cy="{image.height_emu}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        '</pic:spPr>'
        '</pic:pic>'
        '</a:graphicData></a:graphic>'
        '</wp:inline></w:drawing></w:r></w:p>'
    )


def content_types_xml(images: list[ImagePart]) -> str:
    overrides = [
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>',
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        + "".join(overrides)
        + "</Types>"
    )


def package_rels_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
        "</Relationships>"
    )


def document_rels_xml(images: list[ImagePart]) -> str:
    image_rels = [
        f'<Relationship Id="{image.rel_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{image.name}"/>'
        for image in images
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        + "".join(image_rels)
        + "</Relationships>"
    )


def styles_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/>'
        '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="22"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:spacing w:before="200" w:after="120"/></w:pPr><w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:spacing w:before="160" w:after="80"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="Caption"/><w:basedOn w:val="Normal"/>'
        '<w:pPr><w:jc w:val="center"/><w:spacing w:before="60" w:after="160"/></w:pPr><w:rPr><w:i/><w:sz w:val="20"/></w:rPr></w:style>'
        "</w:styles>"
    )


def core_props_xml() -> str:
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        '<dc:title>Science Policy Forum Draft</dc:title>'
        '<dc:creator>OpenAI Codex</dc:creator>'
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{created}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{created}</dcterms:modified>'
        "</cp:coreProperties>"
    )


def app_props_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        '<Application>OpenAI Codex</Application>'
        "</Properties>"
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        raise SystemExit("Usage: build_simple_docx.py <input.md> <output.docx>")
    build_docx_from_markdown(Path(sys.argv[1]), Path(sys.argv[2]))
