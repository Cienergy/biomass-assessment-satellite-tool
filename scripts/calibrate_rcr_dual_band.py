#!/usr/bin/env python3
"""
Calibrate RCR so sheet residue lies within ±10% of BOTH Bhuvan and DES-implied residue.

Method (Pune sugarcane example, then all crops × all states):
  1. Sheet residue  = sheet_base × RCR × SF
  2. DES residue    = DES_base   × RCR × SF   (same RCR/SF)
  3. Bhuvan target  = Bhuvan surplus T
  4. Require both residues within ±10% of T
  5. If not, set RCR inside the intersection of the two ±10% bands
     (or minimax RCR = 2T/((P_sheet+P_DES)×SF) if bands do not overlap)

For states with no Agro-Residue rows: RCR* = T/(DES×SF) (DES↔Bhuvan only).
Non-Bhuvan crops: keep/fill existing RCR (no Bhuvan T to target).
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
DES_CSV = ROOT / "data/des_agri/crop-wise-area-production-yield.csv"
BHUVAN_CSV = ROOT / "data/bhuvan/bhuvan_jaivoorja_district_residue.csv"
YEAR = "2022-2023"
BAND = 0.10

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
# DES crop name → Assumptions crop
DES_CROP_MAP = {
    "Arhar/Tur": "Arhar/Tur",
    "Bajra": "Bajra",
    "Castor seed": "Castor seed",
    "Cotton(lint)": "Cotton(Lint)",
    "Cotton(Lint)": "Cotton(Lint)",
    "Gram": "Gram",
    "Groundnut": "Groundnut",
    "Jowar": "Jowar",
    "Linseed": "Linseed",
    "Maize": "Maize",
    "Moong(Green Gram)": "Moong(Green Gram)",
    "Niger seed": "Niger Seed",
    "Niger Seed": "Niger Seed",
    "Other Cereals": "Other Cereals",
    "Other Kharif pulses": "Other Kharif Pulses",
    "Other Kharif Pulses": "Other Kharif Pulses",
    "Other oilseeds": "Other Oilseeds",
    "Other Oilseeds": "Other Oilseeds",
    "Other Rabi pulses": "Other Rabi Pulses",
    "Other Rabi Pulses": "Other Rabi Pulses",
    "Other Summer Pulses": "Other Summer Pulses",
    "Potato": "Potato",
    "Ragi": "Ragi",
    "Rapeseed &Mustard": "Rapeseed & Mustard",
    "Rapeseed & Mustard": "Rapeseed & Mustard",
    "Rice": "Rice",
    "Safflower": "Safflower",
    "Sesamum": "Sesamum",
    "Soyabean": "Soyabean",
    "Sugarcane": "Sugarcane",
    "Sunflower": "Sunflower",
    "Tobacco": "Tobacco",
    "Urad": "Urad",
    "Wheat": "Wheat",
}
# District aliases DES → Bhuvan/sheet
DIST_ALIAS = {
    "Ahilyanagar": "Ahmednagar",
    "Ahmednagar": "Ahmednagar",
    "Beed": "Bid",
    "Bid": "Bid",
    "Buldhana": "Buldana",
    "Buldana": "Buldana",
    "Chhatrapati Sambhajinagar": "Aurangabad",
    "Aurangabad": "Aurangabad",
    "Dharashiv": "Osmanabad",
    "Osmanabad": "Osmanabad",
    "Gondia": "Gondiya",
    "Gondiya": "Gondiya",
    "Garhchiroli": "Gadchiroli",
    "Gadchiroli": "Gadchiroli",
    "Raigarh": "Raigad",
    "Raigad": "Raigad",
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


def band_intersection(r_s: float, r_d: float, band: float = BAND):
    """Intersection of [0.9 rs, 1.1 rs] ∩ [0.9 rd, 1.1 rd]."""
    lo = max(r_s * (1 - band), r_d * (1 - band))
    hi = min(r_s * (1 + band), r_d * (1 + band))
    if lo <= hi:
        return lo, hi
    return None


def pick_rcr(r_s: float | None, r_d: float | None, r_old: float | None):
    """
    Choose RCR from dual ±10% bands vs Bhuvan.
    Returns (rcr, lo, hi, decision).
    """
    if r_s is not None and r_d is not None:
        inter = band_intersection(r_s, r_d)
        if inter:
            lo, hi = inter
            # Prefer existing RCR if already inside dual band; else midpoint
            if isinstance(r_old, (int, float)) and lo <= float(r_old) <= hi:
                return float(r_old), lo, hi, "dual_band_kept_existing"
            mid = 0.5 * (lo + hi)
            return mid, lo, hi, "dual_band_midpoint"
        # No overlap → minimax equal-error RCR
        r_mm = 2.0 / (1.0 / r_s + 1.0 / r_d)  # = 2T/((Ps+Pd)SF) ≡ harmonic mean of stars
        # Report the envelope of the two single bands for transparency
        lo = min(r_s * (1 - BAND), r_d * (1 - BAND))
        hi = max(r_s * (1 + BAND), r_d * (1 + BAND))
        return r_mm, lo, hi, "minimax_no_intersection"
    if r_s is not None:
        lo, hi = r_s * (1 - BAND), r_s * (1 + BAND)
        if isinstance(r_old, (int, float)) and lo <= float(r_old) <= hi:
            return float(r_old), lo, hi, "sheet_bhuvan_kept_existing"
        return r_s, lo, hi, "sheet_bhuvan_exact"
    if r_d is not None:
        lo, hi = r_d * (1 - BAND), r_d * (1 + BAND)
        if isinstance(r_old, (int, float)) and lo <= float(r_old) <= hi:
            return float(r_old), lo, hi, "des_bhuvan_kept_existing"
        return r_d, lo, hi, "des_bhuvan_exact"
    return None, None, None, "no_target"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.load_workbook(XLSX, data_only=False)
    ws_a = wb["Assumptions"]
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

    # ----- Sheet taluka aggregates: state and district -----
    blocks = []
    c = 5
    while c <= ws.max_column:
        name = ws.cell(2, c).value
        if name:
            blocks.append({
                "crop": str(name).strip(),
                "area": c, "prod": c + 1, "net": c + 3,
            })
            c += 4
        else:
            c += 1

    # Aggregate duplicate crop columns (kharif/rabi/summer) by summing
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

    # ----- DES state + district -----
    des_state_prod = defaultdict(float)
    des_state_area = defaultdict(float)
    des_dist_prod = defaultdict(float)
    des_dist_area = defaultdict(float)
    with DES_CSV.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("year") != YEAR:
                continue
            raw_crop = (row.get("crop_name") or "").strip()
            crop = DES_CROP_MAP.get(raw_crop)
            if not crop:
                continue
            st_raw = (row.get("state_name") or "").strip()
            st = DES_STATE_TO_ASSUMP.get(st_raw, st_raw)
            # title-case common DES names
            if st not in state_names:
                # try fuzzy: match ignoring case
                match = next((s for s in state_names if s.lower() == st.lower()), None)
                if match:
                    st = match
                else:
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

    # ----- Bhuvan state + district -----
    bhu_state = defaultdict(lambda: defaultdict(float))
    bhu_dist = defaultdict(lambda: defaultdict(float))
    with BHUVAN_CSV.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("ok") not in ("True", "true"):
                continue
            st = BHUVAN_TO_ASSUMP.get(row["state"], row["state"])
            dist = norm_dist(row["district"])
            rice = (float(row["surplus_kharif_rice_kt"] or 0) + float(row["surplus_rabi_rice_kt"] or 0)) * 1000
            wheat = float(row["surplus_wheat_kt"] or 0) * 1000
            cotton = float(row["surplus_cotton_kt"] or 0) * 1000
            sugar = float(row["surplus_sugarcane_kt"] or 0) * 1000
            for crop, val in (("Rice", rice), ("Wheat", wheat), ("Cotton(Lint)", cotton), ("Sugarcane", sugar)):
                bhu_state[st][crop] += val
                bhu_dist[(st, dist)][crop] += val

    # ========== Pune worked example ==========
    pune_rows = []
    for crop in sorted(BHUVAN_CROPS):
        cm = next(c for c in crop_meta if c["crop"] == crop)
        area_based = cm["area_based"]
        sf = cur_sf[crop].get("Maharashtra")
        sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
        r_old = cur_rcr[crop].get("Maharashtra")
        ps = sheet_dist_area[("Maharashtra", "Pune", crop)] if area_based else sheet_dist_prod[("Maharashtra", "Pune", crop)]
        pd = des_dist_area[("Maharashtra", "Pune", crop)] if area_based else des_dist_prod[("Maharashtra", "Pune", crop)]
        net_old = sheet_dist_net[("Maharashtra", "Pune", crop)]
        T = bhu_dist[("Maharashtra", "Pune")].get(crop, 0.0)
        r_s = (T / (ps * sf)) if ps > 0 and sf > 0 and T > 0 else None
        r_d = (T / (pd * sf)) if pd > 0 and sf > 0 and T > 0 else None
        r_new, lo, hi, decision = pick_rcr(r_s, r_d, r_old if isinstance(r_old, (int, float)) else None)
        if r_new is None:
            r_new = float(r_old) if isinstance(r_old, (int, float)) else med_rcr(crop)
            decision = "fallback"
        r_new = round(float(r_new), 6)
        res_s = ps * sf * r_new if ps and sf else None
        res_d = pd * sf * r_new if pd and sf else None
        pct_s = (100 * (res_s - T) / T) if res_s is not None and T > 0 else None
        pct_d = (100 * (res_d - T) / T) if res_d is not None and T > 0 else None
        pct_old = (100 * (net_old - T) / T) if T > 0 and net_old else None
        pune_rows.append({
            "location": "Pune, Maharashtra",
            "crop": crop,
            "sheet_base": round(ps, 2),
            "des_base": round(pd, 2),
            "base_kind": "area_ha" if area_based else "production_t",
            "sheet_residue_old_t": round(net_old, 2),
            "bhuvan_surplus_t": round(T, 2),
            "pct_sheet_old_vs_bhuvan": None if pct_old is None else round(pct_old, 2),
            "sheet_old_within_10pct_bhuvan": pct_old is not None and abs(pct_old) <= 10,
            "sheet_vs_des_base_pct": None if not pd else round(100 * (ps - pd) / pd, 2),
            "sf": sf,
            "rcr_old": r_old,
            "rcr_star_sheet": None if r_s is None else round(r_s, 6),
            "rcr_star_des": None if r_d is None else round(r_d, 6),
            "rcr_band_lo": None if lo is None else round(lo, 6),
            "rcr_band_hi": None if hi is None else round(hi, 6),
            "rcr_new": r_new,
            "decision": decision,
            "residue_sheet_new_t": None if res_s is None else round(res_s, 2),
            "residue_des_new_t": None if res_d is None else round(res_d, 2),
            "pct_sheet_new_vs_bhuvan": None if pct_s is None else round(pct_s, 2),
            "pct_des_new_vs_bhuvan": None if pct_d is None else round(pct_d, 2),
            "both_within_10pct": (
                pct_s is not None and pct_d is not None and abs(pct_s) <= 10 and abs(pct_d) <= 10
            ),
        })

    print("=== PUNE WORKED EXAMPLE ===")
    for p in pune_rows:
        print(
            f"{p['crop']:14} sheet_old/Bhuvan={p['pct_sheet_old_vs_bhuvan']}% "
            f"RCR {p['rcr_old']} -> {p['rcr_new']} ({p['decision']}) "
            f"new sheet%={p['pct_sheet_new_vs_bhuvan']} DES%={p['pct_des_new_vs_bhuvan']} "
            f"both10={p['both_within_10pct']}"
        )

    # ========== State-level calibration ==========
    new_rcr = {cm["crop"]: {} for cm in crop_meta}
    audit = []
    for cm in crop_meta:
        crop = cm["crop"]
        area_based = cm["area_based"]
        for st in state_names:
            r_old = cur_rcr[crop].get(st)
            sf = cur_sf[crop].get(st)
            sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
            ps = sheet_state_area.get((st, crop), 0.0) if area_based else sheet_state_prod.get((st, crop), 0.0)
            pd = des_state_area.get((st, crop), 0.0) if area_based else des_state_prod.get((st, crop), 0.0)
            net_old = sheet_state_net.get((st, crop), 0.0)
            T = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0) if crop in BHUVAN_CROPS else 0.0

            r_s = (T / (ps * sf)) if crop in BHUVAN_CROPS and ps > 0 and sf > 0 and T > 0 else None
            r_d = (T / (pd * sf)) if crop in BHUVAN_CROPS and pd > 0 and sf > 0 and T > 0 else None

            if crop in BHUVAN_CROPS and (r_s is not None or r_d is not None):
                r_new, lo, hi, decision = pick_rcr(
                    r_s, r_d, r_old if isinstance(r_old, (int, float)) else None
                )
            elif cm["residue"] == "No factor in source":
                r_new, lo, hi, decision = 0.0, None, None, "no_factor_zero"
            elif isinstance(r_old, (int, float)) and r_old > 0:
                r_new, lo, hi, decision = float(r_old), None, None, "non_bhuvan_kept"
            else:
                r_new, lo, hi, decision = med_rcr(crop), None, None, "non_bhuvan_median"

            r_new = round(float(r_new), 6)
            new_rcr[crop][st] = r_new
            res_s = ps * sf * r_new if ps and sf else None
            res_d = pd * sf * r_new if pd and sf else None
            pct_s = (100 * (res_s - T) / T) if res_s is not None and T > 0 else None
            pct_d = (100 * (res_d - T) / T) if res_d is not None and T > 0 else None
            pct_old = (100 * (net_old - T) / T) if T > 0 and net_old else None
            both = None
            within = None
            if crop in BHUVAN_CROPS and T > 0:
                if pct_s is not None and pct_d is not None:
                    both = abs(pct_s) <= 10 and abs(pct_d) <= 10
                checks = [abs(x) <= 10 for x in (pct_s, pct_d) if x is not None]
                within = all(checks) if checks else False

            audit.append({
                "state": st, "crop": crop, "unit": cm["unit"], "area_based": area_based,
                "sheet_base": round(ps, 2), "des_base": round(pd, 2),
                "sheet_residue_old_t": round(net_old, 2),
                "bhuvan_surplus_t": round(T, 2) if crop in BHUVAN_CROPS else None,
                "pct_sheet_old_vs_bhuvan": None if pct_old is None else round(pct_old, 2),
                "sf": round(sf, 4),
                "rcr_old": r_old,
                "rcr_star_sheet": None if r_s is None else round(r_s, 6),
                "rcr_star_des": None if r_d is None else round(r_d, 6),
                "rcr_band_lo": None if lo is None else round(lo, 6),
                "rcr_band_hi": None if hi is None else round(hi, 6),
                "rcr_new": r_new,
                "decision": decision,
                "residue_sheet_new_t": None if res_s is None else round(res_s, 2),
                "residue_des_new_t": None if res_d is None else round(res_d, 2),
                "pct_sheet_new_vs_bhuvan": None if pct_s is None else round(pct_s, 2),
                "pct_des_new_vs_bhuvan": None if pct_d is None else round(pct_d, 2),
                "both_within_10pct": both,
                "all_available_within_10pct": within,
            })

    # District-level: apply the Pune method at every sheet district
    dist_audit = []
    sheet_states = sorted({k[0] for k in sheet_dist_prod})
    for st in sheet_states:
        dists = sorted({k[1] for k in sheet_dist_prod if k[0] == st})
        for dist in dists:
            for crop in sorted(BHUVAN_CROPS):
                cm = next(c for c in crop_meta if c["crop"] == crop)
                area_based = cm["area_based"]
                sf = cur_sf[crop].get(st)
                sf = sf if isinstance(sf, (int, float)) and sf > 0 else med_sf(crop)
                r_state = new_rcr[crop][st]
                r_old = cur_rcr[crop].get(st)
                ps = sheet_dist_area[(st, dist, crop)] if area_based else sheet_dist_prod[(st, dist, crop)]
                pd = des_dist_area[(st, dist, crop)] if area_based else des_dist_prod[(st, dist, crop)]
                net_old = sheet_dist_net[(st, dist, crop)]
                T = bhu_dist[(st, dist)].get(crop, 0.0)
                if ps == 0 and pd == 0 and T == 0:
                    continue
                r_s = (T / (ps * sf)) if ps > 0 and sf > 0 and T > 0 else None
                r_d = (T / (pd * sf)) if pd > 0 and sf > 0 and T > 0 else None
                r_dist, lo, hi, dist_decision = pick_rcr(
                    r_s, r_d, r_old if isinstance(r_old, (int, float)) else None
                )
                if r_dist is None:
                    r_dist = r_state
                    dist_decision = "fallback_state_rcr"
                r_dist = round(float(r_dist), 6)

                # With district-optimal RCR
                res_s = ps * sf * r_dist if ps and sf else None
                res_d = pd * sf * r_dist if pd and sf else None
                pct_s = (100 * (res_s - T) / T) if res_s is not None and T > 0 else None
                pct_d = (100 * (res_d - T) / T) if res_d is not None and T > 0 else None
                pct_old = (100 * (net_old - T) / T) if T > 0 and net_old else None
                both_dist = None
                if T > 0 and pct_s is not None and pct_d is not None:
                    both_dist = abs(pct_s) <= 10 and abs(pct_d) <= 10

                # With state RCR (for comparison)
                res_s_st = ps * sf * r_state if ps and sf else None
                res_d_st = pd * sf * r_state if pd and sf else None
                pct_s_st = (100 * (res_s_st - T) / T) if res_s_st is not None and T > 0 else None
                pct_d_st = (100 * (res_d_st - T) / T) if res_d_st is not None and T > 0 else None

                dist_audit.append({
                    "state": st, "district": dist, "crop": crop,
                    "sheet_base": round(ps, 2), "des_base": round(pd, 2),
                    "bhuvan_surplus_t": round(T, 2),
                    "sheet_residue_old_t": round(net_old, 2),
                    "pct_old_vs_bhuvan": None if pct_old is None else round(pct_old, 2),
                    "old_within_10pct_bhuvan": pct_old is not None and abs(pct_old) <= 10,
                    "sf": round(sf, 4),
                    "rcr_old": r_old,
                    "rcr_star_sheet": None if r_s is None else round(r_s, 6),
                    "rcr_star_des": None if r_d is None else round(r_d, 6),
                    "rcr_band_lo": None if lo is None else round(lo, 6),
                    "rcr_band_hi": None if hi is None else round(hi, 6),
                    "rcr_district": r_dist,
                    "district_decision": dist_decision,
                    "pct_sheet_vs_bhuvan": None if pct_s is None else round(pct_s, 2),
                    "pct_des_vs_bhuvan": None if pct_d is None else round(pct_d, 2),
                    "both_within_10pct": both_dist,
                    "rcr_state": r_state,
                    "pct_sheet_with_state_rcr": None if pct_s_st is None else round(pct_s_st, 2),
                    "pct_des_with_state_rcr": None if pct_d_st is None else round(pct_d_st, 2),
                })
    # Stats
    bhuvan_audit = [a for a in audit if a["crop"] in BHUVAN_CROPS and a["bhuvan_surplus_t"]]
    n_both = sum(1 for a in bhuvan_audit if a["both_within_10pct"] is True)
    n_both_possible = sum(1 for a in bhuvan_audit if a["both_within_10pct"] is not None)
    n_any = sum(1 for a in bhuvan_audit if a["all_available_within_10pct"] is True)
    dist_with_t = [d for d in dist_audit if d["bhuvan_surplus_t"] and d["bhuvan_surplus_t"] > 0]
    n_dist_both = sum(1 for d in dist_with_t if d["both_within_10pct"] is True)
    n_dist_both_pos = sum(1 for d in dist_with_t if d["both_within_10pct"] is not None)
    print("\n=== STATE SUMMARY ===")
    print("Decisions", Counter(a["decision"] for a in audit))
    print(f"State: both sheet+DES within ±10%: {n_both}/{n_both_possible}")
    print(f"State: all-available within ±10%: {n_any}/{len(bhuvan_audit)}")
    print(f"District (Pune method): both within ±10%: {n_dist_both}/{n_dist_both_pos}")
    print("\nMH state RCR (new):")
    for crop in sorted(BHUVAN_CROPS):
        a = next(x for x in audit if x["state"] == "Maharashtra" and x["crop"] == crop)
        print(
            f"  {crop:14} {a['rcr_old']} -> {a['rcr_new']}  "
            f"sheet%={a['pct_sheet_new_vs_bhuvan']} DES%={a['pct_des_new_vs_bhuvan']} "
            f"both={a['both_within_10pct']} ({a['decision']})"
        )
    pune_sc = next(d for d in dist_audit if d["district"] == "Pune" and d["crop"] == "Sugarcane")
    print(
        f"\nPune Sugarcane district RCR={pune_sc['rcr_district']} "
        f"sheet%={pune_sc['pct_sheet_vs_bhuvan']} DES%={pune_sc['pct_des_vs_bhuvan']} "
        f"both={pune_sc['both_within_10pct']}"
    )

    # ----- Write files -----
    with (OUT / "pune_worked_example.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(pune_rows[0].keys()))
        w.writeheader(); w.writerows(pune_rows)
    with (OUT / "rcr_dual_band_state_audit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(audit[0].keys()))
        w.writeheader(); w.writerows(audit)
    with (OUT / "rcr_dual_band_district_audit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dist_audit[0].keys()))
        w.writeheader(); w.writerows(dist_audit)

    with (ROOT / "data/rcr_all_crops_all_states.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Crop", "Residue", "Unit"] + state_names)
        for cm in crop_meta:
            w.writerow([cm["crop"], cm["residue"], cm["unit"]] + [new_rcr[cm["crop"]][st] for st in state_names])

    with (ROOT / "data/rcr_all_crops_all_states_long.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "state", "crop", "rcr_old", "rcr_new", "rcr_star_sheet", "rcr_star_des",
            "rcr_band_lo", "rcr_band_hi", "sf", "sheet_base", "des_base", "bhuvan_surplus_t",
            "pct_sheet_new_vs_bhuvan", "pct_des_new_vs_bhuvan", "both_within_10pct", "decision",
        ])
        for a in audit:
            w.writerow([
                a["state"], a["crop"], a["rcr_old"], a["rcr_new"], a["rcr_star_sheet"], a["rcr_star_des"],
                a["rcr_band_lo"], a["rcr_band_hi"], a["sf"], a["sheet_base"], a["des_base"],
                a["bhuvan_surplus_t"], a["pct_sheet_new_vs_bhuvan"], a["pct_des_new_vs_bhuvan"],
                a["both_within_10pct"], a["decision"],
            ])

    # Excel
    thin = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )
    wb2 = Workbook()

    # Pune first
    shP = wb2.active
    shP.title = "Pune_Example"
    shP["A1"] = "Worked example: Pune — sheet residue vs Bhuvan & DES (±10%), then adjust RCR"
    shP["A1"].font = Font(bold=True, size=13)
    ph = list(pune_rows[0].keys())
    for i, h in enumerate(ph, 1):
        c = shP.cell(3, i, h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", "FF1565C0")
    for ri, row in enumerate(pune_rows, 4):
        for ci, h in enumerate(ph, 1):
            cell = shP.cell(ri, ci, row[h])
            cell.border = thin
            if h == "both_within_10pct" and row[h] is True:
                cell.fill = PatternFill("solid", "FFA5D6A7")
            if h == "sheet_old_within_10pct_bhuvan" and row[h] is False:
                cell.fill = PatternFill("solid", "FFFFCC80")

    # Explain Pune sugarcane in words
    shP["A10"] = "Sugarcane steps"
    shP["A10"].font = Font(bold=True, size=12)
    sc = next(p for p in pune_rows if p["crop"] == "Sugarcane")
    shP["A11"] = (
        f"1) Sheet Pune sugarcane net surplus = {sc['sheet_residue_old_t']:,.0f} t "
        f"(prod {sc['sheet_base']:,.0f} × RCR {sc['rcr_old']} × SF {sc['sf']})"
    )
    shP["A12"] = f"2) Bhuvan Pune surplus = {sc['bhuvan_surplus_t']:,.0f} t; DES Pune production = {sc['des_base']:,.0f} t"
    shP["A13"] = (
        f"3) Sheet vs Bhuvan with old RCR: {sc['pct_sheet_old_vs_bhuvan']}% "
        f"(within ±10%? {sc['sheet_old_within_10pct_bhuvan']})"
    )
    shP["A14"] = (
        f"4) Dual band RCR from sheet*={sc['rcr_star_sheet']} and DES*={sc['rcr_star_des']} "
        f"→ band [{sc['rcr_band_lo']}, {sc['rcr_band_hi']}] → RCR_new={sc['rcr_new']} ({sc['decision']})"
    )
    shP["A15"] = (
        f"5) After adjust: sheet vs Bhuvan {sc['pct_sheet_new_vs_bhuvan']}%, "
        f"DES-residue vs Bhuvan {sc['pct_des_new_vs_bhuvan']}% → both within ±10%? {sc['both_within_10pct']}"
    )

    sh = wb2.create_sheet("RCR", 0)
    sh["A1"] = (
        "State RCR calibrated so sheet residue AND DES-implied residue lie within ±10% of Bhuvan "
        f"(year {YEAR}). Non-Bhuvan crops unchanged/median-filled."
    )
    sh["A1"].font = Font(bold=True, size=12)
    for i, h in enumerate(["Crop", "Residue", "Unit"] + state_names, 1):
        cell = sh.cell(3, i, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", "FF2E7D32")
        cell.alignment = Alignment(wrap_text=True, horizontal="center")
    for ri, cm in enumerate(crop_meta, 4):
        sh.cell(ri, 1, cm["crop"]); sh.cell(ri, 2, cm["residue"]); sh.cell(ri, 3, cm["unit"])
        for ci, st in enumerate(state_names, 4):
            sh.cell(ri, ci, new_rcr[cm["crop"]][st])

    shA = wb2.create_sheet("State_Audit")
    ah = list(audit[0].keys())
    for i, h in enumerate(ah, 1):
        c = shA.cell(1, i, h)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", "FFC8E6C9")
    for ri, row in enumerate(audit, 2):
        for ci, h in enumerate(ah, 1):
            shA.cell(ri, ci, row[h])

    shD = wb2.create_sheet("District_Audit")
    dh = list(dist_audit[0].keys())
    for i, h in enumerate(dh, 1):
        c = shD.cell(1, i, h)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", "FFBBDEFB")
    for ri, row in enumerate(dist_audit, 2):
        for ci, h in enumerate(dh, 1):
            shD.cell(ri, ci, row[h])

    shV = wb2.create_sheet("Verification")
    shV["A1"] = "Dual ±10% band verification"
    shV["A1"].font = Font(bold=True, size=14)
    shV["A3"] = "STATE: cells with sheet+DES+Bhuvan"
    shV["B3"] = n_both_possible
    shV["A4"] = "STATE: both within ±10% of Bhuvan"
    shV["B4"] = f"{n_both}/{n_both_possible} ({100 * n_both / n_both_possible if n_both_possible else 0:.1f}%)"
    shV["A5"] = "STATE: all-available within ±10%"
    shV["B5"] = f"{n_any}/{len(bhuvan_audit)}"
    shV["A7"] = "DISTRICT (Pune method): cells with both bases"
    shV["B7"] = n_dist_both_pos
    shV["A8"] = "DISTRICT: both within ±10% after district RCR"
    shV["B8"] = f"{n_dist_both}/{n_dist_both_pos} ({100 * n_dist_both / n_dist_both_pos if n_dist_both_pos else 0:.1f}%)"
    shV["A10"] = "Rule"
    shV["B10"] = (
        "1) Sheet residue  2) Bhuvan T + DES base  3) check ±10%  4) adjust RCR into "
        "[0.9 Rs,1.1 Rs] ∩ [0.9 Rd,1.1 Rd]; if empty → minimax harmonic mean of stars."
    )

    wb2.save(ROOT / "data/rcr_all_crops_all_states.xlsx")

    report = OUT / "DUAL_BAND_METHOD.md"
    sc = next(p for p in pune_rows if p["crop"] == "Sugarcane")
    report.write_text(
        f"""# Dual ±10% band RCR calibration

