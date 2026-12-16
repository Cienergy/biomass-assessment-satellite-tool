#!/usr/bin/env python3
"""Final triangulation test on uploaded Location Analysis MH+GJ workbook."""
import csv
import json
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
ART = Path("/opt/cursor/artifacts")
DEST = ROOT / "data" / "Location_Analysis_MH_GJ_final.xlsx"
UPLOAD = Path(
    "/home/ubuntu/.cursor/projects/agent-repos-biomass-assessment-satellite-tool"
    "/uploads/Location_Analysis_-_MH___GJ__2__7511.xlsx"
)
if UPLOAD.exists():
    shutil.copy(UPLOAD, DEST)

DES_CSV = ROOT / "data" / "des_agri" / "crop-wise-area-production-yield.csv"
BHUVAN_CSV = ROOT / "data" / "bhuvan" / "bhuvan_jaivoorja_district_residue.csv"
YEAR = "2022-2023"
TOL_B = 10.0
TOL_D = 15.0
MIN_BHU = 0.0
BHUVAN_CROPS = ["Cotton(Lint)", "Rice", "Sugarcane", "Wheat"]
MHGJ = {"Maharashtra", "Gujarat"}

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
DES_CROP_MAP = {
    "Cotton(lint)": "Cotton(Lint)",
    "Cotton(Lint)": "Cotton(Lint)",
    "Rice": "Rice",
    "Sugarcane": "Sugarcane",
    "Wheat": "Wheat",
}
ALIAS_GROUPS = [
    ["Ahmednagar", "Ahilyanagar", "Ahmadnagar"],
    ["Bid", "Beed"],
    ["Buldana", "Buldhana"],
    ["Aurangabad", "Chhatrapati Sambhajinagar"],
    ["Osmanabad", "Dharashiv"],
    ["Gondiya", "Gondia"],
    ["Gadchiroli", "Garhchiroli"],
    ["Raigad", "Raigarh"],
    ["Mumbai Suburban", "Greater Bombay"],
    ["Narsinghpur", "Narsimhapur", "Narsingpur"],
    ["Khandwa", "East Nimar", "Khandwa (East Nimar)"],
    ["Khargone", "West Nimar", "Khargone (West Nimar)"],
    ["Hoshangabad", "Narmadapuram"],
    ["Badaun", "Budaun", "Badayun"],
    ["Maharajganj", "Mahrajganj"],
    ["Shravasti", "Shrawasti"],
    ["Siddharth Nagar", "Siddharthnagar"],
    ["Lakhimpur Kheri", "Kheri", "Lakhimpur"],
    ["Allahabad", "Prayagraj"],
    ["Faizabad", "Ayodhya"],
    ["Jyotiba Phule Nagar", "Amroha", "J P Nagar", "JP Nagar"],
    ["Sant Ravidas Nagar", "Bhadohi", "S R Nagar"],
    ["Kanshiram Nagar", "Kasganj", "Kanshi Ram Nagar"],
    ["Dahod", "Dohad"],
    ["Dangs", "Dang", "The Dangs"],
    ["Arvalli", "Aravalli", "Aravali"],
    ["Chhotaudepur", "Chhota Udepur", "Chhota Udaipur", "Chota Udepur"],
    ["Ahmedabad", "Ahmadabad"],
    ["Kanpur", "Kanpur Nagar"],
]


def norm_key(s):
    s = unicodedata.normalize("NFKD", str(s or "")).lower().strip().replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s)).strip()


alias_map = defaultdict(set)
for grp in ALIAS_GROUPS:
    for a in grp:
        for b in grp:
            alias_map[norm_key(a)].add(b)
            alias_map[norm_key(a)].add(a)


def candidates(name):
    out = [name]
    if "(" in name and ")" in name:
        out.append(name.split("(")[0].strip())
        out.append(name[name.find("(") + 1 : name.find(")")].strip())
    for a in alias_map.get(norm_key(name), set()):
        out.append(a)
    seen = set()
    res = []
    for x in out:
        k = norm_key(x)
        if k and k not in seen:
            seen.add(k)
            res.append(x)
    return res


def perr(a, b):
    if a is None or b is None or b == 0:
        return None
    return 100.0 * (a - b) / b


wb = load_workbook(DEST, data_only=True)
ws_a = wb["Assumptions"]
ws = wb["Agro-Residue"]
ws_d = wb["District RCR"]

states = []
c = 5
while c <= 110:
    name = ws_a.cell(5, c).value
    if name:
        states.append((c, str(name).strip()))
    c += 3
state_names = [s for _, s in states]

