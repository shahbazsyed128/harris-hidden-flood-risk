"""Phase 8 - statistics and checks for a PMTiles v3 vector tile file (standard library only).

Reports per zoom level: number of tiles, total / median / 95th-percentile / largest tile size (compressed,
as sent over the network) and the number of features per layer; the five largest tiles; the attribute types
recorded by tippecanoe; and - for tippecanoe-built layer files - how many features tippecanoe dropped per
zoom to keep tiles under its size limit. Used for the paper's tile table.

Checks (exit code 1 if one fails), used by src/08_tiles.sh so a broken build never gets deployed:
  --require-number  LAYER:attr,attr   these attributes must be numbers in the tiles (not text)
  --require-zooms   LAYER:min-max     the layer must have features at every zoom in the range

    python src/08_tile_stats.py web/data/flood.pmtiles --out web/data/tiles_build.json \
        [--tippecanoe "tippecanoe v2.79.0"] [--layer-strategies parcels=a.pmtiles tracts=b.pmtiles] \
        [--require-number parcels:c,h,t] [--require-zooms parcels:12-15]

Specs: https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md ,
       https://github.com/mapbox/vector-tile-spec/tree/master/2.1
"""
from __future__ import annotations

import argparse
import gzip
import json
import statistics
import struct
import sys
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
    raise SystemExit(f"compression {COMPRESSION.get(kind, kind)} is not supported")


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


def mvt_layer_counts(tile: bytes) -> dict[str, int]:
    """Number of features per layer in one Mapbox Vector Tile (protobuf: Tile.layers = 3, Layer.name = 1,
    Layer.features = 2)."""
    def skip(buf: bytes, i: int, wt: int) -> int:
        if wt == 0:
            return varint(buf, i)[1]
        if wt == 1:
            return i + 8
        if wt == 2:
            ln, i = varint(buf, i)
            return i + ln
        if wt == 5:
            return i + 4
        raise ValueError(f"unexpected protobuf wire type {wt}")

    counts: dict[str, int] = {}
    i = 0
    while i < len(tile):
        key, i = varint(tile, i)
        if key >> 3 == 3 and key & 7 == 2:
            ln, i = varint(tile, i)
            layer, i = tile[i:i + ln], i + ln
            name, nfeat, j = "", 0, 0
            while j < len(layer):
                k, j = varint(layer, j)
                if k >> 3 == 1 and k & 7 == 2:
                    sl, j = varint(layer, j)
                    name, j = layer[j:j + sl].decode("utf-8"), j + sl
                else:
                    if k >> 3 == 2:
                        nfeat += 1
                    j = skip(layer, j, k & 7)
            counts[name] = counts.get(name, 0) + nfeat
        else:
            i = skip(tile, i, key & 7)
    return counts


def read_pmtiles(path: Path, with_features: bool = False):
    """-> (header, metadata, [(tile_id, run_length, length, {layer: features} | None)])"""
    with open(path, "rb") as f:
        h = f.read(127)
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise SystemExit(f"{path} is not a PMTiles v3 file")
        q = lambda o: struct.unpack_from("<Q", h, o)[0]  # noqa: E731
        hdr = {"root_offset": q(8), "root_length": q(16), "meta_offset": q(24), "meta_length": q(32),
               "leaf_offset": q(40), "leaf_length": q(48), "data_offset": q(56), "addressed_tiles": q(72),
               "tile_entries": q(80), "tile_contents": q(88), "internal_compression": h[97],
               "tile_compression": h[98], "tile_type": h[99], "min_zoom": h[100], "max_zoom": h[101]}
        ic = hdr["internal_compression"]

        def read(off: int, length: int) -> bytes:
            f.seek(off)
            return f.read(length)

        meta = json.loads(decompress(read(hdr["meta_offset"], hdr["meta_length"]), ic) or b"{}")
        entries: list[tuple[int, int, int, int]] = []
        stack = [(hdr["root_offset"], hdr["root_length"])]
        while stack:
            off, length = stack.pop()
            for tid, run, o, ln in parse_directory(decompress(read(off, length), ic)):
                if run == 0:                                   # pointer to a leaf directory
                    stack.append((hdr["leaf_offset"] + o, ln))
                else:
                    entries.append((tid, run, o, ln))
        tiles = []
        cache: dict[int, dict[str, int]] = {}                  # identical tiles share one offset
        for tid, run, o, ln in entries:
            feats = None
            if with_features and hdr["tile_type"] == 1:        # 1 = Mapbox Vector Tile
                if o not in cache:
                    cache[o] = mvt_layer_counts(decompress(read(hdr["data_offset"] + o, ln), hdr["tile_compression"]))
                feats = cache[o]
            tiles.append((tid, run, ln, feats))
    return hdr, meta, tiles


