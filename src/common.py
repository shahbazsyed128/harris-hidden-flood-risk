"""Shared definitions for Phases 5-6 (hidden-risk rule and its parameters)."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "outputs" / "tables"
NOTES = ROOT / "outputs" / "notes"

def git_commit() -> str:
    """Short git commit of the working tree (the build ID shown on the web map), or "" outside git."""
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              cwd=ROOT).stdout.strip()
    except OSError:
        return ""


NRI_ORDER = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"]


@dataclass(frozen=True)
class HiddenRiskRule:
    """HIDDEN_RISK = parcel outside SFHA_100YR AND claims trigger (main definition, December 2026).

    claims trigger: tract has >= min_parcels residential parcels AND density_col >= the claims_quantile
                    of density_col across tracts with >= min_parcels residential parcels.
    NRI trigger:    tract nri_col rating is at or above nri_min. Used only by variants (use_nri=True): the
                    definition before December 2026 was claims OR NRI 'Very High'. It was dropped from the main
                    definition because the NRI inland score barely separates high-claims tracts (held-out AUC
                    0.566) and the Harvey test and insurance adjustment already used the claims trigger alone.
    """
    name: str = "main definition"
    class_col: str = "class_point"            # or class_overlap50, or an overlap-share threshold (see below)
    sfha_share_min: float | None = None       # if set, SFHA = sfha_share >= this (overrides class_col)
    density_col: str = "claims_all_per1k"
    claims_quantile: float = 0.75             # top quartile
    min_parcels: int = 50
    nri_col: str = "nri_flood_rating"
    # NRI threshold for the variants that use it: "Very High" (the initial ">= Relatively High" threshold flagged
    # 55% of residential parcels because most Harris tracts rate high nationally; kept as a Phase 6 variant).
    nri_min: str = "Very High"
    use_claims: bool = True
    use_nri: bool = False                     # main definition: claims trigger only
    combine: str = "or"                       # "or": either trigger; "and": both triggers required
    notes: str = field(default="", compare=False)

    def describe(self) -> str:
        sfha = (f"sfha_share >= {self.sfha_share_min:.0%}" if self.sfha_share_min is not None
                else f"{self.class_col} == SFHA_100YR")
        parts = []
        if self.use_claims:
            parts.append(f"{self.density_col} >= P{self.claims_quantile * 100:g} of tracts with >= "
                         f"{self.min_parcels} res. parcels")
        if self.use_nri:
            parts.append(f"{self.nri_col} >= '{self.nri_min}'")
        return f"NOT ({sfha}) AND (" + f" {self.combine.upper()} ".join(parts) + ")"


def claims_threshold(tracts: pd.DataFrame, rule: HiddenRiskRule) -> float:
    eligible = tracts[tracts.res_parcels >= rule.min_parcels]
    return float(eligible[rule.density_col].quantile(rule.claims_quantile))


def tract_triggers(tracts: pd.DataFrame, rule: HiddenRiskRule) -> pd.DataFrame:
    t = tracts.set_index("GEOID")
    thr = claims_threshold(tracts, rule)
    claims = (t.res_parcels >= rule.min_parcels) & (t[rule.density_col] >= thr) if rule.use_claims \
        else pd.Series(False, index=t.index)
    nri_rank = t[rule.nri_col].map({r: i for i, r in enumerate(NRI_ORDER)})
    nri = (nri_rank >= NRI_ORDER.index(rule.nri_min)).fillna(False) if rule.use_nri \
        else pd.Series(False, index=t.index)
    return pd.DataFrame({"trig_claims": claims.astype(bool), "trig_nri": nri.astype(bool)}).assign(
        claims_threshold=thr)


def is_sfha(parcels: pd.DataFrame, rule: HiddenRiskRule) -> pd.Series:
    if rule.sfha_share_min is not None:
        return parcels.sfha_share >= rule.sfha_share_min
    return parcels[rule.class_col] == "SFHA_100YR"


def apply_rule(parcels: pd.DataFrame, tracts: pd.DataFrame, rule: HiddenRiskRule) -> pd.DataFrame:
    """Return parcels with columns sfha, trig_claims, trig_nri, hidden_risk, trigger."""
    trig = tract_triggers(tracts, rule)
    p = parcels.join(trig[["trig_claims", "trig_nri"]], on="GEOID")
    p[["trig_claims", "trig_nri"]] = p[["trig_claims", "trig_nri"]].fillna(False).astype(bool)
    p["sfha"] = is_sfha(p, rule)
    if rule.combine == "and" and rule.use_claims and rule.use_nri:
        p["hidden_risk"] = ~p.sfha & p.trig_claims & p.trig_nri
    else:
        p["hidden_risk"] = ~p.sfha & (p.trig_claims | p.trig_nri)
    p["trigger"] = np.select([p.hidden_risk & p.trig_claims & p.trig_nri, p.hidden_risk & p.trig_claims,
                              p.hidden_risk & p.trig_nri], ["claims + NRI", "claims only", "NRI only"], "")
    p.attrs["claims_threshold"] = float(trig.claims_threshold.iloc[0])
    return p


def md_table(df: pd.DataFrame) -> list[str]:
    out = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]

    def places(col) -> int:  # decimals a float column actually carries (at most 2): 13.0 is not shown as 13.00
        v = pd.to_numeric(col, errors="coerce").dropna()
        return 1 if len(v) and bool(np.allclose(v, v.round(1))) else 2

    nd = [places(df[c]) if pd.api.types.is_float_dtype(df[c]) else 2 for c in df.columns]
    for r in df.itertuples(index=False):
        cells = []
        for v, d in zip(r, nd):
            if isinstance(v, (bool, np.bool_)):
                cells.append(str(v))
            elif isinstance(v, (int, np.integer)):
                cells.append(f"{v:,}")
            elif isinstance(v, (float, np.floating)):
                cells.append("" if np.isnan(v) else f"{v:,.{d}f}")
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return out + [""]
