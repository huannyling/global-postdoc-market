from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt


SOURCE_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/manuscript/1-Main_final.docx")
OUTPUT_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/manuscript/1-Main_nature_perspective_2026-05-09.docx")


TITLE = "Governing postdoctoral work as scientific infrastructure: evidence from a rapidly changing global labour market"

ABSTRACT = (
    "Postdoctoral researchers sit at the centre of contemporary science, yet policies governing their work still "
    "treat them as transient trainees. Here we use a global database of 7,846 job advertisements, including "
    "2,896 postdoc-equivalent positions across 53 countries collected in 2024-2026, to argue that postdoctoral "
    "employment should be governed as research infrastructure. Three patterns motivate this view. First, "
    "opportunity is concentrated in regions with robust recruitment infrastructure, meaning visibility itself is "
    "a policy resource. Second, transparency is shaped as much by platform rules as by employer practice, with "
    "salary disclosure remaining low overall but improving markedly when platforms requiring structured salary "
    "fields are considered separately. Third, advertised roles increasingly combine research, coordination, "
    "technical and mentoring expectations without matching employment protections. These patterns suggest that "
    "reform should move beyond salary floors alone toward minimum disclosure standards, fuller employment "
    "packages and more interoperable recruitment systems."
)

MAIN_TEXT_BLOCKS: list[tuple[str, str]] = [
    (
        "",
        "Postdoctoral researchers have become indispensable to the production of contemporary science, yet the "
        "policies governing postdoctoral employment have not kept pace with the scale or complexity of that role. "
        "The pandemic, artificial intelligence, geopolitical instability and volatile research funding have all "
        "reshaped scientific labour markets, but postdocs are still commonly framed as temporary trainees rather "
        "than as a workforce on which research systems materially depend (1, 2). That mismatch matters because "
        "the terms on which postdoctoral work is recruited, described and supported now shape who can participate "
        "in science, on what conditions and with what prospects."
    ),
    (
        "",
        "To examine this policy problem, we assembled a database of 7,846 job advertisements from seven "
        "international platforms and identified 2,896 postdoc-equivalent positions across 53 countries. Rather "
        "than asking simply how many postdoc jobs exist, this dataset makes it possible to ask a more revealing "
        "question: what kind of postdoctoral labour market is being built, and by whom? The answer, we argue, is "
        "that postdoctoral work is increasingly governed through infrastructure: through the design of recruitment "
        "platforms, the metadata they require, the benefits they disclose and the institutional systems that make "
        "some opportunities globally legible while leaving others largely invisible."
    ),
    (
        "Visibility is policy",
        "The most basic asymmetry in the global postdoctoral market is not merely how jobs are distributed, but "
        "how they become visible. Europe accounts for 45% of postings with resolved geography and North America "
        "for 26%, whereas Africa, South Asia, Latin America and parts of the Middle East remain far thinner in "
        "public-facing recruitment. That imbalance should not be read only as a difference in research capacity. "
        "It is also a difference in recruitment infrastructure. Some regions have built stable, searchable and "
        "archive-friendly systems that make positions easy to discover and compare; others still rely more heavily "
        "on fragmented institutional pages or less durable listing channels. In policy terms, visibility is "
        "itself a resource (3-6)."
    ),
    (
        "",
        "This point becomes clearest when platform effects are considered. LinkedIn alone contributes 1,628 "
        "records, representing 56% of all postdoc-equivalent postings, yet it provides no numeric salary "
        "information, no usable full-text job description in the accessible interface and unreliable posting "
        "dates. The dominant platform for global recruitment therefore suppresses much of the structured "
        "information needed for comparison. Regions that already possess stronger institutional and platform "
        "infrastructure are rewarded twice: first in recruitment reach and second in policy legibility. A more "
        "equitable postdoctoral market will require not only more positions, but also interoperable vacancy "
        "systems, archive-stable listing pages and common metadata standards that make those positions visible "
        "across borders."
    ),
    (
        "Transparency is not security",
        "The second lesson is that transparency and security should not be conflated. Europe appears dominant in "
        "the observed market partly because its systems are unusually effective at making recruitment legible "
        "through centralised platforms and cross-border advertising norms. But higher visibility does not "
        "necessarily translate into less precarious employment. European advertisements are more likely to disclose "
        "salary and contract terms, yet that transparency often accompanies fixed-term, project-based positions. "
        "Europe has solved an information problem more effectively than it has solved a career problem (5, 7, 8)."
    ),
    (
        "",
        "North America reveals a complementary tension. Nominal salaries are often higher, but their meaning "
        "changes sharply once cost of living is considered. In expensive research centres, much of the advantage "
        "of a higher salary can be eroded by housing and other living costs. This is why salary floors, although "
        "important, are not enough. The effective value of a postdoctoral contract is a package rather than a "
        "stipend: housing affordability, health insurance, parental leave, pension contributions and relocation "
        "support all shape whether postdoctoral work is socially reproducible and internationally accessible "
        "(9-11)."
    ),
    (
        "",
        "Salary disclosure patterns further show that transparency is governed as much by platform design as by "
        "employer behaviour. Across all 2,896 postdoc-equivalent records, only 16.5% include a parseable numeric "
        "salary range. When LinkedIn is excluded, numeric transparency rises to 38% across the remaining six "
        "platforms. jobs.ac.uk reaches 95% numeric disclosure because its interface requires structured salary "
        "fields; other platforms disclose far less. These are not only cultural differences among employers. They "
        "are differences in what platforms ask employers to provide. A sensible policy response would be to treat "
        "minimum disclosure standards as baseline infrastructure: salary range, contract length, benefits, visa "
        "support, relocation support and workload expectations should be routine rather than optional."
    ),
    (
        "The postdoc role has outgrown the trainee model",
        "The third lesson is that the advertised postdoc role now exceeds the institutional model used to justify "
        "it. Job texts increasingly request publications, project coordination, collaboration across teams, "
        "mentorship, technical specialisation and computational fluency all at once. The postdoc is no longer "
        "described as a narrowly bounded apprenticeship in research alone. It is more often framed as a hybrid "
        "position combining researcher, technical specialist, project manager and, at times, teacher or mentor "
        "(10, 12-14)."
    ),
    (
        "",
        "This broadening of expectations would be less problematic if employment conditions had expanded in "
        "parallel. Instead, many institutions still recruit globally while supporting workers locally and "
        "unevenly. The result is a labour market that seeks flexibility, interdisciplinarity and mobility from "
        "postdocs without consistently providing the employment protections that make those demands sustainable. "
        "A more realistic policy framework would pair demanding roles with paid mentorship and training, and would "
        "move beyond stipend logic toward full employment packages. Otherwise, the scientific system continues to "
        "offload risk onto the very workforce it depends on to absorb technical complexity and organisational "
        "uncertainty."
    ),
    (
        "From workforce afterthought to scientific infrastructure",
        "No single regional model should be treated as optimal. Europe is comparatively strong in legibility but "
        "still reliant on fixed-term structures. North America often pays more in nominal terms but delegates too "
        "much risk to individuals in costly local markets. East Asian and Middle Eastern postings suggest that "
        "postdoctoral hiring is also being used strategically for capacity-building, internationalisation and "
        "prestige competition. The common thread is that postdoctoral work is already being governed as an "
        "infrastructure problem in practice, even when policy language still treats it as a peripheral career stage."
    ),
    (
        "",
        "For that reason, postdoctoral policy should no longer be left to isolated institutional customs or opaque "
        "platform norms. If science systems want a workforce that is globally competitive, internationally mobile "
        "and socially sustainable, they must govern postdoctoral employment as scientific infrastructure. That "
        "means investing in visibility, requiring transparency and aligning the demands of the role with the "
        "protections needed to sustain it."
    ),
]