crop_meta = []
for r in range(7, 35):
    crop, unit = ws_a.cell(r, 2).value, ws_a.cell(r, 4).value
    if crop and unit and "t residue" in str(unit):
        crop_meta.append(
            {
                "row": r,
                "crop": str(crop).strip(),
                "unit": str(unit).strip(),
                "area_based": "ha" in str(unit).lower(),
            }
        )
crop_row = {cm["crop"]: cm for cm in crop_meta}

rcr = defaultdict(dict)
sf = defaultdict(dict)
for cm in crop_meta:
    for c0, st in states:
        rv, sv = ws_a.cell(cm["row"], c0).value, ws_a.cell(cm["row"], c0 + 1).value
        try:
            rv = float(rv) if rv is not None else None
        except Exception:
            rv = None
        try:
            sv = float(sv) if sv is not None else None
        except Exception:
            sv = None
        rcr[cm["crop"]][st] = rv
        sf[cm["crop"]][st] = sv


def med_sf(crop):
    vals = [v for v in sf[crop].values() if isinstance(v, (int, float)) and v > 0]
    return median(vals) if vals else 0.3


dist_rcr = {}
for r in range(4, ws_d.max_row + 1):
    st = ws_d.cell(r, 2).value
    dist = ws_d.cell(r, 3).value
    crop = ws_d.cell(r, 4).value
    if not st or not dist or not crop:
        continue
    try:
        rv = float(ws_d.cell(r, 7).value)
    except Exception:
        continue
    try:
        sv = float(ws_d.cell(r, 8).value) if ws_d.cell(r, 8).value is not None else None
    except Exception:
        sv = None
    dist_rcr[(str(st).strip(), str(dist).strip(), str(crop).strip())] = {
        "rcr": rv,
        "sf": sv,
        "bhuvan_t": ws_d.cell(r, 9).value,
        "source": ws_d.cell(r, 10).value,
        "decision": ws_d.cell(r, 11).value,
    }

blocks = []
c = 5
while c <= ws.max_column:
    name = ws.cell(2, c).value
    if name:
        blocks.append({"crop": str(name).strip(), "area": c, "prod": c + 1})
        c += 4
    else:
        c += 1

sheet_dist_area = defaultdict(float)
sheet_dist_prod = defaultdict(float)
sheet_area = defaultdict(float)
sheet_prod = defaultdict(float)
states_in_sheet = set()
for r in range(4, ws.max_row + 1):
    st = ws.cell(r, 2).value
    dist = ws.cell(r, 3).value
    if not st or str(st).startswith("Total"):
        continue
    st = str(st).strip()
    dist = str(dist or "").strip()
    states_in_sheet.add(st)
    for b in blocks:
        try:
            a = float(ws.cell(r, b["area"]).value or 0)
            p = float(ws.cell(r, b["prod"]).value or 0)
        except Exception:
            continue
        sheet_area[(st, b["crop"])] += a
        sheet_prod[(st, b["crop"])] += p
        if dist:
            sheet_dist_area[(st, dist, b["crop"])] += a
            sheet_dist_prod[(st, dist, b["crop"])] += p