def strategies(meta: dict) -> list[dict]:
    s = meta.get("strategies")
    if isinstance(s, str):
        s = json.loads(s)
    return [dict(z=z, **d) for z, d in enumerate(s or []) if d]


def attribute_types(meta: dict) -> dict[str, dict[str, str]]:
    st = meta.get("tilestats")
    if isinstance(st, str):
        st = json.loads(st)
    return {L["layer"]: {a["attribute"]: a["type"] for a in L.get("attributes", [])} for L in (st or {}).get("layers", [])}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pmtiles", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--tippecanoe", default=None, help="tippecanoe version string to record")
    ap.add_argument("--layer-strategies", nargs="*", default=[], metavar="LAYER=FILE",
                    help="tippecanoe outputs per layer, to record features dropped per zoom")
    ap.add_argument("--require-number", nargs="*", default=[], metavar="LAYER:a,b")
    ap.add_argument("--require-zooms", nargs="*", default=[], metavar="LAYER:min-max")
    a = ap.parse_args()

    hdr, meta, tiles = read_pmtiles(a.pmtiles, with_features=True)
    sizes: dict[int, list[int]] = {}
    addressed: dict[int, int] = {}
    features: dict[int, dict[str, int]] = {}
    largest = []
    for tid, run, ln, feats in tiles:
        z, x, y = tile_id_to_zxy(tid)
        sizes.setdefault(z, []).append(ln)
        addressed[z] = addressed.get(z, 0) + run
        for layer, n in (feats or {}).items():
            features.setdefault(z, {})[layer] = features.get(z, {}).get(layer, 0) + n * run
        largest.append((ln, z, x, y))
    largest.sort(reverse=True)
    layer_names = [l["id"] for l in meta.get("vector_layers", [])]

    def q95(v: list[int]) -> float:
        return sorted(v)[max(0, int(round(0.95 * len(v))) - 1)]

    zoom_table = {str(z): {"tiles": addressed[z], "unique": len(v), "total_kb": round(sum(v) / 1024),
                           "median_kb": round(statistics.median(v) / 1024, 1), "p95_kb": round(q95(v) / 1024, 1),
                           "max_kb": round(max(v) / 1024, 1),
                           "features": {L: features.get(z, {}).get(L, 0) for L in layer_names}}
                  for z, v in sorted(sizes.items())}
    types = attribute_types(meta)
    result = {
        "file": a.pmtiles.name, "bytes": a.pmtiles.stat().st_size,
        "tile_compression": COMPRESSION.get(hdr["tile_compression"], hdr["tile_compression"]),
        "zoom": [hdr["min_zoom"], hdr["max_zoom"]],
        "addressed_tiles": hdr["addressed_tiles"], "tile_contents": hdr["tile_contents"],
        "layers": [[l["id"], l.get("minzoom"), l.get("maxzoom")] for l in meta.get("vector_layers", [])],
        "attribute_types": types,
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

    # checks
    problems = []
    for spec in a.require_number:
        layer, _, attrs = spec.partition(":")
        for attr in attrs.split(","):
            got = types.get(layer, {}).get(attr)
            if got != "number":
                problems.append(f"{layer}.{attr} is {got or 'missing'} in the tiles, expected number")
    for spec in a.require_zooms:
        layer, _, rng = spec.partition(":")
        lo, _, hi = rng.partition("-")
        for z in range(int(lo), int(hi or lo) + 1):
            if features.get(z, {}).get(layer, 0) == 0:
                problems.append(f"layer {layer} has no features at zoom {z}")
    result["checks"] = {"passed": not problems, "problems": problems}

    text = json.dumps(result, indent=1)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    print(f"{a.pmtiles.name}: {result['bytes'] / 1e6:.1f} MB, {hdr['addressed_tiles']} tiles, zoom {result['zoom']}")
    head = f"{'z':>3} {'tiles':>7} {'total KB':>9} {'median':>7} {'p95':>7} {'max KB':>7}"
    print(head + "".join(f" {L + ' feats':>15}" for L in layer_names))
    for z, r in zoom_table.items():
        print(f"{z:>3} {r['tiles']:>7} {r['total_kb']:>9} {r['median_kb']:>7} {r['p95_kb']:>7} {r['max_kb']:>7}"
              + "".join(f" {r['features'][L]:>15,}" for L in layer_names))
    print("attribute types:", json.dumps(types))
    for name, rows in drops.items():
        dropped = [(r["z"], r["dropped_as_needed"]) for r in rows if r.get("dropped_as_needed")]
        print(f"{name}: features dropped per zoom {dropped or 'none'}")
    if problems:
        print("CHECK FAILED:\n  " + "\n  ".join(problems), file=sys.stderr)
        sys.exit(1)
    print("checks passed")


if __name__ == "__main__":
    main()
