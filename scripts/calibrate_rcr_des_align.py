#!/usr/bin/env python3
"""Use Bhuvan-derived RCR (no workbook-keep), compute residue from DES, check DES alignment."""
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

    # Step A: Bhuvan-derived RCR wherever T>0 (no workbook-keep escape)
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
            if crop in BHUVAN_CROPS and base > 0 and sf > 0 and T > 0:
                r_star = T / (base * sf)
                r_new = r_star
                decision = "bhuvan_derived"
            elif crop in BHUVAN_CROPS and T <= 0:
                if isinstance(r0, (int, float)) and r0 > 0:
                    r_new = float(r0)
                    decision = "bhuvan_zero_used_existing"
                else:
                    r_new = med_rcr(crop)
                    decision = "bhuvan_zero_used_median"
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
            e = base * sf * r_new if base and sf else None
            audit.append({
                "state": st, "crop": crop, "unit": cm["unit"], "area_based": area_based,
                "rcr_old": r0, "rcr_new": r_new, "sf_used": round(sf, 4),
                "des_base": round(base, 3),
                "bhuvan_surplus_t": T if crop in BHUVAN_CROPS else None,
                "r_star_bhuvan": None if r_star is None else round(r_star, 4),
                "residue_t_des": None if e is None else round(e, 2),
                "decision": decision,
            })

    print("RCR decisions", Counter(a["decision"] for a in audit))
    print("\nSugarcane Bhuvan-derived RCRs:")
    for a in audit:
        if a["crop"] == "Sugarcane" and a["decision"] == "bhuvan_derived":
            print(
                f"  {a['state']:22} {a['rcr_old']} -> {a['rcr_new']}  "
                f"res={a['residue_t_des']/1e3:.1f}kt T={a['bhuvan_surplus_t']/1e3:.1f}kt"
            )

    # Step B: residue rows
    residue_rows = []
    for a in audit:
        residue_rows.append({
            "state": a["state"], "crop": a["crop"],
            "des_base": a["des_base"],
            "base_kind": "area_ha" if a["area_based"] else "production_t",
            "rcr": a["rcr_new"], "sf": a["sf_used"],
            "residue_t": a["residue_t_des"] or 0.0,
            "bhuvan_surplus_t": a["bhuvan_surplus_t"],
            "pct_vs_bhuvan": (
                None if not a["bhuvan_surplus_t"] or not a["residue_t_des"]
                else round(100.0 * (a["residue_t_des"] - a["bhuvan_surplus_t"]) / a["bhuvan_surplus_t"], 2)
            ),
            "decision": a["decision"],
        })

    # Step C: taluka vs DES alignment
    ws_ar = wb["Agro-Residue"]
    blocks = []
    c = 5
    while c <= ws_ar.max_column:
        name = ws_ar.cell(2, c).value
        if name:
            blocks.append({"crop": str(name).strip(), "area_col": c, "prod_col": c + 1})
            c += 4
        else:
            c += 1

    taluka_prod = defaultdict(float)
    taluka_area = defaultdict(float)
    for r in range(4, ws_ar.max_row + 1):
        st = ws_ar.cell(r, 2).value
        if not st or str(st).startswith("Total"):
            continue
        st = str(st).strip()
        for b in blocks:
            try:
                p = float(ws_ar.cell(r, b["prod_col"]).value or 0)
                a = float(ws_ar.cell(r, b["area_col"]).value or 0)
            except Exception:
                continue
            taluka_prod[(st, b["crop"])] += p
            taluka_area[(st, b["crop"])] += a

    align = []
    for cm in crop_meta:
        crop = cm["crop"]
        area_based = cm["area_based"]
        for st in ["Maharashtra", "Gujarat", "Madhya Pradesh", "Uttar Pradesh"]:
            rcr = new_rcr[crop][st]
            sf = cur_sf[crop].get(st)
            sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
            des_base = area.get((st, crop), 0.0) if area_based else prod.get((st, crop), 0.0)
            tal_base = taluka_area.get((st, crop), 0.0) if area_based else taluka_prod.get((st, crop), 0.0)
            if des_base == 0 and tal_base == 0:
                continue
            ratio = (tal_base / des_base) if des_base else None
            res_des = des_base * sf * rcr if des_base else 0.0
            res_tal = tal_base * sf * rcr if tal_base else 0.0
            residue_ratio = (res_tal / res_des) if res_des else None
            align.append({
                "state": st, "crop": crop,
                "des_base": round(des_base, 2), "taluka_base": round(tal_base, 2),
                "base_kind": "area_ha" if area_based else "production_t",
                "taluka_over_des": None if ratio is None else round(ratio, 4),
                "aligned_within_10pct": ratio is not None and 0.9 <= ratio <= 1.1,
                "aligned_within_20pct": ratio is not None and 0.8 <= ratio <= 1.2,
                "rcr": rcr, "sf": round(sf, 4),
                "residue_from_des_t": round(res_des, 2),
                "residue_from_taluka_t": round(res_tal, 2),
                "residue_taluka_over_des": None if residue_ratio is None else round(residue_ratio, 4),
            })

    n_align10 = sum(1 for r in align if r["aligned_within_10pct"])
    n_align20 = sum(1 for r in align if r["aligned_within_20pct"])
    print(f"\nTaluka vs DES: {n_align10}/{len(align)} within 10%, {n_align20}/{len(align)} within 20%")

    print("\nKey MH/GJ alignment + residue from DES:")
    for r in align:
        if r["crop"] in BHUVAN_CROPS | {"Soyabean", "Maize"} and r["state"] in ("Maharashtra", "Gujarat"):
            print(
                f"  {r['state']:12} {r['crop']:14} tal/DES={r['taluka_over_des']} "
                f"align10={r['aligned_within_10pct']} res_DES_kt={r['residue_from_des_t']/1e3:.1f} RCR={r['rcr']}"
            )

    # Write CSVs
    with (OUT / "rcr_bhuvan_derived_audit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(audit[0].keys()))
        w.writeheader(); w.writerows(audit)
    with (OUT / "residue_from_des.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(residue_rows[0].keys()))
        w.writeheader(); w.writerows(residue_rows)
    with (OUT / "alignment_taluka_vs_des.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(align[0].keys()))
        w.writeheader(); w.writerows(align)

    with (ROOT / "data/rcr_all_crops_all_states.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Crop", "Residue", "Unit"] + state_names)
        for cm in crop_meta:
            w.writerow([cm["crop"], cm["residue"], cm["unit"]] + [new_rcr[cm["crop"]][st] for st in state_names])

    with (ROOT / "data/rcr_all_crops_all_states_long.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["state", "crop", "residue", "unit", "rcr_old", "rcr_new", "surplus_fraction_used", "calibration", "residue_t_from_des"])
        amap = {(a["state"], a["crop"]): a for a in audit}
        for cm in crop_meta:
            for st in state_names:
                a = amap[(st, cm["crop"])]
                w.writerow([st, cm["crop"], cm["residue"], cm["unit"], a["rcr_old"], a["rcr_new"], a["sf_used"], a["decision"], a["residue_t_des"]])

    # Excel
    wb2 = Workbook()
    sh = wb2.active
    sh.title = "RCR"
    sh["A1"] = "RCR = Bhuvan_T / (DES_base x SF) wherever T>0. No workbook-keep escape."
    sh["A1"].font = Font(bold=True, size=12)
    for i, h in enumerate(["Crop", "Residue", "Unit"] + state_names, 1):
        cell = sh.cell(3, i, h)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", "FFD9EAD3")
    for ri, cm in enumerate(crop_meta, 4):
        sh.cell(ri, 1, cm["crop"]); sh.cell(ri, 2, cm["residue"]); sh.cell(ri, 3, cm["unit"])
        for ci, st in enumerate(state_names, 4):
            sh.cell(ri, ci, new_rcr[cm["crop"]][st])

    shR = wb2.create_sheet("Residue_DES")
    headers = ["state", "crop", "des_base", "base_kind", "rcr", "sf", "residue_t", "bhuvan_surplus_t", "pct_vs_bhuvan", "decision"]
    for i, h in enumerate(headers, 1):
        shR.cell(1, i, h).font = Font(bold=True)
    for ri, r in enumerate(residue_rows, 2):
        for ci, h in enumerate(headers, 1):
            shR.cell(ri, ci, r[h])

    shA = wb2.create_sheet("Alignment_vs_DES")
    shA["A1"] = (
        f"Alignment summary: {n_align10}/{len(align)} within +/-10%, "
        f"{n_align20}/{len(align)} within +/-20% (taluka base vs DES base)"
    )
    ah = list(align[0].keys())
    for i, h in enumerate(ah, 1):
        shA.cell(2, i, h).font = Font(bold=True)
    for ri, r in enumerate(align, 3):
        for ci, h in enumerate(ah, 1):
            shA.cell(ri, ci, r[h])

    shS = wb2.create_sheet("Alignment_Summary")
    shS["A1"] = "How much is aligned with DES?"
    shS["A1"].font = Font(bold=True, size=14)
    shS["A3"] = "Pairs compared (MH/GJ/MP/UP)"
    shS["B3"] = len(align)
    shS["A4"] = "Taluka base within +/-10% of DES"
    shS["B4"] = f"{n_align10} / {len(align)} ({100 * n_align10 / len(align):.1f}%)"
    shS["A5"] = "Taluka base within +/-20% of DES"
    shS["B5"] = f"{n_align20} / {len(align)} ({100 * n_align20 / len(align):.1f}%)"
    shS["A6"] = "Bhuvan-derived RCR cells"
    shS["B6"] = sum(1 for a in audit if a["decision"] == "bhuvan_derived")
    shS["A8"] = "Note"
    shS["B8"] = (
        "Residue = DES_base x RCR x SF. Alignment compares Excel taluka production/area to DES. "
        "Same RCR/SF => residue alignment equals production/area alignment."
    )
    shS["A10"] = "state"
    shS["B10"] = "crop"
    shS["C10"] = "taluka/DES"
    shS["D10"] = "within_10pct"
    shS["E10"] = "residue_from_DES_t"
    shS["F10"] = "RCR"
    for i in range(1, 7):
        shS.cell(10, i).font = Font(bold=True)
    row = 11
    for r in align:
        if r["crop"] in BHUVAN_CROPS:
            shS.cell(row, 1, r["state"])
            shS.cell(row, 2, r["crop"])
            shS.cell(row, 3, r["taluka_over_des"])
            shS.cell(row, 4, r["aligned_within_10pct"])
            shS.cell(row, 5, r["residue_from_des_t"])
            shS.cell(row, 6, r["rcr"])
            row += 1

    wb2.save(ROOT / "data/rcr_all_crops_all_states.xlsx")

    report = OUT / "DES_ALIGNMENT_REPORT.md"
    report.write_text(
        f"""# Residue from RCR + DES alignment

## Approach
1. Where Bhuvan surplus T > 0: **RCR = T / (DES_base x SF)** (no workbook-keep escape).
2. Residue: **residue = DES_base x RCR x SF** (cotton uses area).
3. DES alignment: compare Excel taluka production/area to DES {meta['year']} for MH/GJ/MP/UP.

## Alignment with DES
| Metric | Result |
|--------|--------|
| Pairs compared | {len(align)} |
| Within +/-10% | **{n_align10}/{len(align)} ({100 * n_align10 / len(align):.1f}%)** |
| Within +/-20% | **{n_align20}/{len(align)} ({100 * n_align20 / len(align):.1f}%)** |

## Sugarcane note
MH sugarcane RCR is Bhuvan-derived (~0.14). Residue from DES then matches Bhuvan T by construction.
Taluka vs DES production alignment for sugarcane is a separate DES-consistency check.

## Files
- `data/rcr_all_crops_all_states.xlsx`
- `calibration/residue_from_des.csv`
- `calibration/alignment_taluka_vs_des.csv`
"""
    )

    for src, dst in [
        (ROOT / "data/rcr_all_crops_all_states.xlsx", ART / "rcr_all_crops_all_states.xlsx"),
        (ROOT / "data/rcr_all_crops_all_states.csv", ART / "rcr_all_crops_all_states.csv"),
        (OUT / "residue_from_des.csv", ART / "residue_from_des.csv"),
        (OUT / "alignment_taluka_vs_des.csv", ART / "alignment_taluka_vs_des.csv"),
        (report, ART / "DES_ALIGNMENT_REPORT.md"),
    ]:
        shutil.copy(src, dst)

    print(f"\nMH Sugarcane RCR = {new_rcr['Sugarcane']['Maharashtra']}")
    print("Outputs written.")


if __name__ == "__main__":
    main()