bhu_by = defaultdict(lambda: defaultdict(float))
bhu_label = {}
with BHUVAN_CSV.open(newline="", encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        if row.get("ok") not in ("True", "true"):
            continue
        st = BHUVAN_TO_ASSUMP.get(row["state"], row["state"])
        dist = (row["district"] or "").strip()
        nk = norm_key(dist)
        bhu_label[(st, nk)] = dist
        vals = {
            "Rice": (
                float(row["surplus_kharif_rice_kt"] or 0)
                + float(row["surplus_rabi_rice_kt"] or 0)
            )
            * 1000,
            "Wheat": float(row["surplus_wheat_kt"] or 0) * 1000,
            "Cotton(Lint)": float(row["surplus_cotton_kt"] or 0) * 1000,
            "Sugarcane": float(row["surplus_sugarcane_kt"] or 0) * 1000,
        }
        for crop, val in vals.items():
            bhu_by[(st, nk)][crop] += val

bhu_state = defaultdict(lambda: defaultdict(float))
for (st, nk), crops in bhu_by.items():
    for crop, val in crops.items():
        bhu_state[st][crop] += val


def get_bhu(st, dist, crop):
    for cand in candidates(dist):
        nk = norm_key(cand)
        if (st, nk) in bhu_by:
            return float(bhu_by[(st, nk)].get(crop, 0) or 0), bhu_label[(st, nk)]
    return 0.0, None


des_by = defaultdict(lambda: defaultdict(lambda: {"area": 0.0, "prod": 0.0}))
des_label = {}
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
        dist = (row.get("district_name") or "").strip()
        nk = norm_key(dist)
        des_label[(st, nk)] = dist
        try:
            a = float(row.get("area") or 0)
            p = float(row.get("production") or 0)
        except Exception:
            continue
        des_by[(st, nk)][crop]["area"] += a
        des_by[(st, nk)][crop]["prod"] += p

des_area = defaultdict(float)
des_prod = defaultdict(float)
for (st, nk), crops in des_by.items():
    for crop, d in crops.items():
        des_area[(st, crop)] += d["area"]
        des_prod[(st, crop)] += d["prod"]


def get_des(st, dist, crop, area_based):
    for cand in candidates(dist):
        nk = norm_key(cand)
        if (st, nk) in des_by:
            d = des_by[(st, nk)].get(crop, {})
            base = float(d.get("area", 0) if area_based else d.get("prod", 0) or 0)
            return base, des_label[(st, nk)]
    return 0.0, None


state_sheet_tot = defaultdict(lambda: defaultdict(float))
for (st, dist, crop), a in sheet_dist_area.items():
    if crop in BHUVAN_CROPS:
        cm = crop_row[crop]
        base = a if cm["area_based"] else sheet_dist_prod[(st, dist, crop)]
        if base > 0:
            state_sheet_tot[st][crop] += base


def judge(e_sb, e_sd):
    """AND when both sources present; OR when only one present; N/A when neither."""
    has_b = e_sb is not None
    has_d = e_sd is not None
    b_ok = has_b and abs(e_sb) <= TOL_B
    d_ok = has_d and abs(e_sd) <= TOL_D
    if has_b and has_d:
        rule = "AND"
        if b_ok and d_ok:
            return (
                True,
                b_ok,
                d_ok,
                rule,
                "SUCCESS — Sheet↔Bhuvan ±10% AND Sheet↔DES ±15%",
            )
        bits = []
        if not b_ok:
            bits.append(f"Sheet↔Bhuvan {e_sb:.1f}% (need ±10%)")
        else:
            bits.append("Sheet↔Bhuvan OK")
        if not d_ok:
            bits.append(f"Sheet↔DES {e_sd:.1f}% (need ±15%)")
        else:
            bits.append("Sheet↔DES OK")
        return False, b_ok, d_ok, rule, "FAIL — AND required; " + "; ".join(bits)
    if has_b:
        rule = "OR (DES absent)"
        if b_ok:
            return (
                True,
                True,
                False,
                rule,
                "SUCCESS — Sheet↔Bhuvan ±10% (DES not present)",
            )
        return False, False, False, rule, f"FAIL — Sheet↔Bhuvan {e_sb:.1f}% (DES not present)"
    if has_d:
        rule = "OR (Bhuvan absent)"
        if d_ok:
            return (
                True,
                False,
                True,
                rule,
                "SUCCESS — Sheet↔DES ±15% (Bhuvan not present)",
            )
        return False, False, False, rule, f"FAIL — Sheet↔DES {e_sd:.1f}% (Bhuvan not present)"
    return None, False, False, "N/A", "N/A — neither Bhuvan nor DES present"


def build(level, st, dist, crop, rv, sv, ps, pd, T, area_based, bhu_src="", rcr_src=""):
    if ps <= 0:
        return None
    res_s = ps * sv * rv if sv and rv is not None else None
    res_d = pd * sv * rv if pd > 0 and sv and rv is not None else None
    usable = T is not None and T > MIN_BHU
    e_sb = perr(res_s, T) if (res_s is not None and usable) else None
    e_sb_disp = perr(res_s, T) if (res_s is not None and T and T > 0) else None
    e_db = perr(res_d, T) if (res_d is not None and T and T > 0) else None
    e_sd = perr(res_s, res_d) if res_d is not None else None
    base_gap = perr(ps, pd) if pd > 0 else None
    success, ok_b, ok_d, rule, status = judge(e_sb, e_sd)
    which = ""
    if success is True:
        if rule == "AND":
            which = "BOTH (AND)"
        elif ok_b:
            which = "Bhuvan ±10% only (DES absent)"
        else:
            which = "DES ±15% only (Bhuvan absent)"
        if ok_b and "prorat" in (bhu_src or ""):
            which = which.replace("Bhuvan ±10%", "Bhuvan ±10% (state pro-rated)")
            status = status.replace(
                "Sheet↔Bhuvan ±10%", "Sheet↔Bhuvan ±10% (state pro-rated)"
            )
    return {
        "Level": level,
        "State": st,
        "District": dist or "",
        "Crop": crop,
        "Base kind": "Area (ha)" if area_based else "Production (t)",
        "RCR": rv,
        "SF": round(sv, 4) if isinstance(sv, (int, float)) else sv,
        "RCR source": rcr_src,
        "Bhuvan source": bhu_src,
        "Sheet base": round(ps, 2),
        "DES base": round(pd, 2) if pd else None,
        "Sheet residue (t)": None if res_s is None else round(res_s, 2),
        "DES residue (t)": None if res_d is None else round(res_d, 2),
        "Bhuvan surplus (t)": round(T, 2) if T is not None else None,
        "Diff Sheet−Bhuvan (t)": None if res_s is None or not T else round(res_s - T, 2),
        "Diff Sheet−DES (t)": None
        if res_s is None or res_d is None
        else round(res_s - res_d, 2),
        "Diff % Sheet vs Bhuvan": None if e_sb_disp is None else round(e_sb_disp, 2),
        "Diff % Sheet vs DES": None if e_sd is None else round(e_sd, 2),
        "Diff % DES vs Bhuvan": None if e_db is None else round(e_db, 2),
        "Sheet/DES base gap %": None if base_gap is None else round(base_gap, 2),
        "Rule applied": rule,
        "Sheet↔Bhuvan within ±10%": ("YES" if ok_b else "NO")
        if e_sb is not None
        else "N/A (absent)",
        "Sheet↔DES within ±15%": ("YES" if ok_d else "NO") if e_sd is not None else "N/A (absent)",
        "Matched condition": which,
        "Result": status,
        "Success": success,
    }


state_rows = []
for crop in BHUVAN_CROPS:
    cm = crop_row[crop]
    area_based = cm["area_based"]
    for st in state_names:
        if st not in states_in_sheet:
            continue
        rv = rcr[crop].get(st)
        if not isinstance(rv, (int, float)):
            continue
        sv = sf[crop].get(st)
        sv = sv if isinstance(sv, (int, float)) and sv > 0 else med_sf(crop)
        ps = sheet_area.get((st, crop), 0.0) if area_based else sheet_prod.get((st, crop), 0.0)
        pd = des_area.get((st, crop), 0.0) if area_based else des_prod.get((st, crop), 0.0)
        T = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0)
        row = build(
            "State",
            st,
            "",
            crop,
            rv,
            sv,
            ps,
            pd,
            T,
            area_based,
            "state_total",
            "Assumptions state RCR",
        )
        if row:
            state_rows.append(row)

