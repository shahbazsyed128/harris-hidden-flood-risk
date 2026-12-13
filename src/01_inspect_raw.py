"""Phase 1 - inspect downloaded raw data: files, sizes, layers, key fields, quick value checks.

Writes outputs/notes/phase1_inventory.md. Read-only: never modifies data/raw/.
Memory-conscious: large tables are read with column selection / chunking.
"""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pyogrio

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs" / "notes" / "phase1_inventory.md"
HARRIS = "48201"

lines: list[str] = []


def h(text: str, level: int = 2) -> None:
    lines.append(f"\n{'#' * level} {text}\n")


def p(text: str = "") -> None:
    lines.append(text)


def mb(n: int) -> str:
    return f"{n / 1e6:,.1f} MB"


def table(df: pd.DataFrame) -> None:
    cols = list(df.columns)
    p("| " + " | ".join(map(str, cols)) + " |")
    p("|" + "---|" * len(cols))
    for row in df.itertuples(index=False):
        p("| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |")
    p()


def zip_listing(path: Path) -> None:
    with zipfile.ZipFile(path) as z:
        rows = [(i.filename, mb(i.file_size)) for i in z.infolist() if not i.is_dir()]
    table(pd.DataFrame(rows, columns=["member", "uncompressed"]))


def vector_info(uri: str, layer: str | None = None) -> dict:
    info = pyogrio.read_info(uri, layer=layer)
    p(f"- features: **{info['features']:,}**; geometry: {info['geometry_type']}; CRS: `{info['crs']}`")
    p(f"- fields: `{', '.join(info['fields'])}`")
    return info


# ---------------------------------------------------------------------------- datasets
def tiger() -> tuple[set[str], set[str]]:
    h("Census TIGER/Line tracts")
    z20 = RAW / "tiger" / "tl_2020_48_tract.zip"
    p(f"**{z20.name}** ({mb(z20.stat().st_size)})")
    vector_info(f"/vsizip/{z20.as_posix()}")
    t20 = pyogrio.read_dataframe(f"/vsizip/{z20.as_posix()}", columns=["GEOID", "COUNTYFP"], read_geometry=False)
    g20 = set(t20.loc[t20.COUNTYFP == "201", "GEOID"])
    p(f"- Harris County (COUNTYFP 201) 2020 tracts: **{len(g20):,}**\n")
    z10 = RAW / "tiger" / "tl_2010_48201_tract10.zip"
    p(f"**{z10.name}** ({mb(z10.stat().st_size)})")
    vector_info(f"/vsizip/{z10.as_posix()}")
    g10 = set(pyogrio.read_dataframe(f"/vsizip/{z10.as_posix()}", columns=["GEOID10"], read_geometry=False).GEOID10)
    p(f"- Harris County 2010 tracts: **{len(g10):,}**; IDs identical in both vintages: {len(g10 & g20):,}\n")
    rel = RAW / "tiger" / "tab20_tract20_tract10_natl.txt"
    p(f"**{rel.name}** ({mb(rel.stat().st_size)}), pipe-delimited")
    with rel.open(encoding="utf-8-sig") as f:
        header = next(csv.reader(f, delimiter="|"))
    p(f"- fields: `{', '.join(header)}`")
    return g10, g20


