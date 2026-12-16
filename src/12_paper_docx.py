"""Put the paper draft into the MDPI (IJGI) Word template.

Reads outputs/paper_draft.md (built by src/11_paper.py) and writes
  outputs/paper/paper_ijgi.docx       manuscript in the IJGI template, figures and tables placed after their
                                      first citation, as MDPI asks
  outputs/paper/supplementary.docx    Figures S1-S3, Tables S1-S2 (landscape)

The template is MDPI's own file, downloaded on first use to data/raw/mdpi/ (not committed; MDPI allows its use
only for submissions to the journal). Tools: pandoc (via pypandoc_binary) and python-docx, pinned in
requirements-docs.txt:

    uv pip install -r requirements-docs.txt
    python src/11_paper.py && python src/12_paper_docx.py
"""
from __future__ import annotations

import copy
import io
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

import pypandoc
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from docx.shared import Cm

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "outputs" / "paper_draft.md"
OUTDIR = ROOT / "outputs" / "paper"
TEMPLATE_URL = "https://mdpi-res.com/files/word-templates/ijgi-template.dot"
TEMPLATE = ROOT / "data" / "raw" / "mdpi" / "ijgi-template.dot"
FIG_WIDTH = "13.5cm"
AUTHOR = "Shahbaz Ali Syed"
AFFILIATION = "Independent Researcher, Hyderabad, Pakistan"
EMAIL = "shahbazsyed128@gmail.com"

BACK = ["Supplementary Materials", "Author Contributions", "Funding", "Institutional Review Board Statement",
        "Informed Consent Statement", "Data Availability Statement",
        "Acknowledgments", "Conflicts of Interest"]


# ---------------------------------------------------------------- template
def template_as_docx(dst: Path) -> Path:
    """MDPI ships the template as a Word template (.dot, OOXML inside). Save a copy that is a plain document."""
    if not TEMPLATE.exists():
        TEMPLATE.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {TEMPLATE_URL}")
        with urllib.request.urlopen(TEMPLATE_URL, timeout=60) as r:
            TEMPLATE.write_bytes(r.read())
    with zipfile.ZipFile(TEMPLATE) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"wordprocessingml.template.main+xml", b"wordprocessingml.document.main+xml")
            zout.writestr(item, data)
    return dst


# ---------------------------------------------------------------- markdown
def section(md: str, start: str, end: str | None) -> str:
    a = md.index(start)
    b = md.index(end, a) if end else len(md)
    return md[a:b]


def blocks(text: str) -> list[str]:
    return [b for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]


def styled(style: str, text: str) -> str:
    return f'::: {{custom-style="{style}"}}\n{text}\n:::'


def figure_md(caption: str) -> str:
    """caption ends with '<!-- file: name -->' (added by src/11_paper.py), naming the PNG in outputs/figures."""
    name = re.search(r"<!-- file: (\S+) -->", caption).group(1)
    caption = re.sub(r"\s*<!-- file: \S+ -->", "", caption)
    img = (ROOT / "outputs" / "figures" / f"{name}.png").as_posix()
    return styled("MDPI_5.2_figure", f"![]({img}){{width={FIG_WIDTH}}}") + "\n\n" + \
        styled("MDPI_5.1_figure_caption", caption)


def table_blocks(text: str) -> dict[str, str]:
    """Tables section -> {'1': markdown, 'S1': ...}: caption paragraph(s) in the MDPI caption style, then the table(s)."""
    out: dict[str, str] = {}
    parts = re.split(r"^(?=### Table S?\d|\*\*Table S?\d)", text, flags=re.M)
    for part in parts:
        m = re.match(r"(?:### Table (S?\d+)\. (.+)|\*\*Table (S?\d+)\.\*\* (.+))", part)
        if not m:
            continue
        n = m.group(1) or m.group(3)
        head = m.group(2) or m.group(4)
        rest = part[m.end():]
        head = head.strip()
        head = head if head[-1] in ".:" else head + "."
        caps, tables = [f"**Table {n}.** {head}"], []
        for b in blocks(rest):
            if b.lstrip().startswith("|"):
                tables.append(b)
            elif not tables:
                caps.append(b)
            else:  # panel headings between tables (Table 3)
                tables.append(styled("MDPI_4.1_table_caption", b))
        caption = " ".join(c.replace("\n", " ") for c in caps)
        caption = re.sub(r"Source: .*?[)`]\.(?:\s+|$)", "", caption).strip()  # internal file paths
        out[n] = styled("MDPI_4.1_table_caption", caption) + "\n\n" + "\n\n".join(tables)
    return out


