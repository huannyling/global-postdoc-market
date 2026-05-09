from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv
import re

import requests


@dataclass
class Ref:
    key: str
    title: str
    authors: list[str]
    year: int
    journal: str
    volume: str = ""
    issue: str = ""
    pages: str = ""
    doi: str = ""
    publisher: str = ""
    landing_url: str = ""
    pdf_url: str = ""
    item_type: str = "JOUR"


REFS = [
    Ref(
        key="NASEM2014Postdoc",
        title="The Postdoctoral Experience Revisited",
        authors=["National Academies of Sciences, Engineering, and Medicine"],
        year=2014,
        journal="National Academies Press",
        publisher="National Academies Press",
        landing_url="https://nap.nationalacademies.org/catalog/18982/the-postdoctoral-experience-revisited",
        pdf_url="https://nap.nationalacademies.org/download/18982",
        item_type="BOOK",
    ),
    Ref(
        key="NIH2012Workforce",
        title="Biomedical Research Workforce Working Group Report",
        authors=["Advisory Committee to the Director Biomedical Research Workforce Working Group"],
        year=2012,
        journal="National Institutes of Health",
        publisher="NIH",
        landing_url="https://acd.od.nih.gov/bm_workforce.html",
        pdf_url="https://acd.od.nih.gov/documents/reports/Biomedical_research_wgreport.pdf",
        item_type="RPRT",
    ),
    Ref(
        key="Alberts2014PNAS",
        title="Rescuing US biomedical research from its systemic flaws",
        authors=["Bruce Alberts", "Marc W. Kirschner", "Shirley Tilghman", "Harold Varmus"],
        year=2014,
        journal="Proceedings of the National Academy of Sciences of the United States of America",
        volume="111",
        issue="16",
        pages="5773-5777",
        doi="10.1073/pnas.1404402111",
        landing_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC4000813/",
        pdf_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC4000813/pdf/pnas.1404402111.pdf",
    ),
    Ref(
        key="Felisberti2014PLOS",
        title="Postdoctoral Researchers in the UK: A Snapshot at Factors Affecting Their Research Output",
        authors=["Fatima M. Felisberti", "Rebecca Sear"],
        year=2014,
        journal="PLoS ONE",
        volume="9",
        issue="4",
        pages="e93890",
        doi="10.1371/journal.pone.0093890",
        landing_url="https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0093890",
        pdf_url="https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0093890&type=printable",
    ),
    Ref(
        key="Powell2015Nature",
        title="The future of the postdoc",
        authors=["Kendall Powell"],
        year=2015,
        journal="Nature",
        volume="520",
        pages="144-147",
        doi="10.1038/520144a",
        landing_url="https://www.nature.com/articles/520144a",
    ),
    Ref(
        key="Clauset2015SciAdv",
        title="Systematic inequality and hierarchy in faculty hiring networks",
        authors=["Aaron Clauset", "Samuel Arbesman", "Daniel B. Larremore"],
        year=2015,
        journal="Science Advances",
        volume="1",
        issue="1",
        pages="e1400005",
        doi="10.1126/sciadv.1400005",
        landing_url="https://www.science.org/doi/10.1126/sciadv.1400005",
        pdf_url="https://www.science.org/doi/pdf/10.1126/sciadv.1400005",
    ),
    Ref(
        key="Gibbs2015CBE",
        title="Career Development among American Biomedical Postdocs",
        authors=["Kenneth D. Gibbs Jr.", "John McGready", "Kimberly Griffin"],
        year=2015,
        journal="CBE—Life Sciences Education",
        volume="14",
        pages="ar44",
        doi="10.1187/cbe.15-03-0075",
        landing_url="https://www.lifescied.org/doi/10.1187/cbe.15-03-0075",
        pdf_url="https://www.lifescied.org/doi/pdf/10.1187/cbe.15-03-0075",
    ),
    Ref(
        key="Kahn2017NatBiotech",
        title="The impact of postdoctoral training on early careers in biomedicine",
        authors=["Shulamit Kahn", "Donna K. Ginther"],
        year=2017,
        journal="Nature Biotechnology",
        volume="35",
        pages="90-94",
        doi="10.1038/nbt.3766",
        landing_url="https://www.nature.com/articles/nbt.3766",
    ),
    Ref(
        key="McConnell2018eLife",
        title="United States National Postdoc Survey results and the interaction of gender, career choice and mentor impact",
        authors=["Sarah C. McConnell", "Ellen L. Westerman", "Julie F. Pierre", "Eric J. Heckler", "Neil B. Schwartz"],
        year=2018,
        journal="eLife",
        volume="7",
        pages="e40189",
        doi="10.7554/eLife.40189",
        landing_url="https://elifesciences.org/articles/40189",
        pdf_url="https://elifesciences.org/articles/40189.pdf",
    ),
    Ref(
        key="Lambert2020eLife",
        title="Career choices of underrepresented and female postdocs in the biomedical sciences",
        authors=["Wendy M. Lambert", "Michael T. Wells", "Maria F. Cipriano", "Jacqueline N. Sneva", "Jennifer A. Morris", "L. Michelle Golightly"],
        year=2020,
        journal="eLife",
        volume="9",
        pages="e48774",
        doi="10.7554/eLife.48774",
        landing_url="https://elifesciences.org/articles/48774",
        pdf_url="https://elifesciences.org/articles/48774.pdf",
    ),
    Ref(
        key="Woolston2020Nature",
        title="Postdoc survey reveals disenchantment with working life",
        authors=["Chris Woolston"],
        year=2020,
        journal="Nature",
        volume="587",
        pages="505-508",
        doi="10.1038/d41586-020-03191-7",
        landing_url="https://www.nature.com/articles/d41586-020-03191-7",
    ),
    Ref(
        key="Afonja2021PLOS",
        title="Postdocs' advice on pursuing a research career in academia: A qualitative analysis of free-text survey responses",
        authors=["Sharon Afonja", "Delia G. Salmon", "Sarah I. Quailey", "Wendy M. Lambert"],
        year=2021,
        journal="PLoS ONE",
        volume="16",
        issue="5",
        pages="e0250662",
        doi="10.1371/journal.pone.0250662",
        landing_url="https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0250662",
        pdf_url="https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0250662&type=printable",
    ),
    Ref(
        key="OECD2021Precarity",
        title="Reducing the Precarity of Academic Research Careers",
        authors=["OECD"],
        year=2021,
        journal="OECD Science, Technology and Industry Policy Papers",
        issue="113",
        doi="10.1787/0f8bd468-en",
        landing_url="https://www.oecd-ilibrary.org/science-and-technology/reducing-the-precarity-of-academic-research-careers_0f8bd468-en",
        pdf_url="https://www.oecd-ilibrary.org/docserver/0f8bd468-en.pdf",
        item_type="RPRT",
    ),
    Ref(
        key="OECD2023Pathways",
        title="Promoting Diverse Career Pathways for Doctoral and Postdoctoral Researchers",
        authors=["OECD"],
        year=2023,
        journal="OECD Science, Technology and Industry Policy Papers",
        issue="158",
        doi="10.1787/664a5e73-en",
        landing_url="https://www.oecd-ilibrary.org/science-and-technology/promoting-diverse-career-pathways-for-doctoral-and-postdoctoral-researchers_664a5e73-en",
        pdf_url="https://www.oecd-ilibrary.org/docserver/664a5e73-en.pdf",
        item_type="RPRT",
    ),
    Ref(
        key="DiasLopes2025HigherEd",
        title="International mobility after the PhD: exploring the characteristics and early labour market outcomes of UK doctoral graduates",
        authors=["Ana Dias Lopes", "Sally Hancock"],
        year=2025,
        journal="Higher Education",
        volume="90",
        pages="899-920",
        doi="10.1007/s10734-024-01234-x",
        landing_url="https://link.springer.com/article/10.1007/s10734-024-01234-x",
    ),
]


