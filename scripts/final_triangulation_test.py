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
TOL_D = 20.0  # Sheet↔DES band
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


def metrics(rv, sv, ps, pd, T):
    """Residue + % diffs for a candidate RCR."""
    res_s = ps * sv * rv if sv and rv is not None else None
    res_d = pd * sv * rv if pd > 0 and sv and rv is not None else None
    usable = T is not None and T > MIN_BHU
    e_sb = perr(res_s, T) if (res_s is not None and usable) else None
    e_sb_disp = perr(res_s, T) if (res_s is not None and T and T > 0) else None
    e_db = perr(res_d, T) if (res_d is not None and T and T > 0) else None
    e_sd = perr(res_s, res_d) if res_d is not None else None
    base_gap = perr(ps, pd) if pd > 0 else None
    b_ok = e_sb is not None and abs(e_sb) <= TOL_B
    d_ok = e_sd is not None and abs(e_sd) <= TOL_D
    return {
        "res_s": res_s,
        "res_d": res_d,
        "e_sb": e_sb,
        "e_sb_disp": e_sb_disp,
        "e_db": e_db,
        "e_sd": e_sd,
        "base_gap": base_gap,
        "b_ok": b_ok,
        "d_ok": d_ok,
        "has_b": e_sb is not None,
        "has_d": e_sd is not None,
    }


def waterfall(rv0, sv, ps, pd, T, allow_rcr_adjust=True):
    """
    1) AND if both present and both in band
    2) else OR if either in band
    3) else (if allowed) adjust RCR to Bhuvan (Sheet residue = T)
    4) else if Bhuvan missing (if allowed) adjust RCR to DES
    District rows use allow_rcr_adjust=False — only state-wise RCR exists.
    """
    m0 = metrics(rv0, sv, ps, pd, T)
    rcr_adj = False
    rv = rv0
    m = m0

    # Step 1: AND
    if m0["has_b"] and m0["has_d"] and m0["b_ok"] and m0["d_ok"]:
        return (
            True,
            rv,
            rv0,
            rcr_adj,
            m,
            "AND",
            "BOTH (AND)",
            "SUCCESS — Sheet↔Bhuvan ±10% AND Sheet↔DES ±20%",
        )

    # Step 2: OR
    if m0["b_ok"] or m0["d_ok"]:
        if m0["b_ok"]:
            which = "OR — Bhuvan ±10%"
            status = (
                "SUCCESS — OR after AND fail; Sheet↔Bhuvan ±10%"
                if m0["has_d"]
                else "SUCCESS — OR; Sheet↔Bhuvan ±10% (DES not present)"
            )
        else:
            which = "OR — DES ±20%"
            status = (
                "SUCCESS — OR after AND fail; Sheet↔DES ±20%"
                if m0["has_b"]
                else "SUCCESS — OR; Sheet↔DES ±20% (Bhuvan not present)"
            )
        return True, rv, rv0, rcr_adj, m, "OR", which, status

    if not allow_rcr_adjust:
        # Fixed state RCR — cannot invent a district RCR
        if not m0["has_b"] and not m0["has_d"]:
            return (
                None,
                rv,
                rv0,
                False,
                m,
                "N/A",
                "",
                "N/A — neither usable Bhuvan nor DES present",
            )
        bits = []
        if m0["has_b"]:
            bits.append(f"Sheet↔Bhuvan {m0['e_sb']:.1f}%")
        if m0["has_d"]:
            bits.append(f"Sheet↔DES {m0['e_sd']:.1f}%")
        return (
            False,
            rv,
            rv0,
            False,
            m,
            "FAIL (state RCR fixed)",
            "",
            "FAIL — AND/OR miss with state RCR; " + "; ".join(bits),
        )

    # Step 3: adjust RCR to Bhuvan (state-level only)
    usable = T is not None and T > MIN_BHU
    if usable and sv and ps > 0:
        rv = T / (ps * sv)
        m = metrics(rv, sv, ps, pd, T)
        return (
            True,
            rv,
            rv0,
            True,
            m,
            "RCR adjusted to Bhuvan",
            "RCR → Bhuvan",
            "SUCCESS — OR failed; state RCR adjusted so Sheet residue = Bhuvan surplus",
        )

    # Step 4: Bhuvan missing → adjust state RCR to DES
    if pd > 0 and sv and ps > 0 and rv0 is not None:
        rv = rv0 * (pd / ps)
        m = metrics(rv, sv, ps, pd, T)
        return (
            True,
            rv,
            rv0,
            True,
            m,
            "RCR adjusted to DES",
            "RCR → DES",
            "SUCCESS — OR failed, Bhuvan absent; state RCR adjusted to DES residue tonnage",
        )

    return (
        None,
        rv,
        rv0,
        False,
        m,
        "N/A",
        "",
        "N/A — neither usable Bhuvan nor DES present",
    )