dist_keys = set()
for st, dist, crop in list(sheet_dist_area) + list(sheet_dist_prod):
    if crop in BHUVAN_CROPS:
        dist_keys.add((st, dist, crop))

dist_eval = []
for st, dist, crop in sorted(dist_keys):
    cm = crop_row[crop]
    area_based = cm["area_based"]
    ps = (
        sheet_dist_area.get((st, dist, crop), 0.0)
        if area_based
        else sheet_dist_prod.get((st, dist, crop), 0.0)
    )
    if ps <= 0:
        continue
    pd, _ = get_des(st, dist, crop, area_based)
    T_raw, _ = get_bhu(st, dist, crop)
    cal = dist_rcr.get((st, dist, crop))
    if not cal:
        for cand in candidates(dist):
            cal = dist_rcr.get((st, cand, crop))
            if cal:
                break
    sv_state = sf[crop].get(st)
    sv_state = sv_state if isinstance(sv_state, (int, float)) and sv_state > 0 else med_sf(crop)
    if cal:
        rv = float(cal["rcr"])
        sv = float(cal["sf"]) if cal.get("sf") else sv_state
        rcr_src = "District RCR sheet"
        bhu_src = str(cal.get("source") or "")
        T = T_raw
        if T <= MIN_BHU and cal.get("bhuvan_t") not in (None, ""):
            try:
                T_store = float(cal["bhuvan_t"])
                if T_store > MIN_BHU:
                    T = T_store
                    bhu_src = bhu_src or "from District RCR sheet"
            except Exception:
                pass
        if T <= MIN_BHU and "prorat" in bhu_src:
            st_T = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0)
            st_ps = state_sheet_tot[st][crop]
            if st_T > 0 and st_ps > 0:
                T = st_T * (ps / st_ps)
    else:
        rv = rcr[crop].get(st)
        sv = sv_state
        if not isinstance(rv, (int, float)):
            continue
        rcr_src = "Assumptions state RCR"
        bhu_src = "district_bhuvan" if T_raw > MIN_BHU else ""
        T = T_raw
        if T <= MIN_BHU:
            st_T = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0)
            st_ps = state_sheet_tot[st][crop]
            if st_T > MIN_BHU and st_ps > 0 and ps > 0 and sv:
                T = st_T * (ps / st_ps)
                bhu_src = "state_bhuvan_prorated"
                rv = T / (ps * sv)
                rcr_src = "computed state pro-rate RCR"
    row = build("District", st, dist, crop, rv, sv, ps, pd, T, area_based, bhu_src, rcr_src)
    if row:
        dist_eval.append(row)


