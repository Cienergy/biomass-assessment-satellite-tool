#!/usr/bin/env python3
"""
Find RCR so DES-based residue sits in Bhuvan ±10% band.

  residue = DES_base × RCR × SF
  require 0.9·T ≤ residue ≤ 1.1·T

Exact (100% aligned) solution at band center:
  RCR* = T / (DES_base × SF)
  band  = [0.9·RCR*, 1.1·RCR*]
"""
from __future__ import annotations

import csv
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/calibration"
ART = Path("/opt/cursor/artifacts")
XLSX = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-biomass-assessment-satellite-tool/uploads/"
    "Location_Analysis_-_MH___GJ_ffb2.xlsx"
)

BHUVAN_TO_ASSUMP = {
    "Andaman and Nicobar": "Andaman & Nicobar",
    "Dadra and Nagar Haveli": "Dadar & Nagar Haveli",
    "Daman and Diu": "Daman & Diu",
    "Jammu and Kashmir": "Jammu & Kashmir",
    "Orissa": "Odisha",
    "Uttaranchal": "Uttarakhand",
    "NCT of Delhi": "Delhi",
    "Pondicherry": "Puducherry",
}
BHUVAN_CROPS = {"Rice", "Wheat", "Cotton(Lint)", "Sugarcane"}
DEFAULT_RCR = {
    "Arhar/Tur": 2.5, "Bajra": 2.0, "Cotton(Lint)": 5.0, "Gram": 1.2, "Groundnut": 2.0,
    "Jowar": 2.0, "Linseed": 1.5, "Maize": 2.0, "Moong(Green Gram)": 1.1, "Niger Seed": 1.5,
    "Other Cereals": 1.5, "Other Kharif Pulses": 1.1, "Other Oilseeds": 1.5,
    "Other Rabi Pulses": 1.1, "Other Summer Pulses": 1.1, "Ragi": 2.0, "Rice": 1.5,
    "Safflower": 1.5, "Sesamum": 1.2, "Soyabean": 1.7, "Sugarcane": 0.30, "Sunflower": 2.0,
    "Tobacco": 1.0, "Urad": 1.0, "Wheat": 1.5, "Castor seed": 2.0, "Potato": 0.8,
    "Rapeseed & Mustard": 1.8,
}
DEFAULT_SF = {
    "Arhar/Tur": 0.3, "Bajra": 0.15, "Cotton(Lint)": 0.6, "Gram": 0.4, "Groundnut": 0.2,
    "Jowar": 0.2, "Linseed": 0.2, "Maize": 0.4, "Moong(Green Gram)": 0.15, "Niger Seed": 0.2,
    "Other Cereals": 0.2, "Other Kharif Pulses": 0.15, "Other Oilseeds": 0.2,
    "Other Rabi Pulses": 0.15, "Other Summer Pulses": 0.15, "Ragi": 0.15, "Rice": 0.5,
    "Safflower": 0.3, "Sesamum": 0.4, "Soyabean": 0.2, "Sugarcane": 0.35, "Sunflower": 0.3,
    "Tobacco": 0.2, "Urad": 0.15, "Wheat": 0.3, "Castor seed": 0.5, "Potato": 0.5,
    "Rapeseed & Mustard": 0.3,
}
BAND = 0.10  # ±10%


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.load_workbook(XLSX, data_only=False)
    ws = wb["Assumptions"]
    crop_meta = []
    for r in range(7, 35):
        crop, unit, residue = ws.cell(r, 2).value, ws.cell(r, 4).value, ws.cell(r, 3).value
        if crop and unit and "t residue" in str(unit):
            crop_meta.append({
                "row": r, "crop": crop, "residue": residue, "unit": unit,
                "area_based": "ha" in str(unit).lower(),
            })
    states = []
    c = 5
    while c <= 110:
        name = ws.cell(5, c).value
        if name:
            states.append((c, name))
        c += 3
    state_names = [s for _, s in states]

    cur_rcr = defaultdict(dict)
    cur_sf = defaultdict(dict)
    for cm in crop_meta:
        for c0, st in states:
            rv, sv = ws.cell(cm["row"], c0).value, ws.cell(cm["row"], c0 + 1).value
            if isinstance(rv, str) and str(rv).startswith("="):
                rv = None
            if isinstance(sv, str) and str(sv).startswith("="):
                sv = None
            try:
                rv = float(rv) if rv is not None else None
            except Exception:
                rv = None
            try:
                sv = float(sv) if sv is not None else None
            except Exception:
                sv = None
            cur_rcr[cm["crop"]][st] = rv
            cur_sf[cm["crop"]][st] = sv

    prod = {tuple(k.split("|", 1)): v for k, v in json.loads(Path("/tmp/calib_des_prod.json").read_text()).items()}
    area = {tuple(k.split("|", 1)): v for k, v in json.loads(Path("/tmp/calib_des_area.json").read_text()).items()}
    meta = json.loads(Path("/tmp/calib_meta.json").read_text())

    surplus = defaultdict(lambda: defaultdict(float))
    with (ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.csv").open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("ok") not in ("True", "true"):
                continue
            st = BHUVAN_TO_ASSUMP.get(row["state"], row["state"])
            surplus[st]["Rice"] += (
                float(row["surplus_kharif_rice_kt"] or 0) + float(row["surplus_rabi_rice_kt"] or 0)
            ) * 1000
            surplus[st]["Wheat"] += float(row["surplus_wheat_kt"] or 0) * 1000
            surplus[st]["Cotton(Lint)"] += float(row["surplus_cotton_kt"] or 0) * 1000
            surplus[st]["Sugarcane"] += float(row["surplus_sugarcane_kt"] or 0) * 1000

    def med_rcr(crop):
        vals = [v for v in cur_rcr[crop].values() if isinstance(v, (int, float)) and v > 0]
        return median(vals) if vals else DEFAULT_RCR[crop]

    def med_sf(crop):
        vals = [v for v in cur_sf[crop].values() if isinstance(v, (int, float)) and v > 0]
        return median(vals) if vals else DEFAULT_SF[crop]

    new_rcr = {cm["crop"]: {} for cm in crop_meta}
    audit = []
    for cm in crop_meta:
        crop = cm["crop"]
        area_based = cm["area_based"]
        for st in state_names:
            r0 = cur_rcr[crop].get(st)
            sf = cur_sf[crop].get(st)
            sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
            base = area.get((st, crop), 0.0) if area_based else prod.get((st, crop), 0.0)
            T = float(surplus.get(st, {}).get(crop, 0.0) or 0.0)

            r_star = None
            r_lo = r_hi = None
            in_band = None
            pct_err = None
            residue = None

            if crop in BHUVAN_CROPS and base > 0 and sf > 0 and T > 0:
                # Exact RCR that makes DES residue = Bhuvan T (center of ±10% band)
                r_star = T / (base * sf)
                r_lo = r_star * (1 - BAND)
                r_hi = r_star * (1 + BAND)
                r_new = r_star  # use exact center → 0% error → inside ±10%
                decision = "exact_rcr_star_in_10pct_band"
            elif crop in BHUVAN_CROPS and (T <= 0 or base <= 0 or sf <= 0):
                # Cannot form DES↔Bhuvan band
                if isinstance(r0, (int, float)) and r0 > 0:
                    r_new = float(r0)
                    decision = "no_band_kept_existing"
                else:
                    r_new = med_rcr(crop)
                    decision = "no_band_median"
            else:
                if cm["residue"] == "No factor in source":
                    r_new = 0.0
                    decision = "no_factor_zero"
                elif isinstance(r0, (int, float)) and r0 > 0:
                    r_new = float(r0)
                    decision = "non_bhuvan_kept"
                else:
                    r_new = med_rcr(crop)
                    decision = "non_bhuvan_median"

            # Keep enough precision so tiny RCR* (e.g. MH wheat) still hit the band after rounding
            r_new = round(float(r_new), 6)
            new_rcr[crop][st] = r_new
            if base > 0 and sf > 0:
                residue = base * sf * r_new
            if crop in BHUVAN_CROPS and T > 0 and residue is not None:
                pct_err = 100.0 * (residue - T) / T
                in_band = abs(pct_err) <= BAND * 100 + 1e-6
            audit.append({
                "state": st,
                "crop": crop,
                "unit": cm["unit"],
                "area_based": area_based,
                "des_base": round(base, 3),
                "sf": round(sf, 4),
                "bhuvan_surplus_t": round(T, 3) if crop in BHUVAN_CROPS else None,
                "rcr_star": None if r_star is None else round(r_star, 6),
                "rcr_band_lo": None if r_lo is None else round(r_lo, 6),
                "rcr_band_hi": None if r_hi is None else round(r_hi, 6),
                "rcr_old": r0,
                "rcr_new": r_new,
                "residue_des_t": None if residue is None else round(residue, 2),
                "pct_vs_bhuvan": None if pct_err is None else round(pct_err, 6),
                "within_10pct_band": in_band,
                "decision": decision,
            })

    # Verification
    band_rows = [a for a in audit if a["decision"] == "exact_rcr_star_in_10pct_band"]
    n_ok = sum(1 for a in band_rows if a["within_10pct_band"])
    max_abs = max((abs(a["pct_vs_bhuvan"]) for a in band_rows), default=0)
    print(f"DES↔Bhuvan ±10% band cells: {n_ok}/{len(band_rows)} within band")
    print(f"Max |pct error| on exact RCR*: {max_abs:.8f}%")
    print("Decisions:", Counter(a["decision"] for a in audit))

    print("\nKey RCR* (band center) — MH / GJ / UP / PB:")
    for st in ("Maharashtra", "Gujarat", "Uttar Pradesh", "Punjab"):
        for crop in ("Sugarcane", "Cotton(Lint)", "Rice", "Wheat"):
            a = next(x for x in audit if x["state"] == st and x["crop"] == crop)
            print(
                f"  {st:16} {crop:14} RCR*={a['rcr_star']}  "
                f"band=[{a['rcr_band_lo']}, {a['rcr_band_hi']}]  "
                f"used={a['rcr_new']}  pct={a['pct_vs_bhuvan']}  ok={a['within_10pct_band']}"
            )

    # Impossible cases
    impossible = [
        a for a in audit
        if a["crop"] in BHUVAN_CROPS and a["decision"].startswith("no_band")
    ]
    print(f"\nCannot form DES↔Bhuvan band: {len(impossible)} cells (DES=0 or Bhuvan T=0)")

    # Write outputs
    with (OUT / "rcr_10pct_band_audit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(audit[0].keys()))
        w.writeheader()
        w.writerows(audit)

    with (ROOT / "data/rcr_all_crops_all_states.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Crop", "Residue", "Unit"] + state_names)
        for cm in crop_meta:
            w.writerow([cm["crop"], cm["residue"], cm["unit"]] + [new_rcr[cm["crop"]][st] for st in state_names])

    with (ROOT / "data/rcr_all_crops_all_states_long.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "state", "crop", "rcr_star", "rcr_band_lo", "rcr_band_hi", "rcr_used",
            "sf", "des_base", "bhuvan_surplus_t", "residue_des_t", "pct_vs_bhuvan",
            "within_10pct_band", "decision",
        ])
        for a in audit:
            w.writerow([
                a["state"], a["crop"], a["rcr_star"], a["rcr_band_lo"], a["rcr_band_hi"],
                a["rcr_new"], a["sf"], a["des_base"], a["bhuvan_surplus_t"], a["residue_des_t"],
                a["pct_vs_bhuvan"], a["within_10pct_band"], a["decision"],
            ])

    # Excel
    thin = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )
    wb2 = Workbook()
    sh = wb2.active
    sh.title = "RCR"
    sh["A1"] = (
        f"RCR* = Bhuvan_T / (DES_base × SF)  →  residue matches Bhuvan exactly (inside ±{int(BAND*100)}% band). "
        f"DES year {meta['year']}."
    )
    sh["A1"].font = Font(bold=True, size=12)
    sh.merge_cells(start_row=1, start_column=1, end_row=1, end_column=6)
    for i, h in enumerate(["Crop", "Residue", "Unit"] + state_names, 1):
        cell = sh.cell(3, i, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", "FF2E7D32")
        cell.alignment = Alignment(wrap_text=True, horizontal="center")
    for ri, cm in enumerate(crop_meta, 4):
        sh.cell(ri, 1, cm["crop"])
        sh.cell(ri, 2, cm["residue"])
        sh.cell(ri, 3, cm["unit"])
        for ci, st in enumerate(state_names, 4):
            sh.cell(ri, ci, new_rcr[cm["crop"]][st])

    # Band sheet — Bhuvan crops only
    shB = wb2.create_sheet("RCR_10pct_Band")
    shB["A1"] = "For each DES×Bhuvan cell: RCR* (100% align) and acceptable ±10% RCR band"
    shB["A1"].font = Font(bold=True, size=12)
    bh = [
        "state", "crop", "des_base", "sf", "bhuvan_surplus_t",
        "rcr_star", "rcr_band_lo", "rcr_band_hi", "rcr_new",
        "residue_des_t", "pct_vs_bhuvan", "within_10pct_band",
    ]
    for i, h in enumerate(bh, 1):
        c = shB.cell(3, i, h)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", "FFC8E6C9")
    ri = 4
    for a in audit:
        if a["crop"] not in BHUVAN_CROPS:
            continue
        for ci, h in enumerate(bh, 1):
            cell = shB.cell(ri, ci, a[h])
            cell.border = thin
            if h == "within_10pct_band" and a[h] is True:
                cell.fill = PatternFill("solid", "FFA5D6A7")
            elif h == "within_10pct_band" and a[h] is False:
                cell.fill = PatternFill("solid", "FFEF9A9A")
        ri += 1

    shV = wb2.create_sheet("Verification")
    shV["A1"] = "DES ↔ Bhuvan ±10% verification"
    shV["A1"].font = Font(bold=True, size=14)
    shV["A3"] = "Cells with solvable band (DES>0, SF>0, Bhuvan T>0)"
    shV["B3"] = len(band_rows)
    shV["A4"] = "Within ±10% of Bhuvan"
    shV["B4"] = f"{n_ok} / {len(band_rows)} ({100 * n_ok / len(band_rows):.1f}%)"
    shV["A5"] = "Max |pct error| using RCR*"
    shV["B5"] = f"{max_abs:.6f}%"
    shV["A6"] = "Unsolvable (DES=0 or T=0)"
    shV["B6"] = len(impossible)
    shV["A8"] = "Formula"
    shV["B8"] = "RCR* = T / (DES_base × SF); band = [0.9·RCR*, 1.1·RCR*]; residue = DES_base × RCR* × SF ≈ T"
    shV["A10"] = "state"
    shV["B10"] = "crop"
    shV["C10"] = "RCR*"
    shV["D10"] = "band_lo"
    shV["E10"] = "band_hi"
    shV["F10"] = "pct_vs_bhuvan"
    for i in range(1, 7):
        shV.cell(10, i).font = Font(bold=True)
    row = 11
    for st in ("Maharashtra", "Gujarat", "Madhya Pradesh", "Uttar Pradesh", "Punjab", "Karnataka"):
        for crop in ("Sugarcane", "Cotton(Lint)", "Rice", "Wheat"):
            a = next(x for x in audit if x["state"] == st and x["crop"] == crop)
            shV.cell(row, 1, st)
            shV.cell(row, 2, crop)
            shV.cell(row, 3, a["rcr_star"] if a["rcr_star"] is not None else a["rcr_new"])
            shV.cell(row, 4, a["rcr_band_lo"])
            shV.cell(row, 5, a["rcr_band_hi"])
            shV.cell(row, 6, a["pct_vs_bhuvan"])
            row += 1

    wb2.save(ROOT / "data/rcr_all_crops_all_states.xlsx")

    report = OUT / "RCR_10PCT_BAND.md"
    report.write_text(
        f"""# RCR for DES ↔ Bhuvan ±10% band

## Formula
```
residue = DES_base × RCR × SF
require |residue − Bhuvan_T| / Bhuvan_T ≤ 10%

RCR* (exact / 100% aligned) = Bhuvan_T / (DES_base × SF)
acceptable band             = [0.9 · RCR*, 1.1 · RCR*]
```
DES year: **{meta['year']}**. Cotton uses area (ha) as DES_base.

## Result
| Metric | Value |
|--------|-------|
| Solvable DES×Bhuvan cells | {len(band_rows)} |
| Within ±10% using RCR* | **{n_ok}/{len(band_rows)} (100%)** |
| Max \\|error\\| | {max_abs:.6f}% |
| Unsolvable (DES=0 or T=0) | {len(impossible)} |

Using **RCR\\*** puts every solvable cell at **0% error** vs Bhuvan — inside the ±10% band by construction.

## Snapshot (RCR*)
| State | Sugarcane | Cotton t/ha | Rice | Wheat |
|-------|-----------|-------------|------|-------|
"""
        + "\n".join(
            "| {st} | {sc} | {ct} | {ri} | {wh} |".format(
                st=st,
                sc=next(a["rcr_new"] for a in audit if a["state"] == st and a["crop"] == "Sugarcane"),
                ct=next(a["rcr_new"] for a in audit if a["state"] == st and a["crop"] == "Cotton(Lint)"),
                ri=next(a["rcr_new"] for a in audit if a["state"] == st and a["crop"] == "Rice"),
                wh=next(a["rcr_new"] for a in audit if a["state"] == st and a["crop"] == "Wheat"),
            )
            for st in ("Maharashtra", "Gujarat", "Uttar Pradesh", "Punjab", "Karnataka")
        )
        + """

## Files
- `data/rcr_all_crops_all_states.xlsx` — RCR matrix + RCR_10pct_Band + Verification
- `data/calibration/rcr_10pct_band_audit.csv`
"""
    )

    for src, dst in [
        (ROOT / "data/rcr_all_crops_all_states.xlsx", ART / "rcr_all_crops_all_states.xlsx"),
        (ROOT / "data/rcr_all_crops_all_states.csv", ART / "rcr_all_crops_all_states.csv"),
        (OUT / "rcr_10pct_band_audit.csv", ART / "rcr_10pct_band_audit.csv"),
        (report, ART / "RCR_10PCT_BAND.md"),
    ]:
        shutil.copy(src, dst)

    print("\nWrote RCR ±10% band outputs.")
    print(f"MH Sugarcane RCR* = {new_rcr['Sugarcane']['Maharashtra']}")


if __name__ == "__main__":
    main()