def place_after_first_citation(body: list[str], kind: str, items: dict[int, str]) -> list[str]:
    """Insert each figure/table after the first block (paragraph, list or table) that cites it."""
    body = list(body)
    placed: set[int] = set()  # ids of inserted items: a later item cited in the same paragraph goes after them
    for n in sorted(items):
        pat = re.compile(rf"\b{kind}s? (?:\d+[a-z]?(?:,| and| or|–|-) ?)*{n}\b(?!\.\d)")
        for i, b in enumerate(body):
            if b.startswith("#") or id(b) in placed:
                continue
            if pat.search(b):
                j = i + 1
                while j < len(body) and id(body[j]) in placed:
                    j += 1
                body.insert(j, items[n])
                placed.add(id(items[n]))
                break
        else:
            print(f"warning: {kind} {n} is not cited in the text; appended at the end of Results")
            j = next(i for i, b in enumerate(body) if b.startswith("## 4."))
            body.insert(j, items[n])
    return body


def back_matter_md(text: str) -> str:
    """'## Funding\\n\\ntext' -> one MDPI back-matter paragraph '**Funding:** text'."""
    out = []
    for part in re.split(r"^## ", text, flags=re.M):
        if not part.strip():
            continue
        name, _, content = part.partition("\n")
        content = re.sub(r"^- ", "", content.strip(), flags=re.M)      # credit bullets -> sentences
        content = re.sub(r"\s*\n\s*", " ", content)
        out.append(styled("MDPI_6.2_back_matter", f"**{name.strip()}:** {content}"))
    return "\n\n".join(out)


def build_markdown(md: str) -> tuple[dict, str, str]:
    abstract_sec = section(md, "## Abstract", "## 1. Introduction")
    kw = re.search(r"\*\*Keywords:\*\*\s*(.+)", abstract_sec, flags=re.S)
    keywords = re.sub(r"\s+", " ", kw.group(1)).strip()
    abstract = re.sub(r"\s+", " ", abstract_sec[len("## Abstract"):kw.start()]).strip()
    title = re.match(r"# (.+)", md).group(1).strip()

    main = section(md, "## 1. Introduction", "## Supplementary Materials")
    back = section(md, "## Supplementary Materials", "## References")
    refs = section(md, "## References", "## Figure captions")
    caps = section(md, "## Figure captions", "## Tables")
    tabs = section(md, "## Tables", "## Supplementary material")
    supp = section(md, "## Supplementary material", None)

    # MDPI heading numbers end with a dot: "2.1. Study area"
    main = re.sub(r"^(#{2,4}) (\d+(?:\.\d+)*)\.? ", lambda m: f"{m.group(1)} {m.group(2)}. ", main, flags=re.M)
    figures = {int(m.group(1)): figure_md(m.group(0))
               for m in re.finditer(r"^\*\*Figure (\d+)\.\*\*.*$", caps, flags=re.M)}
    body = blocks(main)
    body = place_after_first_citation(body, "Figure", figures)
    body = place_after_first_citation(body, "Table", {int(k): v for k, v in table_blocks(tabs).items()})

    ref_lines = re.findall(r"^(\d+)\. (.+)$", refs, flags=re.M)
    ref_md = "\n\n".join(styled("MDPI_8.1_references", f"{n}.\t{t}") for n, t in ref_lines)

    doc_md = "\n\n".join(body) + "\n\n" + back_matter_md(back) + "\n\n## References\n\n" + ref_md + "\n"
    front = {"title": title, "abstract": abstract, "keywords": keywords}
    return front, doc_md, supp