def build(
    level,
    st,
    dist,
    crop,
    rv,
    sv,
    ps,
    pd,
    T,
    area_based,
    bhu_src="",
    rcr_src="",
    allow_rcr_adjust=True,
):
    if ps <= 0:
        return None
    success, rv_final, rv0, rcr_adj, m, path, which, status = waterfall(
        rv, sv, ps, pd, T, allow_rcr_adjust=allow_rcr_adjust
    )
    if success is True and "prorat" in (bhu_src or "") and "Bhuvan" in which:
        which = which.replace("Bhuvan", "Bhuvan (state pro-rated)")
        status = status.replace("Bhuvan", "Bhuvan (state pro-rated)")
    return {
        "Level": level,
        "State": st,
        "District": dist or "",
        "Crop": crop,
        "Base kind": "Area (ha)" if area_based else "Production (t)",
        "RCR original": round(rv0, 6) if isinstance(rv0, (int, float)) else rv0,
        "RCR final": round(rv_final, 6) if isinstance(rv_final, (int, float)) else rv_final,
        "RCR adjusted": "YES" if rcr_adj else "NO",
        "SF": round(sv, 4) if isinstance(sv, (int, float)) else sv,
        "RCR source": rcr_src + (" → adjusted" if rcr_adj else ""),
        "Bhuvan source": bhu_src,
        "Sheet base": round(ps, 2),
        "DES base": round(pd, 2) if pd else None,
        "Sheet residue (t)": None if m["res_s"] is None else round(m["res_s"], 2),
        "DES residue (t)": None if m["res_d"] is None else round(m["res_d"], 2),
        "Bhuvan surplus (t)": round(T, 2) if T is not None else None,
        "Diff Sheet−Bhuvan (t)": None
        if m["res_s"] is None or not T
        else round(m["res_s"] - T, 2),
        "Diff Sheet−DES (t)": None
        if m["res_s"] is None or m["res_d"] is None
        else round(m["res_s"] - m["res_d"], 2),
        "Diff % Sheet vs Bhuvan": None if m["e_sb_disp"] is None else round(m["e_sb_disp"], 2),
        "Diff % Sheet vs DES": None if m["e_sd"] is None else round(m["e_sd"], 2),
        "Diff % DES vs Bhuvan": None if m["e_db"] is None else round(m["e_db"], 2),
        "Sheet/DES base gap %": None if m["base_gap"] is None else round(m["base_gap"], 2),
        "Path": path,
        "Sheet↔Bhuvan within ±10%": ("YES" if m["b_ok"] else "NO")
        if m["has_b"]
        else "N/A (absent)",
        "Sheet↔DES within ±20%": ("YES" if m["d_ok"] else "NO")
        if m["has_d"]
        else "N/A (absent)",
        "Matched condition": which,
        "Result": status,
        "Success": success,
    }


def district_inputs(st, crop):
    """District bases + Bhuvan/DES for one state×crop. Missing Bhuvan → state pro-rate."""
    cm = crop_row[crop]
    area_based = cm["area_based"]
    sv = sf[crop].get(st)
    sv = sv if isinstance(sv, (int, float)) and sv > 0 else med_sf(crop)
    rows = []
    dists = {d for (s, d, c) in sheet_dist_area if s == st and c == crop} | {
        d for (s, d, c) in sheet_dist_prod if s == st and c == crop
    }
    for dist in sorted(dists):
        ps = (
            sheet_dist_area.get((st, dist, crop), 0.0)
            if area_based
            else sheet_dist_prod.get((st, dist, crop), 0.0)
        )
        if ps <= 0:
            continue
        pd, _ = get_des(st, dist, crop, area_based)
        T_raw, _ = get_bhu(st, dist, crop)
        T = T_raw
        bhu_src = "district_bhuvan" if T_raw > MIN_BHU else ""
        if T <= MIN_BHU:
            st_T = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0)
            st_ps = state_sheet_tot[st][crop]
            if st_T > MIN_BHU and st_ps > 0:
                T = st_T * (ps / st_ps)
                bhu_src = "state_bhuvan_prorated"
        rows.append(
            {
                "dist": dist,
                "ps": ps,
                "pd": pd,
                "T": T,
                "bhu_src": bhu_src,
                "area_based": area_based,
                "sv": sv,
            }
        )
    return rows, sv, area_based