def sanitize_filename(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9._-]+", "_", text)
    return text[:120].strip("_")


def try_download(url: str, out_path: Path) -> tuple[bool, str]:
    if not url:
        return False, "no_pdf_url"
    try:
        response = requests.get(url, timeout=60, allow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        ctype = response.headers.get("Content-Type", "").lower()
        if "pdf" not in ctype and not response.content.startswith(b"%PDF"):
            return False, f"not_pdf_content_type:{ctype or 'unknown'}"
        out_path.write_bytes(response.content)
        return True, "downloaded"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}:{exc}"


def write_ris(refs: list[Ref], target: Path, attachments: dict[str, Path | None]) -> None:
    lines: list[str] = []
    for ref in refs:
        lines.append(f"TY  - {ref.item_type}")
        for author in ref.authors:
            lines.append(f"AU  - {author}")
        lines.append(f"TI  - {ref.title}")
        lines.append(f"PY  - {ref.year}")
        if ref.journal:
            lines.append(f"JO  - {ref.journal}")
        if ref.volume:
            lines.append(f"VL  - {ref.volume}")
        if ref.issue:
            lines.append(f"IS  - {ref.issue}")
        if ref.pages:
            lines.append(f"SP  - {ref.pages}")
        if ref.doi:
            lines.append(f"DO  - {ref.doi}")
        if ref.publisher:
            lines.append(f"PB  - {ref.publisher}")
        if ref.landing_url:
            lines.append(f"UR  - {ref.landing_url}")
        attachment = attachments.get(ref.key)
        if attachment:
            lines.append(f"L1  - {attachment.resolve()}")
        lines.append("ER  - ")
        lines.append("")
    target.write_text("\n".join(lines), encoding="utf-8")