# ---------------------------------------------------------------- docx post-processing
STYLE_MAP = {"Heading 2": "MDPI_2.1_heading1", "Heading 3": "MDPI_2.2_heading2", "Heading 4": "MDPI_2.3_heading3",
             "Heading 5": "MDPI_2.3_heading3", "Body Text": "MDPI_3.1_text", "First Paragraph": "MDPI_3.1_text",
             "Normal": "MDPI_3.1_text", "Block Text": "MDPI_3.1_text"}


def restyle(doc: Document) -> None:
    styles = {s.name for s in doc.styles}
    for p in doc.paragraphs:
        pstyle = p._p.pPr.pStyle.val if p._p.pPr is not None and p._p.pPr.pStyle is not None else ""
        if pstyle.startswith("MDPI"):
            if "tablecaption" in pstyle.replace("_", ""):  # style ID, e.g. MDPI41tablecaption: caption stays with its table
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.keep_together = True
            continue
        h = re.fullmatch(r"Heading(\d)", pstyle)
        if h:  # the template has no Word heading styles; pandoc's "## " is Heading2
            level = int(h.group(1))
            p.style = doc.styles[{2: "MDPI_2.1_heading1", 3: "MDPI_2.2_heading2"}.get(level, "MDPI_2.3_heading3")]
            continue
        name = p.style.name if p.style is not None else "Normal"
        if name == "Compact" or p._p.pPr is not None and p._p.pPr.numPr is not None:
            ordered = _is_ordered(doc, p)
            p.style = doc.styles["MDPI_3.7_itemize" if ordered else "MDPI_3.8_bullet"]
        elif name in STYLE_MAP and STYLE_MAP[name] in styles:
            p.style = doc.styles[STYLE_MAP[name]]
    for t in doc.tables:
        t.style = doc.styles["MDPI_4.1_three_line_table"]
        for row in t.rows[:2]:  # header row stays with the first data row (and so with the caption)
            for cell in row.cells:
                for q in cell.paragraphs:
                    q.paragraph_format.keep_with_next = True
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.style = doc.styles["MDPI_4.2_table_body"]


def _is_ordered(doc: Document, p) -> bool:
    numpr = p._p.pPr.numPr
    if numpr is None or numpr.numId is None:
        return False
    num_id = numpr.numId.val
    numbering = doc.part.numbering_part.element
    for num in numbering.findall(qn("w:num")):
        if num.get(qn("w:numId")) == str(num_id):
            abs_id = num.find(qn("w:abstractNumId")).get(qn("w:val"))
            for a in numbering.findall(qn("w:abstractNum")):
                if a.get(qn("w:abstractNumId")) == abs_id:
                    fmt = a.find(f"{qn('w:lvl')}/{qn('w:numFmt')}")
                    return fmt is not None and fmt.get(qn("w:val")) not in ("bullet", "none")
    return False


def _set_text(par, runs: list[tuple[str, dict]]) -> None:
    """Replace a template paragraph's runs, keeping its paragraph properties."""
    for r in list(par.findall(qn("w:r"))) + list(par.findall(qn("w:hyperlink"))):
        par.remove(r)
    from docx.oxml import OxmlElement
    for text, fmt in runs:
        r = OxmlElement("w:r")
        if fmt:
            rpr = OxmlElement("w:rPr")
            if fmt.get("bold"):
                rpr.append(OxmlElement("w:b"))
            if fmt.get("sup"):
                v = OxmlElement("w:vertAlign")
                v.set(qn("w:val"), "superscript")
                rpr.append(v)
            r.append(rpr)
        t = OxmlElement("w:t")
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t.text = text
        r.append(t)
        par.append(r)