def optimize_state_rcr(rv0, sv, drows, ps_state, pd_state, T_state):
    """
    Pick one state RCR that maximises district OR success.
    Candidates include: Assumptions RCR, state waterfall align (Bhuvan/DES),
    district Bhuvan-exact stars and ±10% band endpoints.
    """
    # State waterfall fallback (AND → OR → Bhuvan → DES)
    _, rv_water, _, _, _, path_w, _, _ = waterfall(
        rv0, sv, ps_state, pd_state, T_state, allow_rcr_adjust=True
    )
    cands = set()
    for rv in (rv0, rv_water):
        if isinstance(rv, (int, float)) and rv > 0:
            cands.add(float(rv))
    if T_state > MIN_BHU and ps_state > 0 and sv > 0:
        cands.add(float(T_state / (ps_state * sv)))

    stars = []
    for d in drows:
        if d["T"] and d["T"] > MIN_BHU and d["ps"] > 0 and sv > 0:
            star = float(d["T"] / (d["ps"] * sv))
            stars.append(star)
            cands.add(star)
            cands.add(star * (1.0 - TOL_B / 100.0))
            cands.add(star * (1.0 + TOL_B / 100.0))
    if stars:
        cands.add(float(median(stars)))
        ss = sorted(set(stars))
        for i in range(len(ss) - 1):
            cands.add(0.5 * (ss[i] + ss[i + 1]))

    def counts(rv):
        or_n = and_n = bhu_n = 0
        for d in drows:
            m = metrics(rv, sv, d["ps"], d["pd"], d["T"])
            if m["b_ok"]:
                bhu_n += 1
            if m["b_ok"] or m["d_ok"]:
                or_n += 1
            if m["b_ok"] and m["d_ok"]:
                and_n += 1
        return or_n, and_n, bhu_n

    if not cands:
        return float(rv0), path_w, "no candidates — keep Assumptions", counts(rv0)

    med_star = float(median(stars)) if stars else float(rv0)

    def key(rv):
        or_n, and_n, bhu_n = counts(rv)
        return (
            or_n,
            and_n,
            bhu_n,
            -abs(rv - med_star),
            -abs(rv - float(rv0)),
        )

    best = max(cands, key=key)
    or_n, and_n, bhu_n = counts(best)
    note = (
        f"optimized for districts: OR {or_n}/{len(drows)}, "
        f"AND {and_n}, Bhuvan±10% {bhu_n}"
    )
    return best, "State RCR optimized for district OR", note, (or_n, and_n, bhu_n)


# --- STATE RCR ONLY, optimized for district match ---
# Choose one state RCR maximising district AND→OR; apply to all districts.
state_rcr_final = {}
state_rcr_meta = {}
state_rows = []
dist_eval = []