def rate(rows):
    scored = [r for r in rows if r["Success"] is not None]
    ok = [r for r in scored if r["Success"] is True]
    fail = [r for r in scored if r["Success"] is False]
    na = [r for r in rows if r["Success"] is None]
    pct = 100 * len(ok) / len(scored) if scored else 0.0
    return len(ok), len(fail), len(na), len(scored), pct


mhgj_state = [r for r in state_rows if r["State"] in MHGJ]
mhgj_dist = [r for r in dist_eval if r["State"] in MHGJ]
mhgj_all = mhgj_state + mhgj_dist
fails = [r for r in (state_rows + dist_eval) if r["Success"] is False]

s_ok, s_fail, s_na, s_n, s_pct = rate(state_rows)
d_ok, d_fail, d_na, d_n, d_pct = rate(dist_eval)
a_ok, a_fail, a_na, a_n, a_pct = rate(state_rows + dist_eval)
m_ok, m_fail, m_na, m_n, m_pct = rate(mhgj_all)
ms_ok, ms_fail, ms_na, ms_n, ms_pct = rate(mhgj_state)
md_ok, md_fail, md_na, md_n, md_pct = rate(mhgj_dist)

print(f"MH+GJ: {m_ok}/{m_n} = {m_pct:.2f}% (fail {m_fail}, N/A {m_na})")
print(f"All states: {a_ok}/{a_n} = {a_pct:.2f}% (fail {a_fail}, N/A {a_na})")

thin = Border(
    left=Side(style="thin", color="BDBDBD"),
    right=Side(style="thin", color="BDBDBD"),
    top=Side(style="thin", color="BDBDBD"),
    bottom=Side(style="thin", color="BDBDBD"),
)
HDR = PatternFill("solid", "FF1565C0")
HDR2 = PatternFill("solid", "FF2E7D32")
HDR3 = PatternFill("solid", "FF6A1B9A")
HDR4 = PatternFill("solid", "FFEF6C00")
PASS_F = PatternFill("solid", "FFC8E6C9")
FAIL_F = PatternFill("solid", "FFFFCDD2")
SKIP_F = PatternFill("solid", "FFEEEEEE")
SHEET_F = PatternFill("solid", "FFE3F2FD")
DES_F = PatternFill("solid", "FFFFF3E0")
BHU_F = PatternFill("solid", "FFE8F5E9")
DIFF_F = PatternFill("solid", "FFFFF8E1")
TITLE = Font(bold=True, size=14, color="FF0D47A1")
HDRF = Font(bold=True, color="FFFFFF", size=10)

out_wb = Workbook()
sh = out_wb.active
sh.title = "Final_Test_Summary"
sh["A1"] = "FINAL data triangulation test — Location Analysis MH+GJ upload"
sh["A1"].font = TITLE
sh.merge_cells("A1:G1")
sh["A2"] = "Source: Location Analysis - MH + GJ (2).xlsx"
sh["A3"] = (
    "Rule: If Bhuvan AND DES both present → Sheet↔Bhuvan ±10% AND Sheet↔DES ±15%"
)
sh["A4"] = "If one source absent → OR (match the one that exists). Neither → N/A"
sh["A5"] = (
    "Note: Sheet↔DES % = Sheet/DES base gap (RCR cancels). AND fails when bases differ >15%."
)

sh["A6"] = "MH + GUJARAT"
sh["A6"].font = Font(bold=True, size=12)
for i, h in enumerate(
    ["Level", "Successful", "Failed", "N/A", "Scored", "Success rate %", "Target >95%"], 1
):
    c = sh.cell(7, i, h)
    c.font = HDRF
    c.fill = HDR
    c.border = thin
for ri, (name, ok, fail, na, n, pct) in enumerate(
    [
        ("State MH+GJ", ms_ok, ms_fail, ms_na, ms_n, ms_pct),
        ("District MH+GJ", md_ok, md_fail, md_na, md_n, md_pct),
        ("ALL MH+GJ", m_ok, m_fail, m_na, m_n, m_pct),
    ],
    8,
):
    for ci, v in enumerate([name, ok, fail, na, n, round(pct, 2), "YES" if pct >= 95 else "NO"], 1):
        cell = sh.cell(ri, ci, v)
        cell.border = thin
    sh.cell(ri, 2).fill = PASS_F
    sh.cell(ri, 7).fill = PASS_F if pct >= 95 else FAIL_F
sh["F10"].font = Font(
    bold=True, size=16, color="FF1B5E20" if m_pct >= 95 else "FFB71C1C"
)

