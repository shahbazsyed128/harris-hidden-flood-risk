"""Check that the raw inputs on disk are the versions the published results were built from.

Some sources are published at URLs that are not dated (for example HCAD's Real_acct_owner.zip, or the OpenFEMA
claims file), so a fresh download can bring a newer file and quietly shift a few counts. This script compares the
SHA-256 of every raw file on disk with the checksum recorded in a reference manifest, normally the committed
data/download_manifest.csv, and stops (exit code 1) if any file differs.

usage:
    python src/01_verify_inputs.py                                  # reference = data/download_manifest.csv
    python src/01_verify_inputs.py --reference committed.csv        # e.g. `git show HEAD:data/download_manifest.csv`
    python src/01_verify_inputs.py --reference committed.csv --warn-only

Files listed in the reference but not on disk (optional datasets that were not downloaded) are skipped.
If a source really has changed and the new version should be used: download it, rerun the pipeline, update the
paper, and commit the new data/download_manifest.csv; the check then passes against the new checksums.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def raw_path(dataset: str, file: str) -> Path:
    # 01_download_acs.py writes data/raw/<file>; 01_download.py writes data/raw/<dataset>/<file>
    nested = RAW / dataset / file
    return nested if nested.exists() or dataset != "acs" else RAW / file


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reference", type=Path, default=ROOT / "data" / "download_manifest.csv",
                    help="manifest with the expected checksums (default: data/download_manifest.csv)")
    ap.add_argument("--warn-only", action="store_true", help="report differences but do not fail")
    args = ap.parse_args(argv)

    with args.reference.open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("sha256")]
    changed, checked, skipped = [], 0, 0
    for r in rows:
        p = raw_path(r["dataset"], r["file"])
        if not p.exists():
            skipped += 1
            continue
        checked += 1
        got = sha256(p)
        if got != r["sha256"]:
            changed.append((r, got, p.stat().st_size))
    print(f"checked {checked} raw files against {args.reference.name} ({skipped} listed but not on disk, skipped)")
    for r, got, size in changed:
        print(f"[CHANGED] {r['dataset']}/{r['file']}\n"
              f"          expected {r['sha256'][:16]}... ({int(r['bytes']):,} bytes, server Last-Modified "
              f"{r['server_last_modified'] or 'n/a'})\n"
              f"          on disk  {got[:16]}... ({size:,} bytes)")
    if not changed:
        print("all raw inputs match the reference checksums")
        return 0
    print(f"\n{len(changed)} input file(s) differ from the versions the published results used, so the counts "
          "may differ from the paper. Either rerun the pipeline locally with the new files and commit the new "
          "data/download_manifest.csv, or keep the published versions.")
    return 0 if args.warn_only else 1


if __name__ == "__main__":
    sys.exit(main())