REFERENCES = [
    "1. M. Ålund, N. Emery, B. J. Jarrett, K. J. MacLeod, H. F. McCreery, N. Mamoozadeh, ... E. Gering, Academic ecosystems must evolve to support a sustainable postdoc workforce. Nature Ecology & Evolution 4, 777-781 (2020).",
    "2. G. Higino, C. Barros, E. Bledsoe, D. G. Roche, S. A. Binning, T. Poisot, Postdoctoral scientists are mentors, and it is time to recognize their work. PLoS Biology 21, e3002349 (2023).",
    "3. A. Clauset, S. Arbesman, D. B. Larremore, Systematic inequality and hierarchy in faculty hiring networks. Science Advances 1, e1400005 (2015).",
    "4. F. M. Felisberti, R. Sear, Postdoctoral researchers in the UK: a snapshot at factors affecting their research output. PLOS ONE 9, e93890 (2014).",
    "5. OECD, Reducing the Precarity of Academic Research Careers (2021); https://doi.org/10.1787/0f8bd468-en.",
    "6. OECD, Promoting Diverse Career Pathways for Doctoral and Postdoctoral Researchers (2023); https://doi.org/10.1787/664a5e73-en.",
    "7. B. Alberts, M. W. Kirschner, S. Tilghman, H. Varmus, Rescuing US biomedical research from its systemic flaws. Proceedings of the National Academy of Sciences 111, 5773-5777 (2014).",
    "8. K. Powell, The future of the postdoc. Nature 520, 144-147 (2015).",
    "9. S. Kahn, D. K. Ginther, The impact of postdoctoral training on early careers in biomedicine. Nature Biotechnology 35, 90-94 (2017).",
    "10. S. C. McConnell et al., United States National Postdoc Survey results and the interaction of gender, career choice and mentor impact. eLife 7, e40189 (2018).",
    "11. C. Woolston, Postdoc survey reveals disenchantment with working life. Nature 587, 505-508 (2020).",
    "12. K. D. Gibbs Jr., J. McGready, K. Griffin, Career development among American biomedical postdocs. CBE-Life Sciences Education 14, ar44 (2015).",
    "13. S. Afonja, D. G. Salmon, S. I. Quailey, W. M. Lambert, Postdocs' advice on pursuing a research career in academia: a qualitative analysis of free-text survey responses. PLoS ONE 16, e0250662 (2021).",
    "14. W. M. Lambert et al., Career choices of underrepresented and female postdocs in the biomedical sciences. eLife 9, e48774 (2020).",
    "15. A. Dias Lopes, S. Hancock, International mobility after the PhD: exploring the characteristics and early labour market outcomes of UK doctoral graduates. Higher Education 90, 899-920 (2025).",
]

