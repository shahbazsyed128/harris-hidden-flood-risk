"""Assemble the section drafts in outputs/notes/ into one paper draft.

Reads abstract, introduction, methods, results, discussion, limitations, conclusion and the AI disclosure,
plus the figure captions, Tables 1-4 and S1 and the data citations in DATA_SOURCES.md, and writes
outputs/paper_draft.md. The section files stay the source: edit them and rerun this script.

    python src/11_paper.py
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "outputs" / "notes"
TABLES = ROOT / "outputs" / "tables"
FIGS = ROOT / "outputs" / "figures"
OUT = ROOT / "outputs" / "paper_draft.md"

TITLE = ("Hidden Flood Risk Outside the Floodplain: A Parcel-Level, Open Web Map for Home Buyers "
         "in Harris County, Texas")
AUTHOR = "Shahbaz Ali Syed (Independent Researcher; ORCID 0009-0003-4559-691X)"

# Captions for the two model figures, which have no caption file of their own.
MODEL_CAPTIONS = [
    "**Figure 6.** Permutation importance of the predictors in the random forest, by feature set (P: physical "
    "predictors only; A: P plus the shares of residential parcels in the FEMA 100-year and 500-year zones; B: A "
    "plus the NRI inland and coastal scores). Drop in held-out AUC when one predictor is shuffled, mean and "
    "standard deviation over 25 spatial cross-validation folds. Source: `outputs/tables/phase9_importance.csv`.",
    "**Figure 7.** Model estimate: the set-A random-forest probability that a 2020 tract has a top-quartile NFIP "
    "claims history, out-of-fold for the 1,017 modelled tracts. Tracts without residential parcels have no "
    "estimate. An estimate, not an official flood determination. Projection EPSG:3081.",
]

# Internal names that should not appear in the paper.
REPLACE = [
    (" (Phase 9, optional)", ""),
    (" (Phase 9 only)", " (model only)"),
    ("Model estimate (Phase 9).", "Model estimate."),
    ("In Phase 9 the", "In the model analysis (Section 3.7) the"),
    ("as Phase 4", "as the main claims assignment"),
    ("NFIP policies file (section 3)", "NFIP policies file (Section 5.8.3)"),
]


def body(name: str) -> str:
    """Text after the first '---' line (the draft notes above it are dropped)."""
    text = (NOTES / name).read_text(encoding="utf-8")
    parts = re.split(r"^---\s*$", text, maxsplit=1, flags=re.M)
    return parts[1].strip() if len(parts) == 2 else text.strip()


def drop_preamble(text: str) -> str:
    """For files without '---': drop the '# Title' line and the paragraph under it."""
    m = re.search(r"^## ", text, flags=re.M)
    return text[m.start():].strip() if m else text.strip()


def shift(text: str, levels: int) -> str:
    """Demote every Markdown heading by `levels`."""
    return re.sub(r"^(#+) ", lambda m: "#" * (len(m.group(1)) + levels) + " ", text, flags=re.M)


def renumber(text: str, prefix: str, level: str) -> str:
    """'## 3. Foo' -> '<level> <prefix>.3 Foo'."""
    return re.sub(r"^## (\d+)\. ", lambda m: f"{level} {prefix}.{m.group(1)} ", text, flags=re.M)


def methods() -> str:
    text = drop_preamble((NOTES / "methods.md").read_text(encoding="utf-8"))
    return "## 2. Data and methods\n\n" + renumber(shift_sub(text), "2", "###")


def shift_sub(text: str) -> str:
    """Demote headings of level 3 and deeper by one, leaving '## n.' for renumber()."""
    return re.sub(r"^(###+) ", lambda m: "#" + m.group(1) + " ", text, flags=re.M)


def discussion() -> tuple[str, str]:
    text = body("discussion.md")
    text, _, refs = text.partition("## References cited in this section")
    refs = refs.split("\n", 1)[1].strip() if refs else ""
    text = re.sub(r"\(`limitations\.md`, section (\d+)\)", r"(Section 5.8.\1)", text)
    text = text.replace("`limitations.md`", "Section 5.8")
    return "## 5. Discussion\n\n" + shift(text.strip(), 1), refs


def limitations() -> str:
    text = drop_preamble((NOTES / "limitations.md").read_text(encoding="utf-8"))
    return "### 5.8 Limitations\n\n" + renumber(shift_sub(shift_sub(text)), "5.8", "####")


def ai_statement() -> str:
    text = body("ai_disclosure.md")
    full = text.split("## Full version", 1)[1].split("## Short version", 1)[0].strip()
    return re.sub(r"^\*\*Declaration[^\n]*\*\*\n\n", "", full)


def captions() -> str:
    out = []
    for name in ("captions.md", "captions_renters.md"):
        for line in (FIGS / name).read_text(encoding="utf-8").splitlines():
            if line.startswith("**Figure"):
                out.append(line)
    return "\n\n".join(out + MODEL_CAPTIONS)


def table(name: str) -> str:
    return shift((TABLES / name).read_text(encoding="utf-8").strip(), 2)


def data_citations() -> str:
    rows = re.findall(r"^\| Suggested citations? \| (.+?) \|\s*$",
                      (ROOT / "DATA_SOURCES.md").read_text(encoding="utf-8"), flags=re.M)
    return "\n".join(f"- {r.strip()}" for r in rows)


def credit_lines() -> str:
    text = (ROOT / "DATA_SOURCES.md").read_text(encoding="utf-8")
    block = text.split("## Required attribution", 1)[1].split("\n## ", 1)[0]
    return "\n".join(line for line in block.strip().splitlines()[1:]).strip()


def main() -> None:
    disc, disc_refs = discussion()
    parts = [
        f"# {TITLE}",
        AUTHOR,
        "*Draft assembled by `src/11_paper.py` from `outputs/notes/`. Edit the section files, not this one. "
        "Items marked **[check]** must be confirmed against the original source before submission.*",
        "## Abstract\n\n" + body("abstract.md"),
        body("introduction.md"),
        methods(),
        body("results.md"),
        disc,
        limitations(),
        body("conclusion.md"),
        "## Declaration of generative AI use\n\n" + ai_statement(),
        "## Data and code availability\n\n"
        "All data are public; sources, licences, download dates and checksums are listed in `DATA_SOURCES.md` "
        "and `data/download_manifest.csv` of the code archive. Code, derived tables and figures: "
        "https://doi.org/10.5281/zenodo.25237213 (all versions) and "
        "https://github.com/shahbazsyed128/harris-hidden-flood-risk. Web map: "
        "https://shahbazsyed128.github.io/harris-hidden-flood-risk/ .",
        "## Data credits\n\n" + credit_lines(),
        "## References\n\n### Literature and statutes\n\n" + disc_refs
        + "\n\n### Data\n\n" + data_citations(),
        "## Figure captions\n\n" + captions(),
        "## Tables\n\n" + "\n\n".join(table(f"table{i}" + n) for i, n in
                                      [(1, "_key_findings.md"), (2, "_sensitivity.md"),
                                       (3, "_validation.md"), (4, "_renter_exposure.md")]),
        "## Supplementary material\n\n" + table("tableS1_sensitivity_variants.md"),
    ]
    text = "\n\n".join(p.strip() for p in parts) + "\n"
    for old, new in REPLACE:
        text = text.replace(old, new)
    OUT.write_text(text, encoding="utf-8")
    words = len(re.findall(r"\b\w+\b", text.split("## Declaration of generative AI use")[0]))
    print(f"wrote {OUT.relative_to(ROOT)} ({words:,} words up to the declarations)")


if __name__ == "__main__":
    main()
