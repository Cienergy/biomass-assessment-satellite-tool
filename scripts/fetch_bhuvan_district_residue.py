#!/usr/bin/env python3
"""Fetch Bhuvan JAIVOORJA surplus/gross/bioenergy residue for each India district.

Posts WKT POINT + POLYGON AOI to analysis/getBioPotential.php for every district.
MultiPolygon districts use a convex-hull AOI over all exterior rings so islands /
split parts are not dropped.
"""
from __future__ import annotations

import csv
import json
import math
import re
import ssl
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISTRICTS = ROOT / "data/bhuvan/india_districts.geojson"
OUT_CSV = ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.csv"
OUT_JSONL = ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.jsonl"
API = "https://bhuvan-app1.nrsc.gov.in/bioenergy/analysis/getBioPotential.php"

LAYERS = ",".join(
    [
        "p1_kharifrice_surplusbiomass",
        "p1_rabirice_surplusbiomass",
        "p1_wheat_surplusbiomass",
        "p1_cotton_surplusbiomass",
        "p1_sugarcane_surplusbiomass",
        "p1_kharifrice_grossbiomass",
        "p1_rabirice_grossbiomass",
        "p1_wheat_grossbiomass",
        "p1_cotton_grossbiomass",
        "p1_sugarcane_grossbiomass",
        "p1_kharifrice_bioenergy",
        "p1_rabirice_bioenergy",
        "p1_wheat_bioenergy",
        "p1_cotton_bioenergy",
        "p1_sugarcane_bioenergy",
        "p1_total_bioenergy",
    ]
)

CROP_COLS = ["kharif_rice", "rabi_rice", "wheat", "cotton", "sugarcane", "total"]
CTX = ssl.create_default_context()


def simplify_ring(coords, max_pts=60):
    if len(coords) <= max_pts:
        ring = list(coords)
    else:
        step = max(1, len(coords) // max_pts)
        ring = coords[::step]
    if not ring:
        return ring
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    return ring


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def convex_hull(points):
    """Andrew's monotone chain; points are (lon, lat)."""
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) <= 2:
        return pts
    lower = []
    for p in pts:
        while len(lower) >= 2 and _cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and _cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def geom_parts(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [poly[0] for poly in geom["coordinates"]]


def _ring_bbox_area(exterior):
    xs = [c[0] for c in exterior]
    ys = [c[1] for c in exterior]
    return (max(xs) - min(xs)) * (max(ys) - min(ys)), xs, ys


def ring_to_wkt(exterior):
    exterior = simplify_ring([(c[0], c[1]) for c in exterior], 60)
    xs = [c[0] for c in exterior]
    ys = [c[1] for c in exterior]
    lon = sum(xs) / len(xs)
    lat = sum(ys) / len(ys)
    lon = min(max(lon, min(xs)), max(xs))
    lat = min(max(lat, min(ys)), max(ys))
    ring = ", ".join(f"{x} {y}" for x, y in exterior)
    return f"POINT({lon} {lat})", f"POLYGON(({ring}))", lon, lat


def geom_aois(geom):
    """Return list of (point,poly,lon,lat) AOIs.

    Single Polygon -> one AOI.
    MultiPolygon -> one AOI per significant part (no convex-hull expansion,
    so adjacent-district sums do not double-count).
    """
    parts = geom_parts(geom)
    scored = []
    for exterior in parts:
        area, _, _ = _ring_bbox_area(exterior)
        scored.append((area, exterior))
    scored.sort(reverse=True)
    if not scored:
        return []
    # keep parts >= 5% of largest, max 6 parts
    largest = scored[0][0] or 1.0
    keep = [ext for area, ext in scored if area >= 0.05 * largest][:6]
    return [ring_to_wkt(ext) for ext in keep]


def geom_to_wkt_and_centroid(geom):
    """Compatibility helper: primary (largest) AOI."""
    aois = geom_aois(geom)
    return aois[0]


def parse_num(text: str):
    text = text.strip()
    if text in {"", "-", "NS", "N/A", "NA"}:
        return None
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def parse_response(html: str) -> dict:
    out = {
        "fetch_area_sq_km": None,
        "api_state": None,
        "api_district": None,
        "gross_kt": {},
        "surplus_kt": {},
        "bioenergy_gj": {},
    }
    m = re.search(r"Fetch Area \(in Sq\. Km\.\).*?<td[^>]*>([^<]+)</td>", html, re.S | re.I)
    if m:
        out["fetch_area_sq_km"] = parse_num(m.group(1))
    m = re.search(r"State of Site Location.*?<td[^>]*>([^<]+)</td>", html, re.S | re.I)
    if m:
        out["api_state"] = m.group(1).strip()
    m = re.search(r"District of Site Location.*?<td[^>]*>([^<]+)</td>", html, re.S | re.I)
    if m:
        out["api_district"] = m.group(1).strip()

    def grab_row(label: str) -> dict:
        vals = {}
        pat = rf"{re.escape(label)}.*?</td>(.*?)</tr>"
        m = re.search(pat, html, re.S | re.I)
        if not m:
            return vals
        cells = re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S | re.I)
        clean = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
        for crop, val in zip(CROP_COLS, clean):
            vals[crop] = parse_num(val)
        return vals

    out["gross_kt"] = grab_row("Gross Biomass over fetch area")
    out["surplus_kt"] = grab_row("Surplus biomass over fetch area")
    out["bioenergy_gj"] = grab_row("Bioenergy potential over fetch area")
    return out