for crop in BHUVAN_CROPS:
    for st in state_names:
        if st not in states_in_sheet:
            continue
        rv0 = rcr[crop].get(st)
        if not isinstance(rv0, (int, float)):
            continue
        drows, sv, area_based = district_inputs(st, crop)
        ps_state = (
            sheet_area.get((st, crop), 0.0) if area_based else sheet_prod.get((st, crop), 0.0)
        )
        pd_state = (
            des_area.get((st, crop), 0.0) if area_based else des_prod.get((st, crop), 0.0)
        )
        T_state = float(bhu_state.get(st, {}).get(crop, 0.0) or 0.0)

        chosen, path_opt, note, dist_counts = optimize_state_rcr(
            rv0, sv, drows, ps_state, pd_state, T_state
        )
        adj = "YES" if abs(float(chosen) - float(rv0)) > 1e-12 else "NO"

        # State row evaluated with optimized RCR (AND/OR; no further align)
        st_row = build(
            "State",
            st,
            "",
            crop,
            chosen,
            sv,
            ps_state,
            pd_state,
            T_state,
            area_based,
            "state_total",
            "State RCR optimized for districts",
            allow_rcr_adjust=False,
        )
        if not st_row:
            continue
        st_row["RCR original"] = round(rv0, 6)
        st_row["RCR final"] = round(float(chosen), 6)
        st_row["RCR adjusted"] = adj
        st_row["Path"] = path_opt if adj == "YES" else st_row["Path"]
        st_row["Result"] = (st_row["Result"] or "") + f" | {note}"
        state_rcr_final[(st, crop)] = chosen
        state_rcr_meta[(st, crop)] = {
            "original": rv0,
            "final": chosen,
            "adjusted": adj,
            "path": path_opt,
            "sf": sv,
            "note": note,
            "dist_counts": dist_counts,
        }
        state_rows.append(st_row)

        for d in drows:
            d_row = build(
                "District",
                st,
                d["dist"],
                crop,
                chosen,
                sv,
                d["ps"],
                d["pd"],
                d["T"],
                area_based,
                d["bhu_src"],
                "State RCR optimized (shared)",
                allow_rcr_adjust=False,
            )
            if d_row:
                d_row["RCR original"] = round(rv0, 6)
                d_row["RCR final"] = round(float(chosen), 6)
                d_row["RCR adjusted"] = adj
                dist_eval.append(d_row)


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
print("Paths:", Counter(r["Path"] for r in state_rows + dist_eval))

thin = Border(
    left=Side(style="thin", color="BDBDBD"),
    right=Side(style="thin", color="BDBDBD"),
    top=Side(style="thin", color="BDBDBD"),
    bottom=Side(style="thin", color="BDBDBD"),
)
HDR = PatternFill("solid", "FF1565C0")
HDR2 = PatternFill("solid", "FF2E7D32")
HDR3 = PatternFill("solid", "FF6A1B9A")
PASS_F = PatternFill("solid", "FFC8E6C9")
FAIL_F = PatternFill("solid", "FFFFCDD2")
SKIP_F = PatternFill("solid", "FFEEEEEE")
SHEET_F = PatternFill("solid", "FFE3F2FD")
DES_F = PatternFill("solid", "FFFFF3E0")
BHU_F = PatternFill("solid", "FFE8F5E9")
DIFF_F = PatternFill("solid", "FFFFF8E1")
ADJ_F = PatternFill("solid", "FFFFE0B2")
TITLE = Font(bold=True, size=14, color="FF0D47A1")
HDRF = Font(bold=True, color="FFFFFF", size=10)


def write_data_sheet(wb, name, rows, title, fill=HDR):
    ws = wb.create_sheet(name)
    ws["A1"] = title
    ws["A1"].font = TITLE
    ws.merge_cells("A1:H1")
    ok, fail, na, n, pct = rate(rows)
    ws["A2"] = (
        f"SUCCESS {ok}/{n} = {pct:.2f}% | FAIL {fail} | N/A {na} | "
        "State RCR only — optimized for district OR (AND → OR)"
    )
    if not rows:
        ws["A4"] = "No rows"
        return ws
    headers = list(rows[0].keys())
    for i, h in enumerate(headers, 1):
        cell = ws.cell(4, i, h)
        cell.font = HDRF
        cell.fill = fill
        cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
        cell.border = thin
    ws.row_dimensions[4].height = 36
    for ri, row in enumerate(rows, 5):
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
            elif h in ("RCR final", "RCR original") and row.get("RCR adjusted") == "YES":
                cell.fill = ADJ_F
            if h in ("Result", "Success", "Matched condition", "Path", "RCR adjusted"):
                cell.fill = (
                    PASS_F
                    if row["Success"] is True
                    else (FAIL_F if row["Success"] is False else SKIP_F)
                )
    for i, h in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(11, min(30, len(str(h)) + 1))
    ws.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{4 + len(rows)}"
    ws.freeze_panes = "E5"
    return ws


# --- Primary deliverable: 3 sheets only ---
wb3 = Workbook()
# remove default; write_data_sheet creates sheets
default = wb3.active
wb3.remove(default)

write_data_sheet(
    wb3,
    "State",
    state_rows,
    "STATE — RCR optimized for district OR match (one RCR per state×crop)",
    HDR,
)
write_data_sheet(
    wb3,
    "District",
    dist_eval,
    "DISTRICT — shared optimized state RCR (AND → OR)",
    HDR3,
)