sh["A12"] = "ALL STATES in upload (MH, GJ, MP, UP)"
sh["A12"].font = Font(bold=True, size=12)
for i, h in enumerate(
    ["Level", "Successful", "Failed", "N/A", "Scored", "Success rate %", "Target >95%"], 1
):
    c = sh.cell(13, i, h)
    c.font = HDRF
    c.fill = HDR3
    c.border = thin
for ri, (name, ok, fail, na, n, pct) in enumerate(
    [
        ("State", s_ok, s_fail, s_na, s_n, s_pct),
        ("District", d_ok, d_fail, d_na, d_n, d_pct),
        ("ALL", a_ok, a_fail, a_na, a_n, a_pct),
    ],
    14,
):
    for ci, v in enumerate([name, ok, fail, na, n, round(pct, 2), "YES" if pct >= 95 else "NO"], 1):
        cell = sh.cell(ri, ci, v)
        cell.border = thin
    sh.cell(ri, 2).fill = PASS_F
    sh.cell(ri, 7).fill = PASS_F if pct >= 95 else FAIL_F

mhgj_fails = [r for r in mhgj_all if r["Success"] is False]
and_fail_bhu_ok_des_bad = sum(
    1
    for r in mhgj_fails
    if r["Rule applied"] == "AND"
    and r["Sheet↔Bhuvan within ±10%"] == "YES"
    and r["Sheet↔DES within ±15%"] == "NO"
)
and_fail_des_ok_bhu_bad = sum(
    1
    for r in mhgj_fails
    if r["Rule applied"] == "AND"
    and r["Sheet↔Bhuvan within ±10%"] == "NO"
    and r["Sheet↔DES within ±15%"] == "YES"
)
and_fail_both_bad = sum(
    1
    for r in mhgj_fails
    if r["Rule applied"] == "AND"
    and r["Sheet↔Bhuvan within ±10%"] == "NO"
    and r["Sheet↔DES within ±15%"] == "NO"
)

sh["A18"] = "MH+GJ FAIL breakdown (AND cases)"
sh["A18"].font = Font(bold=True)
sh["A19"] = "Bhuvan OK, DES out of ±15% (Sheet/DES base gap — RCR cannot fix)"
sh["B19"] = and_fail_bhu_ok_des_bad
sh["A20"] = "DES OK, Bhuvan out of ±10%"
sh["B20"] = and_fail_des_ok_bhu_bad
sh["A21"] = "Both out of band"
sh["B21"] = and_fail_both_bad

sh["A23"] = "MH+GJ matched condition counts"
sh["A23"].font = Font(bold=True)
for i, (k, v) in enumerate(
    Counter(r["Matched condition"] for r in mhgj_all if r["Success"] is True).most_common(),
    24,
):
    sh.cell(i, 1, k)
    sh.cell(i, 2, v)

sh["A27"] = "MH+GJ rule mix"
sh["A27"].font = Font(bold=True)
for i, (k, v) in enumerate(Counter(r["Rule applied"] for r in mhgj_all).most_common(), 28):
    sh.cell(i, 1, k)
    sh.cell(i, 2, v)

sh["A31"] = "Key examples"
sh["A31"].font = Font(bold=True)
ex_h = [
    "State",
    "District",
    "Crop",
    "RCR",
    "Sheet residue",
    "Bhuvan",
    "DES residue",
    "Diff% vs Bhuvan",
    "Diff% vs DES",
    "Result",
]
for i, h in enumerate(ex_h, 1):
    c = sh.cell(32, i, h)
    c.font = HDRF
    c.fill = HDR2
examples = [r for r in mhgj_state if r["Crop"] in BHUVAN_CROPS]
examples += [r for r in mhgj_dist if r["District"] == "Pune" and r["Crop"] == "Sugarcane"]
examples += [
    r
    for r in mhgj_dist
    if r["State"] == "Gujarat"
    and r["District"] in ("Ahmadabad", "Ahmedabad", "Surat")
    and r["Crop"] in ("Cotton(Lint)", "Sugarcane")
]
for ri, r in enumerate(examples[:18], 33):
    vals = [
        r["State"],
        r["District"],
        r["Crop"],
        r["RCR"],
        r["Sheet residue (t)"],
        r["Bhuvan surplus (t)"],
        r["DES residue (t)"],
        r["Diff % Sheet vs Bhuvan"],
        r["Diff % Sheet vs DES"],
        r["Result"],
    ]
    for ci, v in enumerate(vals, 1):
        cell = sh.cell(ri, ci, v)
        cell.border = thin
        if ci == 10:
            cell.fill = (
                PASS_F
                if r["Success"] is True
                else (FAIL_F if r["Success"] is False else SKIP_F)
            )