def write_bibtex(refs: list[Ref], target: Path, attachments: dict[str, Path | None]) -> None:
    entries: list[str] = []
    for ref in refs:
        author_field = " and ".join(ref.authors)
        fields = {
            "title": ref.title,
            "author": author_field,
            "year": str(ref.year),
            "journal": ref.journal,
            "volume": ref.volume,
            "number": ref.issue,
            "pages": ref.pages,
            "doi": ref.doi,
            "url": ref.landing_url,
            "publisher": ref.publisher,
            "file": str(attachments[ref.key].resolve()) if attachments.get(ref.key) else "",
        }
        body = []
        for key, value in fields.items():
            if value:
                safe = value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
                body.append(f"  {key} = {{{safe}}}")
        entries.append(f"@article{{{ref.key},\n" + ",\n".join(body) + "\n}")
    target.write_text("\n\n".join(entries), encoding="utf-8")


def match_local_pdfs(refs: list[Ref], pdf_dir: Path) -> dict[str, Path | None]:
    files = list(pdf_dir.glob("*.pdf"))
    attachments: dict[str, Path | None] = {ref.key: None for ref in refs}
    used: set[Path] = set()

    manual_rules = {
        "NASEM2014Postdoc": ["Bookshelf_NBK268776.pdf"],
        "NIH2012Workforce": ["Biomedical_research_wgreport.pdf"],
        "Alberts2014PNAS": ["pnas.201404402.pdf"],
        "Felisberti2014PLOS": ["Felisberti2014PLOS.pdf"],
        "Powell2015Nature": ["520144a.pdf"],
        "Clauset2015SciAdv": ["sciadv.1400005.pdf"],
        "Gibbs2015CBE": ["career-development-among-american-biomedical-postdocs.pdf"],
        "Kahn2017NatBiotech": ["nbt.3766.pdf"],
        "McConnell2018eLife": ["McConnell2018eLife.pdf", "elife-40189-v1.pdf"],
        "Lambert2020eLife": ["Lambert2020eLife.pdf"],
        "Woolston2020Nature": ["d41586-020-03191-7.pdf"],
        "Afonja2021PLOS": ["Afonja2021PLOS.pdf"],
        "OECD2021Precarity": ["0f8bd468-en.pdf"],
        "OECD2023Pathways": ["dc21227a-en.pdf"],
        "DiasLopes2025HigherEd": ["s10734-024-01357-0.pdf"],
    }

    for ref in refs:
        for candidate in manual_rules.get(ref.key, []):
            path = pdf_dir / candidate
            if path.exists():
                attachments[ref.key] = path
                used.add(path)
                break

    return attachments


def main() -> None:
    base = Path("references/postdoc_policy_refs")
    pdf_dir = base / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = base / "download_manifest.csv"
    ris_path = base / "postdoc_policy_refs.ris"
    bib_path = base / "postdoc_policy_refs.bib"

    attachments = match_local_pdfs(REFS, pdf_dir)
    manifest_rows: list[dict[str, str]] = []
    for ref in REFS:
        existing = attachments.get(ref.key)
        if existing and existing.exists():
            downloaded, status = True, "matched_local_pdf"
            out_path = existing
        else:
            filename = sanitize_filename(f"{ref.key}.pdf")
            out_path = pdf_dir / filename
            downloaded, status = try_download(ref.pdf_url, out_path)
            attachments[ref.key] = out_path if downloaded else None
        manifest_rows.append(
            {
                "key": ref.key,
                "title": ref.title,
                "landing_url": ref.landing_url,
                "pdf_url": ref.pdf_url,
                "pdf_downloaded": "yes" if downloaded else "no",
                "status": status,
                "local_pdf": str(out_path.resolve()) if downloaded else "",
            }
        )

    with manifest_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(manifest_rows[0].keys()))
        writer.writeheader()
        writer.writerows(manifest_rows)

    write_ris(REFS, ris_path, attachments)
    write_bibtex(REFS, bib_path, attachments)
    print(base.resolve())
    print(manifest_path.resolve())
    print(ris_path.resolve())
    print(bib_path.resolve())


if __name__ == "__main__":
    main()