FIGURE_CAPTIONS = [
    "Figure 1. Global structure and information transparency of observed postdoctoral job advertisements. N = 2,648 postdoc-equivalent records with resolved country from seven international platforms, 2024-2026. (A) Robinson projection choropleth of posting volume by country (log scale; 248 records without resolved country excluded). Dark red = highest volume; grey = no postings observed. (B) Posting volume by world sub-region. Western Europe (n = 1,250) and North America (n = 760) account for 76% of records with resolved geography. (C) Research discipline composition by region, restricted to theme-tagged records (n = 684; 26% of country-resolved dataset). Bars show the percentage of theme-tagged postings per region carrying each discipline label (multi-label). (D) Salary transparency by region: blue bars = proportion of postings with any salary text detected; red bars = proportion with a parseable numeric salary minimum. All platform records are included in the denominator. (E) Salary transparency by source platform, same two metrics as panel D. jobs.ac.uk (n = 348) achieves 95% numeric disclosure through platform requirements; LinkedIn (n = 1,628) achieves 0% by design. Source sample sizes annotated.",
    "Figure 2. Salary economics, information quality, and disciplinary concentration in the global postdoctoral job market. N = 2,648 postdoc-equivalent records with resolved country. (A) Nominal annual salary (USD) versus cost-of-living index (NYC = 100) by country; points sized by posting volume. n = 90 records with parseable numeric salary from 19 countries. Dashed reference line: COL-proportional salary at USD 60,000 NYC equivalent. Countries coloured by region. (B) COL-adjusted annual salary distribution by region (box: median and IQR; whiskers: 1.5 x IQR; outliers shown). Only records with numeric salary included. (C) Information completeness heatmap by source platform (total N = 2,648). Green = high completeness (>=80%); yellow = moderate; red = low (<30%). Fields assessed: title, institution, country, salary text, numeric salary, full text, verified posting date, any date. (D) Research theme x region heatmap: values are the percentage of theme-tagged postings per region carrying each theme label (multi-label; grey cells = n < 10). Life Sciences, Physical Sciences, and Health/Medicine are the most broadly distributed themes. (E) Top 15 posting institutions by volume; bar colour indicates dominant region. Mohammed VI Polytechnic University (UM6P, Morocco; n = 72) leads, reflecting systematic LinkedIn-based international recruitment rather than proportionate Moroccan research output.",
]


def clear_body(doc: Document) -> None:
    body = doc._element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def add_paragraph(doc: Document, text: str = "", *, bold: bool = False, align=None, space_after: float = 6.0):
    paragraph = doc.add_paragraph()
    if align is not None:
        paragraph.alignment = align
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.15
    run = paragraph.add_run(text)
    run.bold = bold
    return paragraph


def main() -> None:
    doc = Document(SOURCE_PATH)
    clear_body(doc)

    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    style.font.size = Pt(12)

    add_paragraph(doc, TITLE, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    add_paragraph(doc, "Authors: Wenhuan Xu1,2,3*, Laura Super3")
    add_paragraph(doc, "Affiliation:")
    add_paragraph(doc, "1Faculty of Health Sciences, Simon Fraser University, 8888 University Drive Burnaby, BC, Canada, V5A 1S6")
    add_paragraph(doc, "2School of Population and Public Health, University of British Columbia, Vancouver, BC, Canada, V6T 1Z4")
    add_paragraph(doc, "3Department of Forest and Conservation Sciences, Faculty of Forestry & Environmental Stewardship, Forest Sciences Centre, University of British Columbia, 3041, 2424 Main Mall, Vancouver, BC, Canada, V6T 1Z4")
    add_paragraph(doc, "*Correspondence and requests for materials should be addressed to Wenhuan Xu (huannyling@gmail.com).", space_after=10)

    add_paragraph(doc, "Abstract", bold=True)
    add_paragraph(doc, ABSTRACT, space_after=10)

    add_paragraph(doc, "Main text", bold=True)
    for heading, paragraph_text in MAIN_TEXT_BLOCKS:
        if heading:
            add_paragraph(doc, heading, bold=True, space_after=3)
        add_paragraph(doc, paragraph_text)

    add_paragraph(doc, "References", bold=True, space_after=6)
    for ref in REFERENCES:
        add_paragraph(doc, ref, space_after=3)

    add_paragraph(doc, "Figure Captions", bold=True, space_after=6)
    for caption in FIGURE_CAPTIONS:
        add_paragraph(doc, caption, space_after=4)

    doc.save(OUTPUT_PATH)
    print(f"Created {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