def add_front_matter(doc: Document, tpl_path: Path, front: dict) -> None:
    """Copy the template's front page (article type to the rule under the keywords) and fill it in."""
    tpl = Document(str(tpl_path))
    tp = tpl.element.body.findall(qn("w:p"))
    end = next(i for i, p in enumerate(tp) if p.find(f"{qn('w:pPr')}/{qn('w:pStyle')}") is not None
               and p.find(f"{qn('w:pPr')}/{qn('w:pStyle')}").get(qn("w:val")) == "MDPI19line")
    pars = [copy.deepcopy(p) for p in tp[:end + 1]]

    def style(p):
        s = p.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        return s.get(qn("w:val")) if s is not None else ""

    affil = [p for p in pars if style(p) == "MDPI16affiliation"]
    abstract = [p for p in pars if style(p) == "MDPI17abstract"]
    for p in pars:
        s = style(p)
        if s == "MDPI11articletype":
            _set_text(p, [("Article", {})])
        elif s == "MDPI12title":
            _set_text(p, [(front["title"], {})])
        elif s == "MDPI13authornames":
            _set_text(p, [(AUTHOR, {})])
        elif s == "MDPI18keywords":
            _set_text(p, [("Keywords: ", {"bold": True}), (front["keywords"], {})])
        elif s == "MDPI72copyright":
            # keep the template's text, but re-link its hyperlink in the new document
            for h in p.findall(qn("w:hyperlink")):
                rid = h.get(qn("r:id"))
                if rid:
                    url = tpl.part.rels[rid].target_ref
                    h.set(qn("r:id"), doc.part.relate_to(url, RT.HYPERLINK, is_external=True))
    _set_text(affil[0], [(f"{AFFILIATION}; {EMAIL}", {})])
    _set_text(affil[-1], [("Correspondence: ", {}), (EMAIL, {})])
    for p in affil[1:-1]:
        pars.remove(p)
    _set_text(abstract[-1], [("Abstract: ", {"bold": True}), (front["abstract"], {})])
    for p in abstract[:-1]:
        pars.remove(p)

    body = doc.element.body
    for i, p in enumerate(pars):
        body.insert(i, p)


def sized_columns(md: str, by_word: bool = False) -> str:
    """Pipe tables: dashes in the separator line proportional to the longest cell (pandoc reads them as relative
    column widths), so a column of long labels is not squeezed to the width of a column of numbers."""
    def fix(m: re.Match) -> str:
        lines = m.group(0).rstrip("\n").split("\n")
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines if not re.fullmatch(r"\|(?:-+\|)+", ln.strip())]
        head, data = rows[0], rows[1:] or rows[:1]
        def size(c: str, i: int) -> int:  # by_word: the longest word (the label column: up to 28 characters),
            if not by_word or len(head) >= 9:  # so text wraps between words and numbers never split;
                # tables of 9+ columns go on a landscape page (wide_tables_landscape) and keep whole-cell widths
                return len(c)
            return min(len(c), 28) if i == 0 else max((len(w) for w in c.split()), default=1)
        widths = [max(6, min(40, max([len(w) for w in head[i].split()] + [size(r[i], i) for r in data if i < len(r)])))
                  for i in range(len(head))]
        sep = "|" + "|".join("-" * w for w in widths) + "|"
        return "\n".join(sep if re.fullmatch(r"\|(?:-+\|)+", ln.strip()) else ln for ln in lines) + "\n"
    return re.sub(r"(?:^\|.*\|[ \t]*\n?)+", fix, md, flags=re.M)


def wide_tables_landscape(doc: Document, min_cols: int = 9) -> None:
    """Put each table with at least min_cols columns, with its caption, on its own landscape page (MDPI allows
    landscape pages for wide tables): a portrait section break before the caption, a landscape one after the table."""
    from docx.oxml import OxmlElement
    body = doc.element.body
    final = body.find(qn("w:sectPr"))

    first = [True]

    def brk(landscape_: bool):
        sp = copy.deepcopy(final)  # same headers and footers; only the first section keeps the distinct first page
        if not first[0]:
            for e in sp.findall(qn("w:titlePg")):
                sp.remove(e)
        first[0] = False
        for e in sp.findall(qn("w:pgNumType")):  # continue the page numbering
            e.attrib.pop(qn("w:start"), None)
        pg = sp.find(qn("w:pgSz"))
        w, h = int(pg.get(qn("w:w"))), int(pg.get(qn("w:h")))
        if landscape_:
            pg.set(qn("w:w"), str(max(w, h))); pg.set(qn("w:h"), str(min(w, h))); pg.set(qn("w:orient"), "landscape")
        typ = OxmlElement("w:type"); typ.set(qn("w:val"), "nextPage")
        sp.insert(0, typ)
        par = OxmlElement("w:p"); ppr = OxmlElement("w:pPr"); ppr.append(sp); par.append(ppr)
        return par

    for t in list(body.iter(qn("w:tbl"))):
        grid = t.find(qn("w:tblGrid"))
        if grid is None or len(grid.findall(qn("w:gridCol"))) < min_cols:
            continue
        cap = t.getprevious()
        while cap is not None and cap.tag == qn("w:p") and not "".join(cap.itertext()).startswith("Table"):
            cap = cap.getprevious()
        start = cap if cap is not None and cap.tag == qn("w:p") else t
        start.addprevious(brk(False))
        t.addnext(brk(True))
    if not first[0]:  # sections were added: the last one is no longer the first page and continues the numbering
        for e in final.findall(qn("w:titlePg")):
            final.remove(e)
        for e in final.findall(qn("w:pgNumType")):
            e.attrib.pop(qn("w:start"), None)