# RCR Values sheet: STATE-WISE ONLY
rcr_rows = []
for r in state_rows:
    rcr_rows.append(
        {
            "State": r["State"],
            "Crop": r["Crop"],
            "Base kind": r["Base kind"],
            "SF": r["SF"],
            "RCR original (Assumptions)": r["RCR original"],
            "RCR final (state)": r["RCR final"],
            "RCR adjusted": r["RCR adjusted"],
            "Path": r["Path"],
            "Sheet base": r["Sheet base"],
            "DES base": r["DES base"],
            "Bhuvan surplus (t)": r["Bhuvan surplus (t)"],
            "Sheet residue (t)": r["Sheet residue (t)"],
            "Diff % Sheet vs Bhuvan": r["Diff % Sheet vs Bhuvan"],
            "Diff % Sheet vs DES": r["Diff % Sheet vs DES"],
            "Result": r["Result"],
            "Success": r["Success"],
        }
    )
write_data_sheet(
    wb3,
    "RCR Values",
    rcr_rows,
    "STATE-WISE RCR — optimized to maximise district OR success",
    HDR2,
)

ws_state = wb3["State"]
ws_state["A3"] = (
    "State RCR only. Chosen to maximise district OR (then AND, then Bhuvan±10%). "
    "Candidates: Assumptions, state Bhuvan/DES align, district Bhuvan stars/bands."
)
wb3["District"]["A3"] = (
    "Same optimized state RCR on every district. Missing Bhuvan → state surplus pro-rated. "
    "No district-wise RCR."
)
wb3["RCR Values"]["A3"] = (
    "One RCR per State×Crop (district-optimized). Paste RCR final into Assumptions."
)

# Also write updated Assumptions into a copy of the Location Analysis workbook
wb_assump = load_workbook(DEST)
ws_a_out = wb_assump["Assumptions"]
updated_n = 0
for crop in BHUVAN_CROPS:
    cm = crop_row[crop]
    for c0, st in states:
        key = (st, crop)
        if key not in state_rcr_final:
            continue
        new_rv = state_rcr_final[key]
        if new_rv is None:
            continue
        ws_a_out.cell(cm["row"], c0).value = float(new_rv)
        updated_n += 1
assump_out = ROOT / "data" / "Location_Analysis_State_RCR_updated.xlsx"
wb_assump.save(assump_out)
shutil.copy(assump_out, ART / "Location_Analysis_State_RCR_updated.xlsx")

out3 = ROOT / "data" / "Triangulation_State_District_RCR.xlsx"
wb3.save(out3)
shutil.copy(out3, ART / "Triangulation_State_District_RCR.xlsx")

# Keep Final_Triangulation + Differences as copies of the same 3-sheet book for continuity
for name in (
    "Final_Triangulation_Test_MH_GJ.xlsx",
    "Data_Triangulation_Differences.xlsx",
):
    dest = ROOT / "data" / name
    shutil.copy(out3, dest)
    shutil.copy(out3, ART / name)

metrics_path = ROOT / "data" / "calibration" / "final_test_metrics.csv"
metrics_path.parent.mkdir(parents=True, exist_ok=True)
with metrics_path.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["scope", "successful", "failed", "na", "scored", "pct", "rule"])
    w.writerow(
        [
            "mh_gj_all",
            m_ok,
            m_fail,
            m_na,
            m_n,
            round(m_pct, 2),
            "state_RCR_only_AND_OR_adjust",
        ]
    )
    w.writerow(
        ["all", a_ok, a_fail, a_na, a_n, round(a_pct, 2), "state_RCR_only_AND_OR_adjust"]
    )

path_counts = Counter(r["Path"] for r in state_rows + dist_eval)
state_adj = sum(1 for r in state_rows if r["RCR adjusted"] == "YES")
print(
    json.dumps(
        {
            "mh_gj": f"{m_ok}/{m_n}",
            "mh_gj_pct": round(m_pct, 2),
            "all": f"{a_ok}/{a_n}",
            "all_pct": round(a_pct, 2),
            "state": f"{s_ok}/{s_n}",
            "district": f"{d_ok}/{d_n}",
            "fail": a_fail,
            "state_rcr_adjusted": state_adj,
            "state_paths": dict(Counter(r["Path"] for r in state_rows)),
            "paths": dict(path_counts),
            "out": str(out3),
            "assump_out": str(assump_out),
            "assumptions_cells_updated": updated_n,
        },
        indent=2,
    )
)