def hcad() -> None:
    h("HCAD parcels and appraisal accounts")
    zp = RAW / "hcad" / "Parcels_2026_Oct.zip"
    p(f"**{zp.name}** ({mb(zp.stat().st_size)})")
    with zipfile.ZipFile(zp) as z:
        names = z.namelist()
    shp = [f"/vsizip/{zp.as_posix()}/{n}" for n in names if n.lower().endswith(".shp")]
    gdbs = sorted({n.split(".gdb/")[0] + ".gdb" for n in names if ".gdb/" in n})
    p(f"- format: {'File Geodatabase ' + ', '.join(gdbs) if gdbs else 'shapefile'} ({len(names)} archive members)")
    targets = [(s, None) for s in shp]
    for g in gdbs:
        uri = f"/vsizip/{zp.as_posix()}/{g}"
        targets += [(uri, name) for name, _ in pyogrio.list_layers(uri)]
    for uri, layer in targets:
        p(f"\nLayer `{layer or uri.rsplit('/', 1)[-1]}`:")
        vector_info(uri, layer)
        sample = pyogrio.read_dataframe(uri, layer=layer, max_features=3, read_geometry=False)
        keep = [c for c in sample.columns if c.upper().startswith("HCAD_NUM")
                or c in ["LOWPARCELID", "Stacked", "StatedArea", "Acreage", "yr_impr"]]
        p("Sample (non-personal fields):\n")
        table(sample[keep])
    parcel_keys = pyogrio.read_dataframe(targets[0][0], layer=targets[0][1], read_geometry=False,
                                         columns=[c for c in keep if c.upper().startswith("HCAD_NUM")
                                                  or c in ("LOWPARCELID", "Stacked")])

    za = RAW / "hcad" / "Real_acct_owner_2026.zip"
    p(f"**{za.name}** ({mb(za.stat().st_size)})")
    zip_listing(za)
    with zipfile.ZipFile(za) as z:
        member = next(n for n in z.namelist() if n.lower().endswith("real_acct.txt"))
        with z.open(member) as f:
            header = f.readline().decode("latin-1").rstrip("\r\n").split("\t")
        p(f"`{member}` fields ({len(header)}): `{', '.join(header)}`\n")
        with z.open(member) as f:
            counts: pd.Series | None = None
            accts = []
            for chunk in pd.read_csv(f, sep="\t", usecols=["acct", "state_class"], dtype=str, chunksize=500_000,
                                     encoding="latin-1", quoting=csv.QUOTE_NONE, on_bad_lines="warn"):
                vc = chunk["state_class"].str.strip().fillna("<null>").value_counts()
                counts = vc if counts is None else counts.add(vc, fill_value=0)
                accts.append(chunk.assign(acct=chunk.acct.str.strip(), state_class=chunk.state_class.str.strip()))
    counts = counts.astype(int).sort_values(ascending=False)
    acct = pd.concat(accts)
    p(f"- real_acct.txt rows: {len(acct):,}; unique acct: {acct.acct.nunique():,}\n")

    p("Join check, parcel polygons -> real_acct.txt (`acct`, trimmed):\n")
    res = {"A1", "A2", "A4", "B1", "B2", "B3", "B4", "Z1", "Z2", "Z3", "Z4", "Z5"}
    acct_set = set(acct.acct)
    res_set = set(acct.loc[acct.state_class.isin(res), "acct"])
    rows = []
    for col in parcel_keys.columns:
        if col == "Stacked":
            continue
        k = parcel_keys[col].astype(str).str.strip()
        rows.append((col, f"{k.nunique():,}", f"{k.isin(acct_set).mean():.1%}", f"{k.isin(res_set).sum():,}"))
    table(pd.DataFrame(rows, columns=["parcel key", "unique values", "share matching acct",
                                      "polygons whose key is a residential acct"]))
    if "Stacked" in parcel_keys:
        st = pd.to_numeric(parcel_keys.Stacked, errors="coerce")
        p(f"- `Stacked`: 1 = {(st == 1).sum():,}; 0 = {(st == 0).sum():,}; null = {st.isna().sum():,}")
    for col in [c for c in parcel_keys.columns if c != "Stacked"]:
        k = parcel_keys[col]
        p(f"- `{col}`: null = {k.isna().sum():,}; polygons sharing a non-null value = "
          f"{k[k.notna()].duplicated(keep=False).sum():,}")
    p(f"- residential accounts (A1,A2,A4,B1-B4,Z1-Z5) in real_acct.txt: {len(res_set):,}\n")

    zc = RAW / "hcad" / "Code_description_real_2026.zip"
    p(f"**{zc.name}** ({mb(zc.stat().st_size)})")
    zip_listing(zc)
    with zipfile.ZipFile(zc) as z:
        m = next(n for n in z.namelist() if "state_class" in n.lower())
        raw = z.read(m).decode("latin-1")
    desc = pd.read_csv(io.StringIO(raw), sep="\t", dtype=str, quoting=csv.QUOTE_NONE)
    desc = desc.apply(lambda s: s.str.strip())
    p(f"`{m}`: {len(desc)} codes. Residential-related codes (A*, B*, Z*), as published:\n")
    table(desc[desc.iloc[:, 0].str.match(r"^[ABZ]")])
    p("Accounts per `state_class` in real_acct.txt:\n")
    table(counts.rename_axis("state_class").reset_index(name="accounts"))