def landscape(doc: Document) -> None:
    from docx.enum.section import WD_ORIENT
    for sec in doc.sections:
        if sec.orientation != WD_ORIENT.LANDSCAPE:
            sec.orientation = WD_ORIENT.LANDSCAPE
            sec.page_width, sec.page_height = sec.page_height, sec.page_width


def writable(path: Path) -> Path:
    """If the file is open in Word (locked), write next to it with a numbered name instead."""
    candidates = [path] + [path.with_name(f"{path.stem}_{i}{path.suffix}") for i in range(2, 20)]
    for c in candidates:
        try:
            if c.exists():
                with open(c, "r+b"):
                    pass
            return c
        except PermissionError:
            print(f"{c.name} is open in another program; trying the next name")
    sys.exit("all output names are locked: close the open copies in Word")


def main() -> int:
    if not DRAFT.exists():
        sys.exit("outputs/paper_draft.md is missing: run src/11_paper.py first")
    OUTDIR.mkdir(parents=True, exist_ok=True)
    work = OUTDIR / "_build"
    work.mkdir(exist_ok=True)
    ref = template_as_docx(work / "reference.docx")

    front, body_md, supp_md = build_markdown(DRAFT.read_text(encoding="utf-8"))
    out = writable(OUTDIR / "paper_ijgi.docx")
    body_md = sized_columns(body_md, by_word=True)
    pypandoc.convert_text(body_md, "docx", format="markdown+pipe_tables+fenced_divs", outputfile=str(out),
                          extra_args=[f"--reference-doc={ref}", f"--resource-path={ROOT}"])
    doc = Document(str(out))
    restyle(doc)
    wide_tables_landscape(doc)
    add_front_matter(doc, ref, front)
    doc.save(str(out))

    supp = writable(OUTDIR / "supplementary.docx")
    supp_md = re.sub(r"^\*\*Figure S\d+\.\*\*.*$", lambda m: figure_md(m.group(0)), supp_md, flags=re.M)
    # A10: supplementary tables get the same MDPI caption and three-line table styles as the main tables
    k = supp_md.find("### Table S")
    if k >= 0:
        supp_md = supp_md[:k] + "\n\n".join(table_blocks(supp_md[k:]).values())
    supp_md = re.sub(r"^### (Supplementary Text S\d+\..*)$", r"## \1", supp_md, flags=re.M)
    supp_md = sized_columns(supp_md)
    head = styled("MDPI_1.2_title", "Supplementary Materials") + "\n\n" + styled("MDPI_3.1_text", "*" + front["title"] + "*")
    pypandoc.convert_text(supp_md.replace("## Supplementary material", head), "docx",
                          format="markdown+pipe_tables+fenced_divs", outputfile=str(supp),
                          extra_args=[f"--reference-doc={ref}", f"--resource-path={ROOT}"])
    sdoc = Document(str(supp))
    restyle(sdoc)
    landscape(sdoc)  # Table S1 has nine columns and Table S2 long paths: the supplement is set in landscape
    sdoc.save(str(supp))
    shutil.rmtree(work)
    print(f"wrote {out.relative_to(ROOT)} and {supp.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
