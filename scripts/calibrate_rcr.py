#!/usr/bin/env python3
"""Step-by-step RCR calibration using DES production and fresh Bhuvan surplus."""
from __future__ import annotations

import csv
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/calibration"
XLSX = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-biomass-assessment-satellite-tool/uploads/"
    "Location_Analysis_-_MH___GJ_ffb2.xlsx"
)
ART = Path("/opt/cursor/artifacts")

RCR_BAND = {
    "Rice": (0.8, 2.5),
    "Wheat": (0.8, 2.5),
    "Sugarcane": (0.20, 0.45),
    "Cotton(Lint)": (1.0, 12.0),
}
BHUVAN_CROPS = set(RCR_BAND)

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


def load_assumptions():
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
    cur_rcr, cur_sf = defaultdict(dict), defaultdict(dict)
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
    return crop_meta, states, [s for _, s in states], cur_rcr, cur_sf


def build_bhuvan_state():
    path = ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.csv"
    surplus = defaultdict(lambda: defaultdict(float))
    gross = defaultdict(lambda: defaultdict(float))
    n_ok = defaultdict(int)
    n_fail = defaultdict(int)
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            st = BHUVAN_TO_ASSUMP.get(row["state"], row["state"])
            if row.get("ok") not in ("True", "true", True):
                n_fail[st] += 1
                continue
            n_ok[st] += 1
            rice = (float(row["surplus_kharif_rice_kt"] or 0) + float(row["surplus_rabi_rice_kt"] or 0)) * 1000
            wheat = float(row["surplus_wheat_kt"] or 0) * 1000
            cotton = float(row["surplus_cotton_kt"] or 0) * 1000
            sugar = float(row["surplus_sugarcane_kt"] or 0) * 1000
            surplus[st]["Rice"] += rice
            surplus[st]["Wheat"] += wheat
            surplus[st]["Cotton(Lint)"] += cotton
            surplus[st]["Sugarcane"] += sugar
            gross[st]["Rice"] += (float(row["gross_kharif_rice_kt"] or 0) + float(row["gross_rabi_rice_kt"] or 0)) * 1000
            gross[st]["Wheat"] += float(row["gross_wheat_kt"] or 0) * 1000
            gross[st]["Cotton(Lint)"] += float(row["gross_cotton_kt"] or 0) * 1000
            gross[st]["Sugarcane"] += float(row["gross_sugarcane_kt"] or 0) * 1000

    rows = []
    for st in sorted(surplus):
        for crop in ["Rice", "Wheat", "Cotton(Lint)", "Sugarcane"]:
            rows.append({
                "state": st, "crop": crop,
                "bhuvan_surplus_t": round(surplus[st][crop], 3),
                "bhuvan_gross_t": round(gross[st][crop], 3),
                "districts_ok": n_ok[st], "districts_fail": n_fail[st],
            })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "step2_bhuvan_state_surplus_fresh.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return surplus, gross, n_ok, n_fail


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    # Require fresh fetch
    csv_path = ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.csv"
    if not csv_path.exists():
        raise SystemExit("Fresh Bhuvan CSV missing — run fetch_bhuvan_district_residue.py first")

    with csv_path.open() as fh:
        n = sum(1 for _ in fh) - 1
    print(f"Using fresh Bhuvan district file rows={n}")

    prod = {tuple(k.split("|", 1)): v for k, v in json.loads(Path("/tmp/calib_des_prod.json").read_text()).items()}
    area = {tuple(k.split("|", 1)): v for k, v in json.loads(Path("/tmp/calib_des_area.json").read_text()).items()}
    meta = json.loads(Path("/tmp/calib_meta.json").read_text())

    surplus, gross, n_ok, n_fail = build_bhuvan_state()
    crop_meta, state_cols, state_names, cur_rcr, cur_sf = load_assumptions()

    def med_rcr(crop):
        vals = [v for v in cur_rcr[crop].values() if isinstance(v, (int, float)) and v > 0]
        return median(vals) if vals else DEFAULT_RCR[crop]

    def med_sf(crop):
        vals = [v for v in cur_sf[crop].values() if isinstance(v, (int, float)) and v > 0]
        return median(vals) if vals else DEFAULT_SF[crop]

    audit = []
    new_rcr = {cm["crop"]: {} for cm in crop_meta}

    for cm in crop_meta:
        crop = cm["crop"]
        area_based = cm["area_based"]
        for st in state_names:
            r0 = cur_rcr[crop].get(st)
            s0 = cur_sf[crop].get(st)
            sf = s0 if isinstance(s0, (int, float)) and s0 > 0 else med_sf(crop)
            base = area.get((st, crop), 0.0) if area_based else prod.get((st, crop), 0.0)
            decision = "kept_or_filled"
            detail = {}
            r_new = None

            if crop in BHUVAN_CROPS:
                T = float(surplus.get(st, {}).get(crop, 0.0) or 0.0)
                r_lo, r_hi = RCR_BAND[crop]
                if base > 0 and sf > 0 and T > 0:
                    T_lo, T_hi = 0.9 * T, 1.1 * T
                    E_lo, E_hi = base * sf * r_lo, base * sf * r_hi
                    I_lo, I_hi = max(T_lo, E_lo), min(T_hi, E_hi)
                    e_cur = base * sf * r0 if isinstance(r0, (int, float)) and r0 > 0 else None
                    r_star = T / (base * sf)
                    detail = {
                        "bhuvan_T": T, "r_star": r_star, "e_cur": e_cur,
                        "intersect": [I_lo, I_hi] if I_lo <= I_hi else None,
                        "conflict": None,
                    }
                    if I_lo <= I_hi:
                        if e_cur is not None and I_lo <= e_cur <= I_hi:
                            r_new = float(r0)
                            decision = "keep_already_in_intersection"
                        else:
                            target_E = min(max(T, I_lo), I_hi)
                            r_new = min(max(target_E / (base * sf), r_lo), r_hi)
                            decision = "calibrated_intersection"
                    else:
                        r_new = float(r0) if isinstance(r0, (int, float)) and r0 > 0 else med_rcr(crop)
                        decision = "conflict_keep_des_priority"
                        detail["conflict"] = (
                            f"Bhuvan±10% [{T_lo:.0f},{T_hi:.0f}] ∩ plausible "
                            f"[{E_lo:.0f},{E_hi:.0f}] empty; r*={r_star:.4f}"
                        )
                elif T <= 0 and base > 0:
                    r_new = float(r0) if isinstance(r0, (int, float)) and r0 > 0 else med_rcr(crop)
                    decision = "bhuvan_missing_keep"
                else:
                    if cm["residue"] == "No factor in source":
                        r_new = 0.0
                    elif isinstance(r0, (int, float)) and r0 > 0:
                        r_new = float(r0)
                    else:
                        r_new = med_rcr(crop)
                    decision = "no_base_or_empty"
            else:
                if cm["residue"] == "No factor in source":
                    r_new = 0.0
                    decision = "no_factor_zero"
                elif isinstance(r0, (int, float)) and r0 > 0:
                    r_new = float(r0)
                    decision = "kept_existing"
                else:
                    r_new = med_rcr(crop)
                    decision = "filled_median"

            r_new = round(float(r_new), 4)
            new_rcr[crop][st] = r_new
            audit.append({
                "state": st, "crop": crop, "unit": cm["unit"],
                "rcr_old": r0, "rcr_new": r_new, "sf_used": round(sf, 4),
                "decision": decision,
                "des_base": round(base, 3) if base else 0,
                "base_kind": "area_ha" if area_based else "production_t",
                "bhuvan_surplus_t": detail.get("bhuvan_T"),
                "r_star_bhuvan": None if "r_star" not in detail else round(detail["r_star"], 4),
                "e_old": None if detail.get("e_cur") is None else round(detail["e_cur"], 2),
                "e_new": round(base * sf * r_new, 2) if base and sf else None,
                "intersection_ok": detail.get("intersect") is not None if crop in BHUVAN_CROPS else None,
                "conflict_note": detail.get("conflict"),
            })

    print("decisions", Counter(a["decision"] for a in audit))

    # Write outputs
    with (OUT / "step4_rcr_audit.csv").open("w", newline="") as fh:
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
        w.writerow(["state", "crop", "residue", "unit", "rcr_old", "rcr_new", "surplus_fraction_used", "calibration"])
        amap = {(a["state"], a["crop"]): a for a in audit}
        for cm in crop_meta:
            for st in state_names:
                a = amap[(st, cm["crop"])]
                w.writerow([st, cm["crop"], cm["residue"], cm["unit"], a["rcr_old"], a["rcr_new"], a["sf_used"], a["decision"]])

    wb2 = Workbook()
    sh = wb2.active
    sh.title = "RCR"
    sh["A1"] = "RCR all crops × all states — fresh Bhuvan API refetch + DES intersection calibration"
    sh["A1"].font = Font(bold=True, size=13)
    sh["A2"] = (
        f"DES year {meta['year']}. Bhuvan districts ok by state in step2 file. "
        "Rule: E=DES×SF×RCR must lie in Bhuvan±10% ∩ plausible RCR band; else keep workbook RCR."
    )
    for i, h in enumerate(["Crop", "Residue", "Unit"] + state_names, 1):
        cell = sh.cell(4, i, h)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", "FFD9EAD3")
    for ri, cm in enumerate(crop_meta, 5):
        sh.cell(ri, 1, cm["crop"])
        sh.cell(ri, 2, cm["residue"])
        sh.cell(ri, 3, cm["unit"])
        for ci, st in enumerate(state_names, 4):
            sh.cell(ri, ci, new_rcr[cm["crop"]][st])

    sh2 = wb2.create_sheet("Calibration_Audit")
    headers = list(audit[0].keys())
    for i, h in enumerate(headers, 1):
        sh2.cell(1, i, h).font = Font(bold=True)
    for ri, a in enumerate(audit, 2):
        for ci, h in enumerate(headers, 1):
            sh2.cell(ri, ci, a[h])
    wb2.save(ROOT / "data/rcr_all_crops_all_states.xlsx")

    n_cal = sum(1 for a in audit if a["decision"] == "calibrated_intersection")
    n_keep = sum(1 for a in audit if a["decision"] == "keep_already_in_intersection")
    n_conf = sum(1 for a in audit if a["decision"] == "conflict_keep_des_priority")
    n_miss = sum(1 for a in audit if a["decision"] == "bhuvan_missing_keep")

    report = OUT / "STEP_BY_STEP_CALIBRATION.md"
    report.write_text(f"""# Step-by-step RCR calibration (fresh Bhuvan refetch)

## Step 1 — DES Agri
- Year: **{meta['year']}**
- File: `calibration/step1_des_state_crop.csv`
- Base for E(RCR): production_t (area_ha for cotton)

## Step 2 — Bhuvan API re-fetch
- Endpoint: `POST https://bhuvan-app1.nrsc.gov.in/bioenergy/analysis/getBioPotential.php`
- District AOIs from `bhuvan/india_districts.geojson` (MultiPolygon = sum of significant parts)
- Raw: `bhuvan/bhuvan_jaivoorja_district_residue.csv` ({n} districts)
- State sums: `calibration/step2_bhuvan_state_surplus_fresh.csv`

## Step 3 — Consistency notes
- DES is authoritative production/area base
- Taluka workbook coverage is partial (MH/GJ/MP/UP only); not used as RCR base

## Step 4 — Calibration rule (all states × Bhuvan crops)
1. `E = DES_base × SF × RCR`
2. Bhuvan band `[0.9T, 1.1T]`
3. Plausible RCR bands: rice/wheat 0.8–2.5; sugarcane **0.20–0.45**; cotton 1–12 t/ha
4. If intersection non-empty → set/keep RCR so E is inside
5. If empty → **keep workbook RCR** (do not force non-physical values like MH sugarcane ~0.14)

### Counts
- calibrated_intersection: {n_cal}
- keep_already_in_intersection: {n_keep}
- conflict_keep_des_priority: {n_conf}
- bhuvan_missing_keep: {n_miss}

## Step 5 — Outputs
- `data/rcr_all_crops_all_states.xlsx`
- `data/rcr_all_crops_all_states.csv`
- `calibration/step4_rcr_audit.csv`
""")

    shutil.copy(ROOT / "data/rcr_all_crops_all_states.xlsx", ART / "rcr_all_crops_all_states.xlsx")
    shutil.copy(ROOT / "data/rcr_all_crops_all_states.csv", ART / "rcr_all_crops_all_states.csv")
    shutil.copy(report, ART / "STEP_BY_STEP_CALIBRATION.md")
    shutil.copy(OUT / "step4_rcr_audit.csv", ART / "step4_rcr_audit.csv")
    shutil.copy(OUT / "step2_bhuvan_state_surplus_fresh.csv", ART / "step2_bhuvan_state_surplus_fresh.csv")

    print("\nKey snapshot:")
    for crop in ["Rice", "Wheat", "Cotton(Lint)", "Sugarcane"]:
        for st in ["Maharashtra", "Gujarat", "Uttar Pradesh", "Punjab", "Karnataka"]:
            a = next(x for x in audit if x["state"] == st and x["crop"] == crop)
            print(f"  {crop:14} {st:18} {a['rcr_old']} -> {a['rcr_new']} [{a['decision']}] r*={a['r_star_bhuvan']}")


if __name__ == "__main__":
    main()