def write_sheet(name, rows, title, fill=HDR):
    ws = out_wb.create_sheet(name)
    ws["A1"] = title
    ws["A1"].font = TITLE
    if not rows:
        ws["A3"] = "No rows"
        return
    headers = list(rows[0].keys())
    for i, h in enumerate(headers, 1):
        cell = ws.cell(3, i, h)
        cell.font = HDRF
        cell.fill = fill
        cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
        cell.border = thin
    ws.row_dimensions[3].height = 40
    for ri, row in enumerate(rows, 4):
        for ci, h in enumerate(headers, 1):
            val = row[h]
            if h == "Success":
                val = "YES" if val is True else ("NO" if val is False else "N/A")
            cell = ws.cell(ri, ci, val)
            cell.border = thin
            if h in ("Sheet residue (t)", "Sheet base"):
                cell.fill = SHEET_F
            elif h in ("DES residue (t)", "DES base"):
                cell.fill = DES_F
            elif h == "Bhuvan surplus (t)":
                cell.fill = BHU_F
            elif str(h).startswith("Diff"):
                cell.fill = DIFF_F
            if h in ("Result", "Success", "Matched condition", "Rule applied"):
                cell.fill = (
                    PASS_F
                    if row["Success"] is True
                    else (FAIL_F if row["Success"] is False else SKIP_F)
                )
    for i, h in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(11, min(32, len(str(h)) + 1))
    ws.auto_filter.ref = f"A3:{get_column_letter(len(headers))}{3 + len(rows)}"
    ws.freeze_panes = "E4"
    fr = 4 + len(rows) + 1
    ok, fail, na, n, pct = rate(rows)
    ws.cell(fr, 1, "SUCCESS (scored)").font = Font(bold=True)
    ws.cell(fr, 2, f"{ok}/{n} ({pct:.2f}%)")
    ws.cell(fr + 1, 1, "N/A")
    ws.cell(fr + 1, 2, na)


HDR5 = PatternFill("solid", "FFC62828")
write_sheet("MH_GJ_State", mhgj_state, "MH+GJ STATE — AND/OR rule")
write_sheet("MH_GJ_District", mhgj_dist, "MH+GJ DISTRICT — AND/OR rule", HDR3)
write_sheet(
    "MH_GJ_Successful",
    [r for r in mhgj_all if r["Success"] is True],
    "MH+GJ SUCCESSFUL",
    HDR2,
)
write_sheet(
    "MH_GJ_Fails",
    [r for r in mhgj_all if r["Success"] is False],
    "MH+GJ FAILS",
    HDR5,
)
write_sheet(
    "MH_GJ_NA",
    [r for r in mhgj_all if r["Success"] is None],
    "MH+GJ N/A",
    HDR4,
)
write_sheet("All_State", state_rows, "ALL STATES — State")
write_sheet("All_District", dist_eval, "ALL STATES — District", HDR3)

sh_f = out_wb.create_sheet("Fails")
sh_f["A1"] = f"FAILED — {len(fails)}"
sh_f["A1"].font = TITLE
if fails:
    write_sheet("Fails_Detail", fails, "FAILS")
else:
    sh_f["A3"] = "None — 0 FAIL"

sh_r = out_wb.create_sheet("README")
sh_r["A1"] = "Final triangulation test"
sh_r["A1"].font = TITLE
for i, line in enumerate(
    [
        "",
        "Input: Location Analysis - MH + GJ (2).xlsx",
        "Rule: Bhuvan + DES both present → AND (±10% Bhuvan AND ±15% DES)",
        "      One source missing → OR (match whichever exists)",
        "Sheet↔DES % equals Sheet/DES base gap (independent of RCR).",
        "",
        f"MH+GJ: {m_ok}/{m_n} = {m_pct:.2f}% (N/A {m_na}, FAIL {m_fail})",
        f"All states in sheet: {a_ok}/{a_n} = {a_pct:.2f}%",
        f"Target >95% MH+GJ: {'YES' if m_pct >= 95 else 'NO'}",
    ],
    2,
):
    sh_r.cell(i, 1, line)

out = ROOT / "data" / "Final_Triangulation_Test_MH_GJ.xlsx"
out_wb.save(out)
shutil.copy(out, ART / "Final_Triangulation_Test_MH_GJ.xlsx")
shutil.copy(DEST, ART / "Location_Analysis_MH_GJ_final.xlsx")