def nfhl() -> None:
    h("FEMA NFHL (flood hazard areas)")
    d = RAW / "nfhl"
    files = sorted(f for f in d.glob("*") if not f.name.endswith(".part") and f.name != ".gitkeep")
    if not files:
        p("**Not downloaded** (official host unreachable; see DATA_SOURCES.md).")
        return
    for f in files:
        p(f"**{f.name}** ({mb(f.stat().st_size)})")
        if f.suffix == ".zip":
            zip_listing(f)
            uri = f"/vsizip/{f.as_posix()}"
            layers = [l for l, _ in pyogrio.list_layers(uri)] if not any(
                n.lower().endswith(".shp") for n in zipfile.ZipFile(f).namelist()) else []
            with zipfile.ZipFile(f) as z:
                names = z.namelist()
            target = next((n for n in names if "S_FLD_HAZ_AR" in n.upper() and n.lower().endswith(".shp")), None)
            if target:
                uri = f"{uri}/{target}"
            elif layers and "S_FLD_HAZ_AR" in layers:
                uri = (uri, "S_FLD_HAZ_AR")
        else:
            uri = f.as_posix()
        if isinstance(uri, tuple):
            vector_info(*uri)
            df = pyogrio.read_dataframe(uri[0], layer=uri[1], columns=["FLD_ZONE", "ZONE_SUBTY"], read_geometry=False)
        else:
            vector_info(uri)
            df = pyogrio.read_dataframe(uri, columns=["FLD_ZONE", "ZONE_SUBTY"], read_geometry=False)
        p("\nPolygons by FLD_ZONE / ZONE_SUBTY:\n")
        table(df.fillna("<null>").value_counts().rename("polygons").reset_index())


def nri(g10: set[str], g20: set[str]) -> None:
    h("FEMA National Risk Index (census tracts)")
    z = RAW / "nri" / "NRI_Table_CensusTracts_v120.zip"
    p(f"**{z.name}** ({mb(z.stat().st_size)})")
    zip_listing(z)
    with zipfile.ZipFile(z) as zf:
        csv_name = next(n for n in zf.namelist() if n.endswith("NRI_Table_CensusTracts.csv"))
        with zf.open(csv_name) as f:
            header = f.readline().decode("utf-8-sig").strip().split(",")
        want = ["NRI_VER", "STCOFIPS", "TRACTFIPS", "POPULATION", "BUILDVALUE", "IFLD_RISKS", "IFLD_RISKR",
                "CFLD_RISKS", "CFLD_RISKR", "RISK_SCORE", "RISK_RATNG"]
        missing = [c for c in want if c not in header]
        p(f"- {len(header)} columns. Requested fields missing: {missing or 'none'}")
        p(f"- flood-related columns: `{', '.join(c for c in header if c.startswith(('IFLD_', 'CFLD_')))}`\n")
        with zf.open(csv_name) as f:
            parts = [c[c.STCOFIPS == HARRIS] for c in pd.read_csv(
                f, usecols=[c for c in want if c in header], dtype=str, chunksize=20_000)]
        dd = next((n for n in zf.namelist() if "DataDictionary" in n), None)
        dict_rows = pd.read_csv(zf.open(dd), dtype=str) if dd else None
    hx = pd.concat(parts)
    p(f"- NRI_VER: {sorted(hx.NRI_VER.unique())}; Harris tracts: **{len(hx):,}**")
    ids = set(hx.TRACTFIPS.str.zfill(11))
    p(f"- TRACTFIPS matching 2020 TIGER tracts: {len(ids & g20):,}/{len(ids):,}; matching 2010: "
      f"{len(ids & g10):,}/{len(ids):,}  -> vintage evidence\n")
    for col in ["IFLD_RISKR", "CFLD_RISKR"]:
        p(f"Harris tracts by `{col}`:\n")
        table(hx[col].fillna("<null>").value_counts().rename("tracts").reset_index())
    if dict_rows is not None:
        sel = dict_rows[dict_rows["Field Name"].isin(want)]
        p("Data dictionary entries for the fields used:\n")
        table(sel[[c for c in ["Field Name", "Field Alias", "Type", "Version"] if c in sel]])