def post_aoi(point: str, poly: str, retries: int = 4) -> dict:
    payload = urllib.parse.urlencode(
        {"bio_layers": LAYERS, "poi_geom": point, "aoi_geom": poly}
    ).encode()
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(API, data=payload, method="POST")
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            req.add_header("User-Agent", "Mozilla/5.0 biomass-assessment-refetch")
            with urllib.request.urlopen(req, context=CTX, timeout=150) as resp:
                body = resp.read().decode("utf-8", "replace")
            if "No layer queried" in body:
                raise RuntimeError("API returned No layer queried")
            return parse_response(body)
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
            time.sleep(1.5 * attempt)
    raise RuntimeError(last_err or "unknown API error")


def _sum_optional(vals):
    nums = [v for v in vals if isinstance(v, (int, float))]
    return sum(nums) if nums else None


def query_district(feature: dict, retries: int = 4) -> dict:
    props = feature["properties"]
    state = props.get("NAME_1")
    district = props.get("NAME_2")
    aois = geom_aois(feature["geometry"])
    lon = lat = None
    try:
        parsed_parts = []
        for i, (point, poly, plon, plat) in enumerate(aois):
            if i == 0:
                lon, lat = plon, plat
            parsed_parts.append(post_aoi(point, poly, retries=retries))
        # Sum biomass over parts; take identity fields from largest part
        primary = parsed_parts[0]
        gross = {k: _sum_optional([p["gross_kt"].get(k) for p in parsed_parts]) for k in CROP_COLS}
        surplus = {k: _sum_optional([p["surplus_kt"].get(k) for p in parsed_parts]) for k in CROP_COLS}
        bio = {k: _sum_optional([p["bioenergy_gj"].get(k) for p in parsed_parts]) for k in CROP_COLS}
        area = _sum_optional([p.get("fetch_area_sq_km") for p in parsed_parts])
        return {
            "state": state,
            "district": district,
            "centroid_lon": lon,
            "centroid_lat": lat,
            "ok": True,
            "error": None,
            "n_aoi_parts": len(parsed_parts),
            **{f"gross_{k}_kt": gross[k] for k in CROP_COLS},
            **{f"surplus_{k}_kt": surplus[k] for k in CROP_COLS},
            **{f"bioenergy_{k}_gj": bio[k] for k in CROP_COLS},
            "fetch_area_sq_km": area,
            "api_state": primary["api_state"],
            "api_district": primary["api_district"],
        }
    except Exception as e:  # noqa: BLE001
        return {
            "state": state,
            "district": district,
            "centroid_lon": lon,
            "centroid_lat": lat,
            "ok": False,
            "error": str(e),
            "n_aoi_parts": len(aois),
        }

def main():
    data = json.loads(DISTRICTS.read_text())
    features = data["features"]
    print(f"districts={len(features)} api={API}", flush=True)
    rows = []
    OUT_JSONL.write_text("")
    workers = 10
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(query_district, ft): i for i, ft in enumerate(features)}
        done = 0
        for fut in as_completed(futs):
            row = fut.result()
            rows.append(row)
            with OUT_JSONL.open("a") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            done += 1
            if done % 25 == 0 or done == len(features):
                ok = sum(1 for r in rows if r.get("ok"))
                print(f"progress {done}/{len(features)} ok={ok}", flush=True)

    rows.sort(key=lambda r: (r.get("state") or "", r.get("district") or ""))
    fieldnames = [
        "state",
        "district",
        "api_state",
        "api_district",
        "centroid_lon",
        "centroid_lat",
        "fetch_area_sq_km",
        "n_aoi_parts",
        "ok",
        "error",
    ]
    for metric in ("gross", "surplus"):
        for crop in CROP_COLS:
            fieldnames.append(f"{metric}_{crop}_kt")
    for crop in CROP_COLS:
        fieldnames.append(f"bioenergy_{crop}_gj")

    with OUT_CSV.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    ok = sum(1 for r in rows if r.get("ok"))
    print(f"wrote {OUT_CSV} rows={len(rows)} ok={ok}", flush=True)


if __name__ == "__main__":
    main()