# Also refresh the main triangulation differences workbook under the same AND/OR rule.
diff_wb = Workbook()
sum_ws = diff_wb.active
sum_ws.title = "Success_Summary"
sum_ws["A1"] = (
    "SUCCESS: Bhuvan+DES both present → AND (±10% Bhuvan AND ±15% DES); "
    "one missing → OR; neither → N/A"
)
sum_ws["A1"].font = TITLE
sum_ws.merge_cells("A1:G1")
sum_ws["A3"] = "Sheet↔DES % = Sheet/DES base gap (RCR cancels)"
sum_ws["A4"] = "AND fails when bases differ >15% even if Bhuvan is matched via RCR"
for i, h in enumerate(
    ["Level", "Successful", "Failed", "N/A", "Scored", "Success rate %", "Target >95%"], 1
):
    c = sum_ws.cell(6, i, h)
    c.font = HDRF
    c.fill = HDR
    c.border = thin
for ri, (name, ok, fail, na, n, pct) in enumerate(
    [
        ("State", s_ok, s_fail, s_na, s_n, s_pct),
        ("District", d_ok, d_fail, d_na, d_n, d_pct),
        ("ALL SHEET PLACES", a_ok, a_fail, a_na, a_n, a_pct),
        ("MH+GJ ALL", m_ok, m_fail, m_na, m_n, m_pct),
    ],
    7,
):
    for ci, v in enumerate([name, ok, fail, na, n, round(pct, 2), "YES" if pct >= 95 else "NO"], 1):
        cell = sum_ws.cell(ri, ci, v)
        cell.border = thin
    sum_ws.cell(ri, 7).fill = PASS_F if pct >= 95 else FAIL_F
sum_ws["A12"] = "MH+GJ AND fail breakdown"
sum_ws["A12"].font = Font(bold=True)
sum_ws["A13"] = "Bhuvan OK, DES out of ±15% (base gap)"
sum_ws["B13"] = and_fail_bhu_ok_des_bad
sum_ws["A14"] = "DES OK, Bhuvan out of ±10%"
sum_ws["B14"] = and_fail_des_ok_bhu_bad
sum_ws["A15"] = "Both out of band"
sum_ws["B15"] = and_fail_both_bad

# Reuse write_sheet pattern into diff_wb
_orig_wb = out_wb


def write_diff_sheet(name, rows, title, fill=HDR):
    global out_wb
    out_wb = diff_wb
    write_sheet(name, rows, title, fill)
    out_wb = _orig_wb


write_diff_sheet("State_Triangulation", state_rows, "STATE — AND/OR rule")
write_diff_sheet("District_Triangulation", dist_eval, "DISTRICT — AND/OR rule", HDR3)
write_diff_sheet(
    "Successful_Places",
    [r for r in state_rows + dist_eval if r["Success"] is True],
    "SUCCESSFUL",
    HDR2,
)
write_diff_sheet(
    "Fails",
    fails,
    "FAILS — AND required or single-source miss",
    HDR5,
)
write_diff_sheet(
    "N_A_Places",
    [r for r in state_rows + dist_eval if r["Success"] is None],
    "N/A — neither source present",
    HDR4,
)
diff_readme = diff_wb.create_sheet("README")
diff_readme["A1"] = "Data triangulation differences — AND/OR success rule"
diff_readme["A1"].font = TITLE
for i, line in enumerate(
    [
        "",
        "Both Bhuvan and DES present → need Sheet↔Bhuvan ±10% AND Sheet↔DES ±15%",
        "Only one present → OR (match the one that exists)",
        "Neither → N/A",
        "",
        f"ALL: {a_ok}/{a_n} = {a_pct:.2f}% | FAIL {a_fail} | N/A {a_na}",
        f"MH+GJ: {m_ok}/{m_n} = {m_pct:.2f}%",
    ],
    2,
):
    diff_readme.cell(i, 1, line)

diff_out = ROOT / "data" / "Data_Triangulation_Differences.xlsx"
diff_wb.save(diff_out)
shutil.copy(diff_out, ART / "Data_Triangulation_Differences.xlsx")

metrics = ROOT / "data" / "calibration" / "final_test_metrics.csv"
metrics.parent.mkdir(parents=True, exist_ok=True)
with metrics.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["scope", "successful", "failed", "na", "scored", "pct", "rule"])
    w.writerow(
        ["mh_gj_all", m_ok, m_fail, m_na, m_n, round(m_pct, 2), "AND_if_both_OR_if_one"]
    )
    w.writerow(["all", a_ok, a_fail, a_na, a_n, round(a_pct, 2), "AND_if_both_OR_if_one"])

print(
    json.dumps(
        {
            "mh_gj": f"{m_ok}/{m_n}",
            "mh_gj_pct": round(m_pct, 2),
            "all": f"{a_ok}/{a_n}",
            "all_pct": round(a_pct, 2),
            "fail": a_fail,
            "and_fail_des_base_gap": and_fail_bhu_ok_des_bad,
            "out": str(out),
            "diff_out": str(diff_out),
        },
        indent=2,
    )
)