def nfip(g10: set[str], g20: set[str]) -> None:
    h("OpenFEMA NFIP Redacted Claims v3")
    f = RAW / "nfip" / "NfipClaimsV3.parquet"
    p(f"**{f.name}** ({mb(f.stat().st_size)})")
    pf = pq.ParquetFile(f)
    p(f"- rows (all US): **{pf.metadata.num_rows:,}**; columns: {pf.metadata.num_columns}")
    p(f"- fields: `{', '.join(pf.schema_arrow.names)}`\n")
    cols = ["state", "countyCode", "censusGeoid", "censusTract", "yearOfLoss", "dateOfLoss",
            "buildingDamageAmount", "amountPaidOnBuildingClaim", "occupancyType", "ratedFloodZone",
            "floodZoneCurrent", "latitude", "longitude"]
    cols = [c for c in cols if c in pf.schema_arrow.names]
    t = pq.read_table(f, columns=cols, filters=[("countyCode", "=", HARRIS)])
    df = t.to_pandas()
    p(f"- Harris County (countyCode {HARRIS}) claims: **{len(df):,}**; yearOfLoss "
      f"{int(df.yearOfLoss.min())}-{int(df.yearOfLoss.max())}")
    geo = df["censusGeoid"].dropna().astype(str)
    p(f"- censusGeoid present: {len(geo):,}; length distribution: "
      f"{geo.str.len().value_counts().sort_index().to_dict()}")
    tract = geo.str[:11]
    in20, in10 = tract.isin(g20), tract.isin(g10)
    p(f"- tract (first 11 digits) in 2020 only: {(in20 & ~in10).sum():,}; 2010 only: {(in10 & ~in20).sum():,}; "
      f"both: {(in10 & in20).sum():,}; neither: {(~in10 & ~in20).sum():,}")
    p(f"- buildingDamageAmount non-null: {df.buildingDamageAmount.notna().sum():,}; "
      f"amountPaidOnBuildingClaim sum: ${df.amountPaidOnBuildingClaim.fillna(0).sum():,.0f}\n")
    p("Harris claims by decade of loss:\n")
    table(((df.yearOfLoss // 10) * 10).astype("Int64").value_counts().sort_index()
          .rename_axis("decade").reset_index(name="claims"))
    if "occupancyType" in df:
        p("Harris claims by occupancyType (code, see OpenFEMA dictionary):\n")
        table(df.occupancyType.value_counts(dropna=False).rename_axis("occupancyType").reset_index(name="claims"))


def manifest() -> None:
    h("Download manifest")
    m = pd.read_csv(ROOT / "data" / "download_manifest.csv", dtype=str)
    m["size"] = m["bytes"].astype(int).map(mb)
    m["sha256"] = m["sha256"].str[:16] + "..."
    table(m[["dataset", "file", "size", "downloaded_utc", "server_last_modified", "sha256", "note"]])


def main() -> None:
    p("# Phase 1 - raw data inventory\n")
    p("Generated by `src/01_inspect_raw.py`. Personal fields (owner names, addresses) are not printed.")
    manifest()
    g10, g20 = tiger()
    hcad()
    nfhl()
    nri(g10, g20)
    nfip(g10, g20)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
