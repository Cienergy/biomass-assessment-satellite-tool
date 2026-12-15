#!/usr/bin/env python3
"""Fetch Bhuvan JAIVOORJA surplus/gross/bioenergy residue for each India district."""
from __future__ import annotations

import csv
import json
import re
import ssl
import time
import urllib.error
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


def simplify_ring(coords, max_pts=50):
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


def geom_to_wkt_and_centroid(geom):
    if geom["type"] == "Polygon":
        exterior = geom["coordinates"][0]
    else:
        best = None
        best_area = -1.0
        for poly in geom["coordinates"]:
            exterior = poly[0]
            xs = [c[0] for c in exterior]
            ys = [c[1] for c in exterior]
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
            if area > best_area:
                best_area = area
                best = exterior
        exterior = best
    exterior = simplify_ring(exterior, 50)
    xs = [c[0] for c in exterior]
    ys = [c[1] for c in exterior]
    lon = sum(xs) / len(xs)
    lat = sum(ys) / len(ys)
    # clamp point into bbox
    lon = min(max(lon, min(xs)), max(xs))
    lat = min(max(lat, min(ys)), max(ys))
    ring = ", ".join(f"{x} {y}" for x, y in exterior)
    return f"POINT({lon} {lat})", f"POLYGON(({ring}))", lon, lat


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
    # basic info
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


def query_district(feature: dict, retries: int = 3) -> dict:
    props = feature["properties"]
    state = props.get("NAME_1")
    district = props.get("NAME_2")
    point, poly, lon, lat = geom_to_wkt_and_centroid(feature["geometry"])
    payload = urllib.parse.urlencode(
        {"bio_layers": LAYERS, "poi_geom": point, "aoi_geom": poly}
    ).encode()
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(API, data=payload, method="POST")
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            req.add_header("User-Agent", "Mozilla/5.0 biomass-assessment-bot")
            with urllib.request.urlopen(req, context=CTX, timeout=120) as resp:
                body = resp.read().decode("utf-8", "replace")
            parsed = parse_response(body)
            row = {
                "state": state,
                "district": district,
                "centroid_lon": lon,
                "centroid_lat": lat,
                "ok": True,
                "error": None,
                **{f"gross_{k}_kt": parsed["gross_kt"].get(k) for k in CROP_COLS},
                **{f"surplus_{k}_kt": parsed["surplus_kt"].get(k) for k in CROP_COLS},
                **{f"bioenergy_{k}_gj": parsed["bioenergy_gj"].get(k) for k in CROP_COLS},
                "fetch_area_sq_km": parsed["fetch_area_sq_km"],
                "api_state": parsed["api_state"],
                "api_district": parsed["api_district"],
            }
            return row
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
            time.sleep(1.5 * attempt)
    return {
        "state": state,
        "district": district,
        "centroid_lon": lon,
        "centroid_lat": lat,
        "ok": False,
        "error": last_err,
    }


def main():
    data = json.loads(DISTRICTS.read_text())
    features = data["features"]
    print(f"districts={len(features)}", flush=True)
    rows = []
    OUT_JSONL.write_text("")
    workers = 8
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

    # stable order
    rows.sort(key=lambda r: (r.get("state") or "", r.get("district") or ""))
    fieldnames = [
        "state",
        "district",
        "api_state",
        "api_district",
        "centroid_lon",
        "centroid_lat",
        "fetch_area_sq_km",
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