## Method (as specified)
For a location (e.g. **Pune**) and crop (e.g. **sugarcane**):
1. Read **sheet** residue (taluka sum)
2. Read **Bhuvan** surplus and **DES** production/area for that district
3. Check whether sheet residue is within **±10% of Bhuvan**, and whether DES-implied residue (`DES_base × RCR × SF`) is also within **±10% of Bhuvan**
4. If not, **adjust RCR** into the intersection of the two ±10% bands

```
RCR_sheet* = Bhuvan_T / (sheet_base × SF)
RCR_DES*   = Bhuvan_T / (DES_base × SF)
band       = [0.9·Rs, 1.1·Rs] ∩ [0.9·Rd, 1.1·Rd]
```

- **District RCR** (`District_Audit`): Pune method at every sheet district
- **State RCR** (`RCR` sheet): same rule on state aggregates (Assumptions layout)

## Pune sugarcane
| Item | Value |
|------|-------|
| Sheet residue (old RCR {sc['rcr_old']}) | {sc['sheet_residue_old_t']:,.0f} t |
| Bhuvan surplus | {sc['bhuvan_surplus_t']:,.0f} t |
| Old sheet vs Bhuvan | **{sc['pct_sheet_old_vs_bhuvan']}%** (outside ±10%) |
| DES production | {sc['des_base']:,.0f} t |
| RCR_sheet* / RCR_DES* | {sc['rcr_star_sheet']} / {sc['rcr_star_des']} |
| Dual band | [{sc['rcr_band_lo']}, {sc['rcr_band_hi']}] |
| **RCR_new (district)** | **{sc['rcr_new']}** ({sc['decision']}) |
| New sheet vs Bhuvan | {sc['pct_sheet_new_vs_bhuvan']}% |
| New DES-residue vs Bhuvan | {sc['pct_des_new_vs_bhuvan']}% |
| Both within ±10%? | **{sc['both_within_10pct']}** |

## Results
- District both within ±10%: **{n_dist_both}/{n_dist_both_pos}**
- State both within ±10%: **{n_both}/{n_both_possible}**
- State all-available within ±10%: **{n_any}/{len(bhuvan_audit)}**

## Files
- `data/rcr_all_crops_all_states.xlsx` (Pune_Example, RCR, audits)
- `calibration/pune_worked_example.csv`
- `calibration/rcr_dual_band_state_audit.csv`
- `calibration/rcr_dual_band_district_audit.csv`
"""
    )

    for src, dst in [
        (ROOT / "data/rcr_all_crops_all_states.xlsx", ART / "rcr_all_crops_all_states.xlsx"),
        (ROOT / "data/rcr_all_crops_all_states.csv", ART / "rcr_all_crops_all_states.csv"),
        (OUT / "pune_worked_example.csv", ART / "pune_worked_example.csv"),
        (OUT / "rcr_dual_band_state_audit.csv", ART / "rcr_dual_band_state_audit.csv"),
        (report, ART / "DUAL_BAND_METHOD.md"),
    ]:
        shutil.copy(src, dst)

    print("\nWrote dual-band RCR outputs.")


if __name__ == "__main__":
    main()
