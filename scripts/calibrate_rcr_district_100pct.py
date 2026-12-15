#!/usr/bin/env python3
"""
District RCR for 100% sheet↔Bhuvan alignment.

  RCR = Bhuvan_T / (sheet_base × SF)   # sheet residue == Bhuvan exactly
      = Bhuvan_T / (DES_base × SF)     # if sheet base is 0

State Assumptions RCR uses the same rule on state aggregates.
"""
from __future__ import annotations

import csv
import shutil
from collections import defaultdict
from pathlib import Path
from statistics import median

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/calibration"
ART = Path("/opt/cursor/artifacts")
XLSX = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-biomass-assessment-satellite-tool/uploads/"
    "Location_Analysis_-_MH___GJ_ffb2.xlsx"
)
DES_CSV = ROOT / "data/des_agri/crop-wise-area-production-yield.csv"
BHUVAN_CSV = ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.csv"
YEAR = "2022-2023"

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
DES_STATE_TO_ASSUMP = {
    "ANDAMAN & NICOBAR": "Andaman & Nicobar",
    "Andaman and Nicobar": "Andaman & Nicobar",
    "Dadra & Nagar Haveli": "Dadar & Nagar Haveli",
    "Dadra and Nagar Haveli": "Dadar & Nagar Haveli",
    "Daman & Diu": "Daman & Diu",
    "Jammu & Kashmir": "Jammu & Kashmir",
    "ORISSA": "Odisha",
    "Odisha": "Odisha",
    "PONDICHERRY": "Puducherry",
    "Puducherry": "Puducherry",
    "NCT OF DELHI": "Delhi",
    "Delhi": "Delhi",
    "Uttaranchal": "Uttarakhand",
}
BHUVAN_CROPS = {"Rice", "Wheat", "Cotton(Lint)", "Sugarcane"}
DES_CROP_MAP = {
    "Arhar/Tur": "Arhar/Tur", "Bajra": "Bajra", "Castor seed": "Castor seed",
    "Cotton(lint)": "Cotton(Lint)", "Cotton(Lint)": "Cotton(Lint)", "Gram": "Gram",
    "Groundnut": "Groundnut", "Jowar": "Jowar", "Linseed": "Linseed", "Maize": "Maize",
    "Moong(Green Gram)": "Moong(Green Gram)", "Niger seed": "Niger Seed", "Niger Seed": "Niger Seed",
    "Other Cereals": "Other Cereals", "Other Kharif pulses": "Other Kharif Pulses",
    "Other Kharif Pulses": "Other Kharif Pulses", "Other oilseeds": "Other Oilseeds",
    "Other Oilseeds": "Other Oilseeds", "Other Rabi pulses": "Other Rabi Pulses",
    "Other Rabi Pulses": "Other Rabi Pulses", "Other Summer Pulses": "Other Summer Pulses",
    "Potato": "Potato", "Ragi": "Ragi", "Rapeseed &Mustard": "Rapeseed & Mustard",
    "Rapeseed & Mustard": "Rapeseed & Mustard", "Rice": "Rice", "Safflower": "Safflower",
    "Sesamum": "Sesamum", "Soyabean": "Soyabean", "Sugarcane": "Sugarcane",
    "Sunflower": "Sunflower", "Tobacco": "Tobacco", "Urad": "Urad", "Wheat": "Wheat",
}
DIST_ALIAS = {
    "Ahilyanagar": "Ahmednagar", "Ahmednagar": "Ahmednagar", "Beed": "Bid", "Bid": "Bid",
    "Buldhana": "Buldana", "Buldana": "Buldana",
    "Chhatrapati Sambhajinagar": "Aurangabad", "Aurangabad": "Aurangabad",
    "Dharashiv": "Osmanabad", "Osmanabad": "Osmanabad", "Gondia": "Gondiya", "Gondiya": "Gondiya",
    "Garhchiroli": "Gadchiroli", "Gadchiroli": "Gadchiroli", "Raigarh": "Raigad", "Raigad": "Raigad",
    "Greater Bombay": "Mumbai Suburban",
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


def norm_dist(name: str) -> str:
    name = (name or "").strip()
    return DIST_ALIAS.get(name, name)


def round_rcr(r: float) -> float:
    """Keep enough digits so residue error stays << 0.05% even for tiny RCR."""
    if r == 0:
        return 0.0
    # Always keep at least 8 decimal places; more for very small values
    if r >= 0.01:
        return round(r, 6)
    if r >= 1e-4:
        return round(r, 8)
    return round(r, 12)


def exact_rcr(ps: float, pd: float, sf: float, T: float):
    if T <= 0 or sf <= 0:
        return None, None, "no_bhuvan_target"
    if ps > 0:
        return T / (ps * sf), "sheet", "exact_sheet_100pct_bhuvan"
    if pd > 0:
        return T / (pd * sf), "des", "exact_des_100pct_bhuvan"
    return None, None, "no_base"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    wb_f = openpyxl.load_workbook(XLSX, data_only=False)
    ws_a = wb_f["Assumptions"]
    ws = openpyxl.load_workbook(XLSX, data_only=True)["Agro-Residue"]

    crop_meta = []
    for r in range(7, 35):
        crop, unit, residue = ws_a.cell(r, 2).value, ws_a.cell(r, 4).value, ws_a.cell(r, 3).value
        if crop and unit and "t residue" in str(unit):
            crop_meta.append({
                "row": r, "crop": crop, "residue": residue, "unit": unit,
                "area_based": "ha" in str(unit).lower(),
            })
    states = []
    c = 5
    while c <= 110:
        name = ws_a.cell(5, c).value
        if name:
            states.append((c, name))
        c += 3
    state_names = [s for _, s in states]

    cur_rcr = defaultdict(dict)
    cur_sf = defaultdict(dict)
    for cm in crop_meta:
        for c0, st in states:
            rv, sv = ws_a.cell(cm["row"], c0).value, ws_a.cell(cm["row"], c0 + 1).value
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

    def med_rcr(crop):
        vals = [v for v in cur_rcr[crop].values() if isinstance(v, (int, float)) and v > 0]
        return median(vals) if vals else DEFAULT_RCR[crop]

    def med_sf(crop):
        vals = [v for v in cur_sf[crop].values() if isinstance(v, (int, float)) and v > 0]
        return median(vals) if vals else DEFAULT_SF[crop]

    blocks = []
    c = 5
    while c <= ws.max_column:
        name = ws.cell(2, c).value
        if name:
            blocks.append({"crop": str(name).strip(), "area": c, "prod": c + 1, "net": c + 3})
            c += 4
        else:
            c += 1

    sheet_state_prod = defaultdict(float)
    sheet_state_area = defaultdict(float)
    sheet_state_net = defaultdict(float)
    sheet_dist_prod = defaultdict(float)
    sheet_dist_area = defaultdict(float)
    sheet_dist_net = defaultdict(float)
    for r in range(4, ws.max_row + 1):
        st = ws.cell(r, 2).value
        dist = ws.cell(r, 3).value
        if not st or str(st).startswith("Total"):
            continue
        st = str(st).strip()
        dist = str(dist or "").strip()
        for b in blocks:
            crop = b["crop"]
            try:
                a = float(ws.cell(r, b["area"]).value or 0)
                p = float(ws.cell(r, b["prod"]).value or 0)
                n = float(ws.cell(r, b["net"]).value or 0)
            except Exception:
                continue
            sheet_state_area[(st, crop)] += a
            sheet_state_prod[(st, crop)] += p
            sheet_state_net[(st, crop)] += n
            if dist:
                sheet_dist_area[(st, dist, crop)] += a
                sheet_dist_prod[(st, dist, crop)] += p
                sheet_dist_net[(st, dist, crop)] += n

    des_state_prod = defaultdict(float)
    des_state_area = defaultdict(float)
    des_dist_prod = defaultdict(float)
    des_dist_area = defaultdict(float)
    with DES_CSV.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("year") != YEAR:
                continue
            crop = DES_CROP_MAP.get((row.get("crop_name") or "").strip())
            if not crop:
                continue
            st_raw = (row.get("state_name") or "").strip()
            st = DES_STATE_TO_ASSUMP.get(st_raw, st_raw)
            if st not in state_names:
                st = next((s for s in state_names if s.lower() == st.lower()), None)
                if not st:
                    continue
            dist = norm_dist(row.get("district_name") or "")
            try:
                a = float(row.get("area") or 0)
                p = float(row.get("production") or 0)
            except Exception:
                continue
            des_state_area[(st, crop)] += a
            des_state_prod[(st, crop)] += p
            if dist:
                des_dist_area[(st, dist, crop)] += a
                des_dist_prod[(st, dist, crop)] += p

    bhu_state = defaultdict(lambda: defaultdict(float))
    bhu_dist = defaultdict(lambda: defaultdict(float))
    with BHUVAN_CSV.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("ok") not in ("True", "true"):
                continue
            st = BHUVAN_TO_ASSUMP.get(row["state"], row["state"])
            dist = norm_dist(row["district"])
            vals = {
                "Rice": (float(row["surplus_kharif_rice_kt"] or 0) + float(row["surplus_rabi_rice_kt"] or 0)) * 1000,
                "Wheat": float(row["surplus_wheat_kt"] or 0) * 1000,
                "Cotton(Lint)": float(row["surplus_cotton_kt"] or 0) * 1000,
                "Sugarcane": float(row["surplus_sugarcane_kt"] or 0) * 1000,
            }
            for crop, val in vals.items():
                bhu_state[st][crop] += val
                bhu_dist[(st, dist)][crop] += val

    # District 100%
    dist_audit = []
    for st in sorted({k[0] for k in sheet_dist_prod}):
        for dist in sorted({k[1] for k in sheet_dist_prod if k[0] == st}):
            for crop in sorted(BHUVAN_CROPS):
                cm = next(c for c in crop_meta if c["crop"] == crop)
                area_based = cm["area_based"]
                sf = cur_sf[crop].get(st)
                sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
                r_old = cur_rcr[crop].get(st)
                ps = sheet_dist_area[(st, dist, crop)] if area_based else sheet_dist_prod[(st, dist, crop)]
                pd = des_dist_area[(st, dist, crop)] if area_based else des_dist_prod[(st, dist, crop)]
                net_old = sheet_dist_net[(st, dist, crop)]
                T = bhu_dist[(st, dist)].get(crop, 0.0)
                if ps == 0 and pd == 0 and T == 0:
                    continue
                r_new, primary, decision = exact_rcr(ps, pd, sf, T)
                if r_new is None:
                    r_new = float(r_old) if isinstance(r_old, (int, float)) and r_old > 0 else med_rcr(crop)
                    decision = "no_target_kept"
                    primary = None
                r_new = round_rcr(float(r_new))
                res_s = ps * sf * r_new if ps and sf else None
                res_d = pd * sf * r_new if pd and sf else None
                pct_s = (100 * (res_s - T) / T) if res_s is not None and T > 0 else None
                pct_d = (100 * (res_d - T) / T) if res_d is not None and T > 0 else None
                pct_old = (100 * (net_old - T) / T) if T > 0 and net_old else None
                primary_pct = pct_s if primary == "sheet" else (pct_d if primary == "des" else None)
                dist_audit.append({
                    "state": st, "district": dist, "crop": crop,
                    "sheet_base": round(ps, 2), "des_base": round(pd, 2),
                    "base_kind": "area_ha" if area_based else "production_t",
                    "bhuvan_surplus_t": round(T, 2),
                    "sheet_residue_old_t": round(net_old, 2),
                    "pct_old_vs_bhuvan": None if pct_old is None else round(pct_old, 2),
                    "sf": round(sf, 4), "rcr_old": r_old, "rcr_district": r_new,
                    "primary_base": primary, "decision": decision,
                    "residue_sheet_t": None if res_s is None else round(res_s, 2),
                    "residue_des_t": None if res_d is None else round(res_d, 2),
                    "pct_sheet_vs_bhuvan": None if pct_s is None else round(pct_s, 4),
                    "pct_des_vs_bhuvan": None if pct_d is None else round(pct_d, 4),
                    "primary_pct_vs_bhuvan": None if primary_pct is None else round(primary_pct, 4),
                    "primary_within_10pct": primary_pct is not None and abs(primary_pct) <= 10,
                    "primary_exact_100pct": primary_pct is not None and abs(primary_pct) < 0.05,
                    "des_also_within_10pct": pct_d is not None and abs(pct_d) <= 10,
                })

    # State RCR
    new_rcr = {cm["crop"]: {} for cm in crop_meta}
    state_audit = []
    for cm in crop_meta:
        crop = cm["crop"]
        area_based = cm["area_based"]
        for st in state_names:
            r_old = cur_rcr[crop].get(st)
            sf = cur_sf[crop].get(st)
            sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
            ps = sheet_state_area.get((st, crop), 0.0) if area_based else sheet_state_prod.get((st, crop), 0.0)
            pd = des_state_area.get((st, crop), 0.0) if area_based else des_state_prod.get((st, crop), 0.0)
            T = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0) if crop in BHUVAN_CROPS else 0.0
            if crop in BHUVAN_CROPS:
                r_new, primary, decision = exact_rcr(ps, pd, sf, T)
                if r_new is None:
                    if isinstance(r_old, (int, float)) and r_old > 0:
                        r_new, decision, primary = float(r_old), "no_target_kept", None
                    else:
                        r_new, decision, primary = med_rcr(crop), "no_target_median", None
            elif cm["residue"] == "No factor in source":
                r_new, decision, primary = 0.0, "no_factor_zero", None
            elif isinstance(r_old, (int, float)) and r_old > 0:
                r_new, decision, primary = float(r_old), "non_bhuvan_kept", None
            else:
                r_new, decision, primary = med_rcr(crop), "non_bhuvan_median", None
            r_new = round_rcr(float(r_new))
            new_rcr[crop][st] = r_new
            res_s = ps * sf * r_new if ps and sf else None
            res_d = pd * sf * r_new if pd and sf else None
            pct_s = (100 * (res_s - T) / T) if res_s is not None and T > 0 else None
            pct_d = (100 * (res_d - T) / T) if res_d is not None and T > 0 else None
            primary_pct = pct_s if primary == "sheet" else (pct_d if primary == "des" else None)
            state_audit.append({
                "state": st, "crop": crop,
                "sheet_base": round(ps, 2), "des_base": round(pd, 2),
                "bhuvan_surplus_t": round(T, 2) if crop in BHUVAN_CROPS else None,
                "sf": round(sf, 4), "rcr_old": r_old, "rcr_new": r_new,
                "primary_base": primary, "decision": decision,
                "pct_sheet_vs_bhuvan": None if pct_s is None else round(pct_s, 4),
                "pct_des_vs_bhuvan": None if pct_d is None else round(pct_d, 4),
                "primary_pct_vs_bhuvan": None if primary_pct is None else round(primary_pct, 4),
                "primary_exact_100pct": primary_pct is not None and abs(primary_pct) < 0.05,
                "primary_within_10pct": primary_pct is not None and abs(primary_pct) <= 10,
            })

    solvable = [d for d in dist_audit if d["decision"] in ("exact_sheet_100pct_bhuvan", "exact_des_100pct_bhuvan")]
    n100 = sum(1 for d in solvable if d["primary_exact_100pct"])
    n10 = sum(1 for d in solvable if d["primary_within_10pct"])
    n_des10 = sum(1 for d in solvable if d["des_also_within_10pct"])
    max_abs = max(abs(d["primary_pct_vs_bhuvan"]) for d in solvable if d["primary_pct_vs_bhuvan"] is not None)
    st_solv = [a for a in state_audit if a["decision"] in ("exact_sheet_100pct_bhuvan", "exact_des_100pct_bhuvan")]
    st100 = sum(1 for a in st_solv if a["primary_exact_100pct"])

    print(f"DISTRICT: {n100}/{len(solvable)} exact 100% ({100 * n100 / len(solvable):.2f}%)")
    print(f"DISTRICT within ±10%: {n10}/{len(solvable)}")
    print(f"Max |primary pct|: {max_abs:.8f}%")
    print(f"DES also ±10%: {n_des10}/{len(solvable)}")
    print(f"STATE: {st100}/{len(st_solv)} exact 100%")

    pune = next(d for d in dist_audit if d["district"] == "Pune" and d["crop"] == "Sugarcane")
    print(
        f"Pune Sugarcane RCR {pune['rcr_old']} -> {pune['rcr_district']}  "
        f"sheet%={pune['pct_sheet_vs_bhuvan']} DES%={pune['pct_des_vs_bhuvan']}"
    )

    with (OUT / "district_rcr_100pct.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dist_audit[0].keys()))
        w.writeheader(); w.writerows(dist_audit)
    with (OUT / "state_rcr_100pct_audit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(state_audit[0].keys()))
        w.writeheader(); w.writerows(state_audit)
    with (ROOT / "data/rcr_all_crops_all_states.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Crop", "Residue", "Unit"] + state_names)
        for cm in crop_meta:
            w.writerow([cm["crop"], cm["residue"], cm["unit"]] + [new_rcr[cm["crop"]][st] for st in state_names])
    with (ROOT / "data/rcr_all_crops_all_states_long.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["state", "crop", "rcr_old", "rcr_new", "primary_base", "decision",
                    "pct_primary_vs_bhuvan", "sheet_base", "des_base", "bhuvan_t"])
        for a in state_audit:
            w.writerow([a["state"], a["crop"], a["rcr_old"], a["rcr_new"], a["primary_base"], a["decision"],
                        a["primary_pct_vs_bhuvan"], a["sheet_base"], a["des_base"], a["bhuvan_surplus_t"]])

    thin = Border(
        left=Side(style="thin", color="CCCCCC"), right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"), bottom=Side(style="thin", color="CCCCCC"),
    )
    wb2 = Workbook()
    shP = wb2.active
    shP.title = "Pune_Example"
    shP["A1"] = "Pune sugarcane — district RCR for 100% sheet↔Bhuvan"
    shP["A1"].font = Font(bold=True, size=13)
    for ri, (k, v) in enumerate([
        ("Sheet production (t)", pune["sheet_base"]),
        ("Sheet residue old (t)", pune["sheet_residue_old_t"]),
        ("Bhuvan surplus (t)", pune["bhuvan_surplus_t"]),
        ("DES production (t)", pune["des_base"]),
        ("Old RCR", pune["rcr_old"]),
        ("Old sheet vs Bhuvan %", pune["pct_old_vs_bhuvan"]),
        ("RCR_district = T/(sheet×SF)", pune["rcr_district"]),
        ("New sheet vs Bhuvan %", pune["pct_sheet_vs_bhuvan"]),
        ("New DES-residue vs Bhuvan %", pune["pct_des_vs_bhuvan"]),
        ("Primary exact 100%?", pune["primary_exact_100pct"]),
        ("DES also within ±10%?", pune["des_also_within_10pct"]),
    ], 4):
        shP.cell(ri, 1, k); shP.cell(ri, 2, v)

    sh = wb2.create_sheet("RCR", 0)
    sh["A1"] = "State RCR = Bhuvan_T/(sheet×SF) when sheet exists, else T/(DES×SF). District sheet = per-district 100%."
    sh["A1"].font = Font(bold=True, size=12)
    for i, h in enumerate(["Crop", "Residue", "Unit"] + state_names, 1):
        c = sh.cell(3, i, h); c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", "FF2E7D32")
    for ri, cm in enumerate(crop_meta, 4):
        sh.cell(ri, 1, cm["crop"]); sh.cell(ri, 2, cm["residue"]); sh.cell(ri, 3, cm["unit"])
        for ci, st in enumerate(state_names, 4):
            sh.cell(ri, ci, new_rcr[cm["crop"]][st])

    shD = wb2.create_sheet("District_RCR_100pct")
    dh = list(dist_audit[0].keys())
    for i, h in enumerate(dh, 1):
        c = shD.cell(1, i, h); c.font = Font(bold=True); c.fill = PatternFill("solid", "FFC8E6C9")
    for ri, row in enumerate(dist_audit, 2):
        for ci, h in enumerate(dh, 1):
            cell = shD.cell(ri, ci, row[h]); cell.border = thin
            if h == "primary_exact_100pct" and row[h]:
                cell.fill = PatternFill("solid", "FFA5D6A7")

    shS = wb2.create_sheet("State_Audit")
    sh_ = list(state_audit[0].keys())
    for i, h in enumerate(sh_, 1):
        c = shS.cell(1, i, h); c.font = Font(bold=True); c.fill = PatternFill("solid", "FFBBDEFB")
    for ri, row in enumerate(state_audit, 2):
        for ci, h in enumerate(sh_, 1):
            shS.cell(ri, ci, row[h])

    shV = wb2.create_sheet("Verification")
    shV["A1"] = "District 100% alignment vs Bhuvan"
    shV["A1"].font = Font(bold=True, size=14)
    shV["A3"] = "Solvable district cells"
    shV["B3"] = len(solvable)
    shV["A4"] = "Primary exact ~100% vs Bhuvan"
    shV["B4"] = f"{n100}/{len(solvable)} ({100 * n100 / len(solvable):.2f}%)"
    shV["A5"] = "Primary within ±10%"
    shV["B5"] = f"{n10}/{len(solvable)}"
    shV["A6"] = "Max |primary error| %"
    shV["B6"] = round(max_abs, 8)
    shV["A7"] = "DES also within ±10%"
    shV["B7"] = f"{n_des10}/{len(solvable)}"
    shV["A9"] = "Rule"
    shV["B9"] = "RCR = Bhuvan_T / (sheet_base × SF) → sheet residue = Bhuvan (100%). If no sheet, use DES."
    shV["A11"] = "Pune Sugarcane RCR"
    shV["B11"] = pune["rcr_district"]
    shV["A12"] = "Pune sheet vs Bhuvan %"
    shV["B12"] = pune["pct_sheet_vs_bhuvan"]

    wb2.save(ROOT / "data/rcr_all_crops_all_states.xlsx")

    (OUT / "DISTRICT_100PCT.md").write_text(
        f"""# District RCR — 100% vs Bhuvan

## Rule
`RCR = Bhuvan_T / (sheet_base × SF)` → sheet residue equals Bhuvan (**100%**).
If sheet base is 0: `RCR = T / (DES_base × SF)`.

## Verification
| Metric | Result |
|--------|--------|
| Solvable districts | {len(solvable)} |
| Primary exact ~100% | **{n100}/{len(solvable)} ({100 * n100 / len(solvable):.2f}%)** |
| Within ±10% | **{n10}/{len(solvable)}** |
| Max \|error\| | {max_abs:.8f}% |
| State exact 100% | **{st100}/{len(st_solv)}** |

## Pune sugarcane
RCR **{pune['rcr_old']} → {pune['rcr_district']}** · sheet vs Bhuvan **{pune['pct_sheet_vs_bhuvan']}%**
"""
    )

    for src, dst in [
        (ROOT / "data/rcr_all_crops_all_states.xlsx", ART / "rcr_all_crops_all_states.xlsx"),
        (ROOT / "data/rcr_all_crops_all_states.csv", ART / "rcr_all_crops_all_states.csv"),
        (OUT / "district_rcr_100pct.csv", ART / "district_rcr_100pct.csv"),
        (OUT / "DISTRICT_100PCT.md", ART / "DISTRICT_100PCT.md"),
    ]:
        shutil.copy(src, dst)
    print("Wrote outputs.")


if __name__ == "__main__":
    main()
