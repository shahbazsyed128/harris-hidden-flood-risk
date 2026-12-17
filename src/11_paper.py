"""Assemble the section drafts in outputs/notes/ into one paper draft.

Reads abstract, introduction, paper_methods, results, discussion, paper_limitations, conclusion and the AI disclosure,
plus the figure captions, Tables 1-4 and S1 and the data citations in DATA_SOURCES.md, and writes
outputs/paper_draft.md. The section files stay the source: edit them and rerun this script.

    python src/11_paper.py                    # model estimate in the supplement (Text S1, Table S3): the submitted version
    python src/11_paper.py --model-in-main    # model estimate in the main text (Sections 2.8, 3.7, Table 6)
                                              #   -> outputs/paper_draft_model_main.md
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "outputs" / "notes"
TABLES = ROOT / "outputs" / "tables"
FIGS = ROOT / "outputs" / "figures"
OUT = ROOT / "outputs" / "paper_draft.md"

TITLE = ("Hidden Flood Risk Outside the Floodplain: Out-of-Time Validation, the Insurance Effect and an Open "
         "Parcel Web Map for Harris County, Texas")
AUTHOR = "Shahbaz Ali Syed (Independent Researcher, Hyderabad, Pakistan; ORCID 0009-0003-4559-691X)"

# Captions for the two model figures (supplement), which have no caption file of their own.
MODEL_CAPTIONS = [
    "**Figure S1.** Permutation importance of the predictors in the random forest, by feature set (P: physical "
    "predictors only; A: P plus the shares of residential parcels in the FEMA 100-year and 500-year zones; B: A "
    "plus the NRI inland and coastal scores). Drop in held-out AUC when one predictor is shuffled, mean and "
    "standard deviation over 25 spatial cross-validation folds.",
    "**Figure S2.** Model estimate: the set-A random-forest probability that a 2020 tract has a top-quartile NFIP "
    "claims history, out-of-fold for the 1,017 modeled tracts. Tracts without residential parcels have no "
    "estimate. An estimate, not an official flood determination. Projection EPSG:3081.",    "**Figure S3.** Addicks and Barker reservoirs and the Copernicus EMSR229 radar flood extent (28 August 2017). "
    "Harvey pools are approximated as 1 arc-second DEM cells at or below each reservoir gauge's peak (USGS 08073000 "
    "and 08072500), inside the reservoir watershed (USACE) and connected to the government-owned land (HCFCD). "
    "Points are residential parcels inside the radar extent, colored by whether they were improved after 2017; "
    "none lies in a pool, within 500 m of one, or on government-owned land. One of the five tracts that hold 90% of "
    "these parcels lies in east Harris County, outside the frame. Projection EPSG:3081.",
]

# Internal names that should not appear in the paper.
REPLACE = [
    (" (Phase 9, optional)", ""),
    (" (Phase 9 only)", " (model only)"),
    ("Model estimate (Phase 9).", "Model estimate."),
    ("In Phase 9 the", "In the model analysis (Section 3.7) the"),
    ("as Phase 4", "as the main claims assignment"),
    ("NFIP policies file (section 3)", "NFIP policies file (Section 4.8.3)"),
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
    text = drop_preamble((NOTES / "paper_methods.md").read_text(encoding="utf-8"))
    return "## 2. Materials and Methods\n\n" + renumber(shift_sub(text), "2", "###") + "\n\n" + ai_block("Methods")


def shift_sub(text: str) -> str:
    """Demote headings of level 3 and deeper by one, leaving '## n.' for renumber()."""
    return re.sub(r"^(###+) ", lambda m: "#" + m.group(1) + " ", text, flags=re.M)


def discussion() -> tuple[str, str]:
    text = body("discussion.md")
    text, _, refs = text.partition("## References\n")
    refs = refs.split("\n", 1)[1].strip() if refs else ""
    text = re.sub(r"\(`limitations\.md`, section (\d+)\)", r"(Section 4.8.\1)", text)
    text = text.replace("`limitations.md`", "Section 4.8")
    return "## 4. Discussion\n\n" + shift(text.strip(), 1), refs


def limitations() -> str:
    text = drop_preamble((NOTES / "paper_limitations.md").read_text(encoding="utf-8"))
    return "### 4.8 Limitations\n\n" + renumber(shift_sub(shift_sub(text)), "4.8", "####")


def ai_block(name: str) -> str:
    """One '## <name>' block of ai_disclosure.md (Methods, Acknowledgments or Cover letter)."""
    text = body("ai_disclosure.md")
    block = text.split(f"## {name}\n", 1)[1]
    return re.split(r"^## ", block, maxsplit=1, flags=re.M)[0].strip()


FIG_FILES = {1: "fig1_map_sfha_vs_hidden", 2: "fig2_parcels_by_class", 3: "fig3_architecture",
             4: "fig4_harvey_validation", 5: "fig5_renter_share_hidden", 6: "fig6_capture_curve"}
MODEL_TABLE = 7   # the model table's number in the main-text version (Table S3 in the default build)
SUPP_FILES = {"S1": "phase9_ml_importance", "S2": "phase9_ml_estimate_map", "S3": "figS3_reservoirs"}


def captions() -> str:
    """Captions with the figure file in a trailing comment, e.g. '<!-- file: fig3_architecture -->'."""
    out = []
    for name in ("captions.md", "captions_renters.md", "captions_capture.md"):
        for line in (FIGS / name).read_text(encoding="utf-8").splitlines():
            if line.startswith("**Figure"):
                out.append(line)
    tagged = []
    for c in out:
        n = int(re.match(r"\*\*Figure (\d+)", c).group(1))
        tagged.append(f"{c} <!-- file: {FIG_FILES[n]} -->")
    return "\n\n".join(tagged)


def supp_captions() -> str:
    """Supplementary figure captions (Figure S1, S2), tagged with their files like captions()."""
    out = []
    for c in MODEL_CAPTIONS:
        label = re.match(r"\*\*Figure (S\d+)", c).group(1)
        out.append(f"{c} <!-- file: {SUPP_FILES[label]} -->")
    return "\n\n".join(out)


FIG_REF = re.compile(r"\b(Figures?) (\d+(?:[a-z]\b)?(?:(?:, | and | or |–|-)\d+(?:[a-z]\b)?)*)")


def renumber_figures(text: str) -> str:
    """MDPI numbers figures in order of first citation in the main text: renumber every 'Figure N' to match."""
    main = text.split("## Supplementary Materials")[0]
    order: dict[int, int] = {}
    for m in FIG_REF.finditer(main):
        for n in re.findall(r"\d+", m.group(2)):
            order.setdefault(int(n), len(order) + 1)
    for n in FIG_FILES:  # figures never cited keep their place at the end
        order.setdefault(n, len(order) + 1)
    if any(k != v for k, v in order.items()):
        print("figure numbers (files -> paper): " + ", ".join(f"{k}->{v}" for k, v in sorted(order.items())))

    def repl(m: re.Match) -> str:
        return m.group(1) + " " + re.sub(r"\d+", lambda d: str(order[int(d.group(0))]), m.group(2))

    text = FIG_REF.sub(repl, text)
    # captions in paper order
    head, _, rest = text.partition("## Figure captions\n\n")
    caps, sep, tail = rest.partition("\n\n## Tables")
    items = sorted(caps.strip().split("\n\n"), key=lambda c: int(re.match(r"\*\*Figure (\d+)", c).group(1)))
    return head + "## Figure captions\n\n" + "\n\n".join(items) + sep + tail


def table(name: str) -> str:
    return shift((TABLES / name).read_text(encoding="utf-8").strip(), 2)


# Paper table numbers, in order of first citation in the main text (MDPI). The section drafts cite these numbers.
TABLE_FILES = [(1, "table1_key_findings.md"), (2, "table_triggers.md"), (3, "table2_sensitivity_main.md"),
               (4, "table3_validation.md"), (5, "table_capture.md"), (6, "table4_renter_exposure_main.md"),
               (MODEL_TABLE, "table_model_auc.md")]
# S3 (the model table) is appended after these in the default build; S4 and S5 are the full versions of Tables 3 and 6
SUPP_TABLES = [("S1", "tableS1_sensitivity_variants.md"), ("S2", "tableS2_scripts.md")]
SUPP_TABLES_AFTER = [("S4", "table2_sensitivity.md"), ("S5", "table4_renter_exposure.md")]


CODE_SOURCE = re.compile(r" Source: `[^`]+`(?: \([^)]*\))?(?:; [^`]*`[^`]+`)?\.")


def numbered_table(n: str, name: str) -> str:
    """A table file with its heading set to 'Table <n>.' (files keep their pipeline names)."""
    text = re.sub(r"^# Table(?: S?\d+)?\.", f"# Table {n}.", (TABLES / name).read_text(encoding="utf-8").strip(),
                  count=1, flags=re.M)
    if not n.startswith("S"):  # A6: no code paths in the main text; the script map is Table S2
        text = CODE_SOURCE.sub("", text)
    return shift(text, 2)


MODEL_BLOCK = re.compile(r"<!-- model:start -->\n?(.*?)<!-- model:end -->\n?", flags=re.S)
MODEL_ALT = re.compile(r"<!-- model:alt (.*?) -->", flags=re.S)


def model_to_supplement(text: str) -> tuple[str, str]:
    """B19: cut the model blocks (marked in the drafts) out of the main text and return them as Supplementary Text S1.

    Subsections after the removed ones are renumbered, and every "Section X.Y" reference follows: references to a
    removed subsection point to Text S1. The model table (Table 6 in the main-text version) becomes Table S3."""
    head = re.compile(r"^### ([23])\.(\d+) ", flags=re.M)
    removed = {f"{m.group(1)}.{m.group(2)}" for b in MODEL_BLOCK.finditer(text) for m in head.finditer(b.group(1))}
    moved = [m.group(1).strip() for m in MODEL_BLOCK.finditer(text)]
    text = MODEL_BLOCK.sub("", text)
    text = MODEL_ALT.sub(lambda m: m.group(1).strip(), text)
    old = [f"{m.group(1)}.{m.group(2)}" for m in head.finditer(text)]
    new, count = {}, {}
    for o in old:
        sec = o.split(".")[0]
        count[sec] = count.get(sec, 0) + 1
        new[o] = f"{sec}.{count[sec]}"
    text = head.sub(lambda m: f"### {new[m.group(1) + '.' + m.group(2)]} ", text)
    ref = re.compile(r"Section (\d+\.\d+)")
    text = ref.sub(lambda m: "Supplementary Text S1" if m.group(1) in removed
                   else f"Section {new.get(m.group(1), m.group(1))}", text)
    labels = ["", "**Results.** ", "**Interpretation.** "]
    blocks = [re.sub(r"^#+ .*$", "", b, flags=re.M).strip() for b in moved]
    blocks = [(labels[i] if i < len(labels) else "") + re.sub(r"^Second, (\w)", lambda m: m.group(1).upper(), b)
              for i, b in enumerate(blocks)]
    supp = "### Supplementary Text S1. Model estimate\n\n" + "\n\n".join(blocks)
    supp = ref.sub(lambda m: f"Section {new.get(m.group(1), m.group(1))}" if m.group(1) not in removed
                   else f"Section {m.group(1)}", supp)
    return (text.replace(f"(Table {MODEL_TABLE})", "(Table S3)"),
            supp.replace(f"Table {MODEL_TABLE}", "Table S3"))


def data_citations() -> str:
    rows = re.findall(r"^\| Suggested citations? \| (.+?) \|\s*$",
                      (ROOT / "DATA_SOURCES.md").read_text(encoding="utf-8"), flags=re.M)
    return "\n".join(f"- {r.strip()}" for r in rows)


def credit_lines() -> str:
    """The 'Required attribution' table of DATA_SOURCES.md as a bullet list."""
    text = (ROOT / "DATA_SOURCES.md").read_text(encoding="utf-8")
    block = text.split("## Required attribution", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| (.+?) \| (.+?) \|\s*$", block, flags=re.M)
    return "\n".join(f"- {credit}" for src, credit in rows if src != "Source" and not src.startswith("-"))


def back_matter() -> str:
    text = body("back_matter.md")
    text = text.replace("{DATA_CREDITS}", "\n\n" + credit_lines())
    return text.replace("{AI_ACKNOWLEDGMENT}", ai_block("Acknowledgments"))


def load_references() -> dict[str, str]:
    """Entries of references.md: lines '- **key**: text'."""
    text = (NOTES / "references.md").read_text(encoding="utf-8")
    return dict(re.findall(r"^- \*\*([\w-]+)\*\*: (.+)$", text, flags=re.M))


def cite_label(nums: list[int]) -> str:
    """[1], [1,3], [1–3]: consecutive runs of three or more become ranges."""
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(f"{nums[i]}–{nums[j]}" if j - i >= 2 else ",".join(map(str, nums[i:j + 1])))
        i = j + 1
    return "[" + ",".join(out) + "]"


def number_citations(text: str) -> str:
    """Replace [@key; @key2] with numbers in order of first citation and fill {REFERENCES}."""
    refs = load_references()
    order: dict[str, int] = {}
    pattern = re.compile(r"\[@([^\]]+)\]")

    def repl(m: re.Match) -> str:
        keys = [k.strip().lstrip("@") for k in m.group(1).split(";")]
        missing = [k for k in keys if k not in refs]
        if missing:
            raise SystemExit(f"cited but not in references.md: {missing}")
        for k in keys:
            order.setdefault(k, len(order) + 1)
        return cite_label([order[k] for k in keys])

    text = pattern.sub(repl, text)
    unused = sorted(set(refs) - set(order))
    if unused:
        print(f"note: in references.md but not cited: {unused}")
    lines = [f"{n}. {refs[k]}" for k, n in sorted(order.items(), key=lambda kv: kv[1])]
    print(f"{len(order)} references cited")
    return text.replace("{REFERENCES}", "## References\n\n" + "\n".join(lines))


def main() -> None:
    disc, _ = discussion()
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
        back_matter(),
        "{REFERENCES}",
        "## Figure captions\n\n" + captions(),
        "## Tables\n\n" + "\n\n".join(numbered_table(str(n), f) for n, f in TABLE_FILES),
        "## Supplementary material\n\n" + supp_captions() + "\n\n"
        + "\n\n".join(numbered_table(n, f) for n, f in SUPP_TABLES),
    ]
    text = "\n\n".join(p.strip() for p in parts) + "\n"
    out = OUT
    if "--model-in-main" not in sys.argv:
        text, supp = model_to_supplement(text)
        # the model table moves from the main tables (Table 7) to the supplementary tables (Table S3)
        k = text.index(f"### Table {MODEL_TABLE}.")
        table6 = text[k:text.index("## Supplementary material")].strip()
        text = text[:k].rstrip() + "\n\n" + text[text.index("## Supplementary material"):]
        text = text.replace("## Supplementary material\n\n", "## Supplementary material\n\n" + supp + "\n\n")
        text = text.rstrip() + "\n\n" + table6.replace(f"### Table {MODEL_TABLE}.", "### Table S3.") + "\n"
        text = text.rstrip() + "\n\n" + "\n\n".join(numbered_table(n, f) for n, f in SUPP_TABLES_AFTER) + "\n"
    else:
        text = MODEL_BLOCK.sub(lambda m: m.group(1), text)
        text = MODEL_ALT.sub("", text)
        text = re.sub(r"Text S1: Model estimate; ", "", text)
        text = re.sub(r"; Table S3: Held-out performance of the model estimate", "", text)
        text = text.rstrip() + "\n\n" + "\n\n".join(numbered_table(n, f) for n, f in SUPP_TABLES_AFTER) + "\n"
        text = re.sub(r" References \[[^\]]+\] are cited in the Supplementary Materials\.", "", text)
        out = OUT.with_name("paper_draft_model_main.md")
    for old, new in REPLACE:
        text = text.replace(old, new)
    text = number_citations(text)
    text = renumber_figures(text)
    out.write_text(text, encoding="utf-8")
    words = len(re.findall(r"\b\w+\b", text.split("## Supplementary Materials")[0]))
    print(f"wrote {out.relative_to(ROOT)} ({words:,} words of main text, abstract to conclusions)")


if __name__ == "__main__":
    main()
