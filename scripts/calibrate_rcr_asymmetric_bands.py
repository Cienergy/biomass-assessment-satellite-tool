#!/usr/bin/env python3
"""
Calibrate RCR with asymmetric bands vs Bhuvan:
  - sheet residue within ±10% of Bhuvan
  - DES-implied residue within ±15% of Bhuvan

  residue = base × RCR × SF
  Band_sheet = [0.90·T/(Ps·SF), 1.10·T/(Ps·SF)]
  Band_DES   = [0.85·T/(Pd·SF), 1.15·T/(Pd·SF)]

Pick RCR in intersection when possible (prefer sheet-exact Rs if inside).
If empty: keep Bhuvan±10% (use Rs) and flag DES outside ±15%.
"""
from __future__ import annotations

import csv
import shutil
from collections import Counter, defaultdict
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
BAND_BHUVAN = 0.10  # ±10% sheet↔Bhuvan
BAND_DES = 0.15     # ±15% DES-residue↔Bhuvan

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
    if r == 0:
        return 0.0
    if r >= 0.01:
        return round(r, 6)
    if r >= 1e-4:
        return round(r, 8)
    return round(r, 12)


def pick_rcr(ps: float, pd: float, sf: float, T: float, r_old):
    """
    Returns rcr, lo, hi, decision, has_sheet_band, has_des_band
    """
    if T <= 0 or sf <= 0:
        return None, None, None, "no_bhuvan_target", False, False

    rs = (T / (ps * sf)) if ps > 0 else None
    rd = (T / (pd * sf)) if pd > 0 else None

    if rs is not None and rd is not None:
        lo_s, hi_s = rs * (1 - BAND_BHUVAN), rs * (1 + BAND_BHUVAN)
        lo_d, hi_d = rd * (1 - BAND_DES), rd * (1 + BAND_DES)
        lo, hi = max(lo_s, lo_d), min(hi_s, hi_d)
        if lo <= hi:
            # Prefer exact sheet Rs if it also satisfies DES±15%
            if lo <= rs <= hi:
                return rs, lo, hi, "both_bands_sheet_exact", True, True
            if isinstance(r_old, (int, float)) and lo <= float(r_old) <= hi:
                return float(r_old), lo, hi, "both_bands_kept_existing", True, True
            return 0.5 * (lo + hi), lo, hi, "both_bands_midpoint", True, True
        # No intersection: Bhuvan±10% is hard → use sheet exact
        return rs, lo_s, hi_s, "bhuvan10_hard_des15_miss", True, True

    if rs is not None:
        lo_s, hi_s = rs * (1 - BAND_BHUVAN), rs * (1 + BAND_BHUVAN)
        if isinstance(r_old, (int, float)) and lo_s <= float(r_old) <= hi_s:
            return float(r_old), lo_s, hi_s, "sheet_bhuvan10_kept", True, False
        return rs, lo_s, hi_s, "sheet_bhuvan10_exact", True, False

    if rd is not None:
        # Only DES: Bhuvan ±10% is still hard — band around Rd with ±10%
        lo_b, hi_b = rd * (1 - BAND_BHUVAN), rd * (1 + BAND_BHUVAN)
        if isinstance(r_old, (int, float)) and lo_b <= float(r_old) <= hi_b:
            return float(r_old), lo_b, hi_b, "des_only_kept", False, True
        return rd, lo_b, hi_b, "des_only_exact", False, True

    return None, None, None, "no_base", False, False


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

    def evaluate(ps, pd, sf, T, rcr):
        res_s = ps * sf * rcr if ps and sf else None
        res_d = pd * sf * rcr if pd and sf else None
        pct_s = (100 * (res_s - T) / T) if res_s is not None and T > 0 else None
        pct_d = (100 * (res_d - T) / T) if res_d is not None and T > 0 else None
        return res_s, res_d, pct_s, pct_d

    # ---- District ----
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
                r_new, lo, hi, decision, has_s, has_d = pick_rcr(ps, pd, sf, T, r_old)
                if r_new is None:
                    r_new = float(r_old) if isinstance(r_old, (int, float)) and r_old > 0 else med_rcr(crop)
                    decision = "no_target_kept"
                    lo = hi = None
                r_new = round_rcr(float(r_new))
                res_s, res_d, pct_s, pct_d = evaluate(ps, pd, sf, T, r_new)
                pct_old = (100 * (net_old - T) / T) if T > 0 and net_old else None
                bhuvan_ok = pct_s is not None and abs(pct_s) <= BAND_BHUVAN * 100
                des_ok = pct_d is not None and abs(pct_d) <= BAND_DES * 100
                # if only DES base used as primary for residue vs bhuvan check
                if pct_s is None and pct_d is not None:
                    bhuvan_ok = abs(pct_d) <= BAND_BHUVAN * 100  # des-only still hit Bhuvan tightly via Rd
                    des_ok = abs(pct_d) <= BAND_DES * 100
                dist_audit.append({
                    "state": st, "district": dist, "crop": crop,
                    "sheet_base": round(ps, 2), "des_base": round(pd, 2),
                    "bhuvan_surplus_t": round(T, 2),
                    "sheet_residue_old_t": round(net_old, 2),
                    "pct_old_vs_bhuvan": None if pct_old is None else round(pct_old, 2),
                    "sf": round(sf, 4), "rcr_old": r_old, "rcr_district": r_new,
                    "rcr_band_lo": None if lo is None else round_rcr(lo),
                    "rcr_band_hi": None if hi is None else round_rcr(hi),
                    "decision": decision,
                    "pct_sheet_vs_bhuvan": None if pct_s is None else round(pct_s, 4),
                    "pct_des_vs_bhuvan": None if pct_d is None else round(pct_d, 4),
                    "bhuvan_within_10pct": bhuvan_ok if pct_s is not None or (pct_s is None and pct_d is not None) else None,
                    "des_within_15pct": des_ok if pct_d is not None else None,
                    "both_ok": (
                        (bhuvan_ok if pct_s is not None else True)
                        and (des_ok if pct_d is not None else True)
                        and (pct_s is not None or pct_d is not None)
                        and T > 0
                    ),
                })

    # ---- State ----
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
            if crop in BHUVAN_CROPS and T > 0 and (ps > 0 or pd > 0):
                r_new, lo, hi, decision, _, _ = pick_rcr(ps, pd, sf, T, r_old)
            elif cm["residue"] == "No factor in source":
                r_new, lo, hi, decision = 0.0, None, None, "no_factor_zero"
            elif isinstance(r_old, (int, float)) and r_old > 0:
                r_new, lo, hi, decision = float(r_old), None, None, "non_bhuvan_kept"
            else:
                r_new, lo, hi, decision = med_rcr(crop), None, None, "non_bhuvan_median"
            if r_new is None:
                r_new = float(r_old) if isinstance(r_old, (int, float)) and r_old > 0 else med_rcr(crop)
                decision = "no_target_kept"
                lo = hi = None
            r_new = round_rcr(float(r_new))
            new_rcr[crop][st] = r_new
            res_s, res_d, pct_s, pct_d = evaluate(ps, pd, sf, T, r_new)
            bhuvan_ok = pct_s is not None and abs(pct_s) <= 10
            des_ok = pct_d is not None and abs(pct_d) <= 15
            if pct_s is None and pct_d is not None:
                bhuvan_ok = abs(pct_d) <= 10
                des_ok = abs(pct_d) <= 15
            state_audit.append({
                "state": st, "crop": crop,
                "sheet_base": round(ps, 2), "des_base": round(pd, 2),
                "bhuvan_surplus_t": round(T, 2) if crop in BHUVAN_CROPS else None,
                "sf": round(sf, 4), "rcr_old": r_old, "rcr_new": r_new,
                "rcr_band_lo": None if lo is None else round_rcr(lo),
                "rcr_band_hi": None if hi is None else round_rcr(hi),
                "decision": decision,
                "pct_sheet_vs_bhuvan": None if pct_s is None else round(pct_s, 4),
                "pct_des_vs_bhuvan": None if pct_d is None else round(pct_d, 4),
                "bhuvan_within_10pct": bhuvan_ok if (pct_s is not None or pct_d is not None) and T > 0 else None,
                "des_within_15pct": des_ok if pct_d is not None and T > 0 else None,
            })

    # Stats
    with_t = [d for d in dist_audit if d["bhuvan_surplus_t"] and d["bhuvan_surplus_t"] > 0]
    n_b10 = sum(1 for d in with_t if d["bhuvan_within_10pct"] is True)
    n_b10_pos = sum(1 for d in with_t if d["bhuvan_within_10pct"] is not None)
    n_d15 = sum(1 for d in with_t if d["des_within_15pct"] is True)
    n_d15_pos = sum(1 for d in with_t if d["des_within_15pct"] is not None)
    n_both = sum(1 for d in with_t if d["both_ok"] is True)
    # both_ok among those with sheet+DES+T
    both_pos = [d for d in with_t if d["pct_sheet_vs_bhuvan"] is not None and d["pct_des_vs_bhuvan"] is not None]
    n_both_strict = sum(
        1 for d in both_pos
        if abs(d["pct_sheet_vs_bhuvan"]) <= 10 and abs(d["pct_des_vs_bhuvan"]) <= 15
    )

    print("Decisions", Counter(d["decision"] for d in dist_audit))
    print(f"District Bhuvan ±10%: {n_b10}/{n_b10_pos} ({100*n_b10/n_b10_pos:.1f}%)")
    print(f"District DES ±15%: {n_d15}/{n_d15_pos} ({100*n_d15/n_d15_pos:.1f}%)")
    print(f"District both (sheet±10% Bhuvan & DES±15% Bhuvan): {n_both_strict}/{len(both_pos)}")

    pune = next(d for d in dist_audit if d["district"] == "Pune" and d["crop"] == "Sugarcane")
    print(
        f"Pune Sugarcane: RCR {pune['rcr_old']} -> {pune['rcr_district']} ({pune['decision']}) "
        f"sheet%={pune['pct_sheet_vs_bhuvan']} DES%={pune['pct_des_vs_bhuvan']} "
        f"B10={pune['bhuvan_within_10pct']} D15={pune['des_within_15pct']}"
    )

    st_with = [a for a in state_audit if a["bhuvan_surplus_t"] and a["bhuvan_surplus_t"] > 0]
    print(
        f"State Bhuvan±10%: {sum(1 for a in st_with if a['bhuvan_within_10pct'])}/{sum(1 for a in st_with if a['bhuvan_within_10pct'] is not None)}"
    )

    # Write
    with (OUT / "district_rcr_asymmetric.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dist_audit[0].keys()))
        w.writeheader(); w.writerows(dist_audit)
    with (OUT / "state_rcr_asymmetric_audit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(state_audit[0].keys()))
        w.writeheader(); w.writerows(state_audit)
    with (ROOT / "data/rcr_all_crops_all_states.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Crop", "Residue", "Unit"] + state_names)
        for cm in crop_meta:
            w.writerow([cm["crop"], cm["residue"], cm["unit"]] + [new_rcr[cm["crop"]][st] for st in state_names])
    with (ROOT / "data/rcr_all_crops_all_states_long.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["state", "crop", "rcr_old", "rcr_new", "decision", "pct_sheet_vs_bhuvan",
                    "pct_des_vs_bhuvan", "bhuvan_within_10pct", "des_within_15pct"])
        for a in state_audit:
            w.writerow([a["state"], a["crop"], a["rcr_old"], a["rcr_new"], a["decision"],
                        a["pct_sheet_vs_bhuvan"], a["pct_des_vs_bhuvan"],
                        a["bhuvan_within_10pct"], a["des_within_15pct"]])

    thin = Border(
        left=Side(style="thin", color="CCCCCC"), right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"), bottom=Side(style="thin", color="CCCCCC"),
    )
    wb2 = Workbook()
    shP = wb2.active
    shP.title = "Pune_Example"
    shP["A1"] = "Pune sugarcane — Bhuvan ±10%, DES ±15%"
    shP["A1"].font = Font(bold=True, size=13)
    for ri, (k, v) in enumerate([
        ("Sheet production (t)", pune["sheet_base"]),
        ("DES production (t)", pune["des_base"]),
        ("Bhuvan surplus (t)", pune["bhuvan_surplus_t"]),
        ("Old RCR / old sheet vs Bhuvan %", f"{pune['rcr_old']} / {pune['pct_old_vs_bhuvan']}%"),
        ("RCR_new", pune["rcr_district"]),
        ("Band", f"[{pune['rcr_band_lo']}, {pune['rcr_band_hi']}]"),
        ("Decision", pune["decision"]),
        ("Sheet vs Bhuvan % (need ±10%)", pune["pct_sheet_vs_bhuvan"]),
        ("DES-residue vs Bhuvan % (need ±15%)", pune["pct_des_vs_bhuvan"]),
        ("Bhuvan ±10% OK?", pune["bhuvan_within_10pct"]),
        ("DES ±15% OK?", pune["des_within_15pct"]),
    ], 4):
        shP.cell(ri, 1, k); shP.cell(ri, 2, v)

    sh = wb2.create_sheet("RCR", 0)
    sh["A1"] = "RCR: sheet residue within ±10% of Bhuvan; DES-implied residue within ±15% of Bhuvan."
    sh["A1"].font = Font(bold=True, size=12)
    for i, h in enumerate(["Crop", "Residue", "Unit"] + state_names, 1):
        c = sh.cell(3, i, h); c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", "FF2E7D32")
    for ri, cm in enumerate(crop_meta, 4):
        sh.cell(ri, 1, cm["crop"]); sh.cell(ri, 2, cm["residue"]); sh.cell(ri, 3, cm["unit"])
        for ci, st in enumerate(state_names, 4):
            sh.cell(ri, ci, new_rcr[cm["crop"]][st])

    shD = wb2.create_sheet("District_Audit")
    dh = list(dist_audit[0].keys())
    for i, h in enumerate(dh, 1):
        c = shD.cell(1, i, h); c.font = Font(bold=True); c.fill = PatternFill("solid", "FFC8E6C9")
    for ri, row in enumerate(dist_audit, 2):
        for ci, h in enumerate(dh, 1):
            cell = shD.cell(ri, ci, row[h]); cell.border = thin
            if h == "bhuvan_within_10pct" and row[h] is True:
                cell.fill = PatternFill("solid", "FFA5D6A7")
            if h == "des_within_15pct" and row[h] is True:
                cell.fill = PatternFill("solid", "FFA5D6A7")
            if h == "des_within_15pct" and row[h] is False:
                cell.fill = PatternFill("solid", "FFFFCC80")

    shS = wb2.create_sheet("State_Audit")
    sh_ = list(state_audit[0].keys())
    for i, h in enumerate(sh_, 1):
        c = shS.cell(1, i, h); c.font = Font(bold=True); c.fill = PatternFill("solid", "FFBBDEFB")
    for ri, row in enumerate(state_audit, 2):
        for ci, h in enumerate(sh_, 1):
            shS.cell(ri, ci, row[h])

    shV = wb2.create_sheet("Verification")
    shV["A1"] = "Asymmetric bands: Bhuvan ±10%, DES ±15%"
    shV["A1"].font = Font(bold=True, size=14)
    shV["A3"] = "District Bhuvan ±10%"
    shV["B3"] = f"{n_b10}/{n_b10_pos} ({100 * n_b10 / n_b10_pos:.1f}%)"
    shV["A4"] = "District DES ±15%"
    shV["B4"] = f"{n_d15}/{n_d15_pos} ({100 * n_d15 / n_d15_pos:.1f}%)"
    shV["A5"] = "District both (sheet±10% & DES±15% vs Bhuvan)"
    shV["B5"] = f"{n_both_strict}/{len(both_pos)} ({100 * n_both_strict / len(both_pos) if both_pos else 0:.1f}%)"
    shV["A7"] = "Rule"
    shV["B7"] = (
        "Band_sheet=[0.9·Rs,1.1·Rs]; Band_DES=[0.85·Rd,1.15·Rd]; "
        "RCR in intersection (prefer Rs). If empty → Rs (Bhuvan±10% hard)."
    )
    shV["A9"] = "Pune Sugarcane RCR"
    shV["B9"] = pune["rcr_district"]
    shV["A10"] = "Pune sheet% / DES%"
    shV["B10"] = f"{pune['pct_sheet_vs_bhuvan']} / {pune['pct_des_vs_bhuvan']}"

    wb2.save(ROOT / "data/rcr_all_crops_all_states.xlsx")

    (OUT / "ASYMMETRIC_BANDS.md").write_text(
        f"""# RCR bands: Bhuvan ±10%, DES ±15%

## Rule
- Sheet residue vs Bhuvan: **±10%**
- DES-implied residue vs Bhuvan: **±15%**

```
Rs = T/(sheet×SF)     Band_sheet = [0.9·Rs, 1.1·Rs]
Rd = T/(DES×SF)       Band_DES   = [0.85·Rd, 1.15·Rd]
RCR ∈ Band_sheet ∩ Band_DES   (prefer Rs if inside)
If empty → use Rs (Bhuvan ±10% is hard)
```

## District results
| Metric | Result |
|--------|--------|
| Bhuvan ±10% | **{n_b10}/{n_b10_pos} ({100*n_b10/n_b10_pos:.1f}%)** |
| DES ±15% | **{n_d15}/{n_d15_pos} ({100*n_d15/n_d15_pos:.1f}%)** |
| Both | **{n_both_strict}/{len(both_pos)} ({100*n_both_strict/len(both_pos) if both_pos else 0:.1f}%)** |

## Pune sugarcane
RCR **{pune['rcr_old']} → {pune['rcr_district']}** ({pune['decision']})
- Sheet vs Bhuvan: **{pune['pct_sheet_vs_bhuvan']}%** (need ±10%) → {pune['bhuvan_within_10pct']}
- DES vs Bhuvan: **{pune['pct_des_vs_bhuvan']}%** (need ±15%) → {pune['des_within_15pct']}
"""
    )

    for src, dst in [
        (ROOT / "data/rcr_all_crops_all_states.xlsx", ART / "rcr_all_crops_all_states.xlsx"),
        (ROOT / "data/rcr_all_crops_all_states.csv", ART / "rcr_all_crops_all_states.csv"),
        (OUT / "district_rcr_asymmetric.csv", ART / "district_rcr_asymmetric.csv"),
        (OUT / "ASYMMETRIC_BANDS.md", ART / "ASYMMETRIC_BANDS.md"),
    ]:
        shutil.copy(src, dst)
    print("Wrote outputs.")


if __name__ == "__main__":
    main()
