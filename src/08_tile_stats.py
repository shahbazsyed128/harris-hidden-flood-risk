"""Phase 8 - size statistics for a PMTiles v3 file (standard library only).

Reports per zoom level: number of tiles, total / median / 95th-percentile / largest tile size (compressed,
as sent over the network), the five largest tiles, and - for tippecanoe-built layer files - how many features
tippecanoe dropped per zoom to keep tiles under its size limit. Used for the paper's tile table.

    python src/08_tile_stats.py web/data/flood.pmtiles --out web/data/tiles_build.json \
        [--tippecanoe "tippecanoe v2.79.0"] [--layer-strategies parcels=a.pmtiles tracts=b.pmtiles]

Spec: https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md
"""
from __future__ import annotations

import argparse
import gzip
import json
import statistics
import struct
from datetime import datetime, timezone
from pathlib import Path

COMPRESSION = {0: "unknown", 1: "none", 2: "gzip", 3: "brotli", 4: "zstd"}


def varint(buf: bytes, i: int) -> tuple[int, int]:
    shift = result = 0
    while True:
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, i
        shift += 7


def decompress(data: bytes, kind: int) -> bytes:
    if kind in (0, 1):
        return data
    if kind == 2:
        return gzip.decompress(data)
    raise SystemExit(f"internal compression {COMPRESSION.get(kind, kind)} is not supported")


def parse_directory(buf: bytes) -> list[tuple[int, int, int, int]]:
    """-> [(tile_id, run_length, offset, length)]"""
    n, i = varint(buf, 0)
    ids, last = [], 0
    for _ in range(n):
        d, i = varint(buf, i)
        last += d
        ids.append(last)
    runs, lens, offs = [], [], []
    for _ in range(n):
        v, i = varint(buf, i)
        runs.append(v)
    for _ in range(n):
        v, i = varint(buf, i)
        lens.append(v)
    for k in range(n):
        v, i = varint(buf, i)
        offs.append(offs[k - 1] + lens[k - 1] if v == 0 and k > 0 else v - 1)
    return list(zip(ids, runs, offs, lens))


def tile_id_to_zxy(tid: int) -> tuple[int, int, int]:
    acc = z = 0
    while acc + (1 << (2 * z)) <= tid:
        acc += 1 << (2 * z)
        z += 1
    t, n, x, y, s = tid - acc, 1 << z, 0, 0, 1
    while s < n:
        rx = 1 & (t // 2)
        ry = 1 & (t ^ rx)
        if ry == 0:
            if rx == 1:
                x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        x, y = x + s * rx, y + s * ry
        t //= 4
        s *= 2
    return z, x, y


def read_pmtiles(path: Path) -> tuple[dict, dict, list[tuple[int, int, int]]]:
    """-> (header, metadata, [(tile_id, run_length, length)]) for every tile entry."""
    with open(path, "rb") as f:
        h = f.read(127)
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise SystemExit(f"{path} is not a PMTiles v3 file")
        q = lambda o: struct.unpack_from("<Q", h, o)[0]  # noqa: E731
        hdr = {"root_offset": q(8), "root_length": q(16), "meta_offset": q(24), "meta_length": q(32),
               "leaf_offset": q(40), "leaf_length": q(48), "addressed_tiles": q(72), "tile_entries": q(80),
               "tile_contents": q(88), "internal_compression": h[97], "tile_compression": h[98],
               "min_zoom": h[100], "max_zoom": h[101]}
        ic = hdr["internal_compression"]

        def read(off: int, length: int) -> bytes:
            f.seek(off)
            return f.read(length)

        meta = json.loads(decompress(read(hdr["meta_offset"], hdr["meta_length"]), ic) or b"{}")
        tiles: list[tuple[int, int, int]] = []
        stack = [(hdr["root_offset"], hdr["root_length"])]
        while stack:
            off, length = stack.pop()
            for tid, run, o, ln in parse_directory(decompress(read(off, length), ic)):
                if run == 0:                                   # pointer to a leaf directory
                    stack.append((hdr["leaf_offset"] + o, ln))
                else:
                    tiles.append((tid, run, ln))
    return hdr, meta, tiles


def strategies(meta: dict) -> list[dict]:
    s = meta.get("strategies")
    if isinstance(s, str):
        s = json.loads(s)
    return [dict(z=z, **d) for z, d in enumerate(s or []) if d]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pmtiles", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--tippecanoe", default=None, help="tippecanoe version string to record")
    ap.add_argument("--layer-strategies", nargs="*", default=[], metavar="LAYER=FILE",
                    help="tippecanoe outputs per layer, to record features dropped per zoom")
    a = ap.parse_args()

    hdr, meta, tiles = read_pmtiles(a.pmtiles)
    per_zoom: dict[int, list[int]] = {}
    addressed: dict[int, int] = {}
    largest = []
    for tid, run, ln in tiles:
        z, x, y = tile_id_to_zxy(tid)
        per_zoom.setdefault(z, []).append(ln)
        addressed[z] = addressed.get(z, 0) + run
        largest.append((ln, z, x, y))
    largest.sort(reverse=True)

    def q95(v: list[int]) -> float:
        return sorted(v)[max(0, int(round(0.95 * len(v))) - 1)]

    zoom_table = {str(z): {"tiles": addressed[z], "unique": len(v), "total_kb": round(sum(v) / 1024),
                           "median_kb": round(statistics.median(v) / 1024, 1), "p95_kb": round(q95(v) / 1024, 1),
                           "max_kb": round(max(v) / 1024, 1)}
                  for z, v in sorted(per_zoom.items())}
    result = {
        "file": a.pmtiles.name, "bytes": a.pmtiles.stat().st_size,
        "tile_compression": COMPRESSION.get(hdr["tile_compression"], hdr["tile_compression"]),
        "zoom": [hdr["min_zoom"], hdr["max_zoom"]],
        "addressed_tiles": hdr["addressed_tiles"], "tile_contents": hdr["tile_contents"],
        "layers": [[l["id"], l.get("minzoom"), l.get("maxzoom")] for l in meta.get("vector_layers", [])],
        "per_zoom": zoom_table,
        "largest_tiles": [{"z": z, "x": x, "y": y, "kb": round(ln / 1024, 1)} for ln, z, x, y in largest[:5]],
        "tippecanoe": a.tippecanoe,
        "built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    drops = {}
    for spec in a.layer_strategies:
        name, _, path = spec.partition("=")
        drops[name] = strategies(read_pmtiles(Path(path))[1])
    if drops:
        result["tippecanoe_strategies"] = drops

    text = json.dumps(result, indent=1)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    print(f"{a.pmtiles.name}: {result['bytes'] / 1e6:.1f} MB, {hdr['addressed_tiles']} tiles, zoom {result['zoom']}")
    print(f"{'z':>3} {'tiles':>7} {'total KB':>9} {'median':>7} {'p95':>7} {'max KB':>7}")
    for z, r in zoom_table.items():
        print(f"{z:>3} {r['tiles']:>7} {r['total_kb']:>9} {r['median_kb']:>7} {r['p95_kb']:>7} {r['max_kb']:>7}")
    for name, rows in drops.items():
        dropped = [(r["z"], r["dropped_as_needed"]) for r in rows if r.get("dropped_as_needed")]
        print(f"{name}: features dropped per zoom {dropped or 'none'}")


if __name__ == "__main__":
    main()
