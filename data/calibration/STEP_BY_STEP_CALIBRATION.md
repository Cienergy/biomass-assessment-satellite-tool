# Step-by-step RCR calibration (fresh Bhuvan refetch)

## Step 1 — DES Agri
- Year: **2022-2023**
- File: `calibration/step1_des_state_crop.csv`
- Base for E(RCR): production_t (area_ha for cotton)

## Step 2 — Bhuvan API re-fetch
- Endpoint: `POST https://bhuvan-app1.nrsc.gov.in/bioenergy/analysis/getBioPotential.php`
- District AOIs from `bhuvan/india_districts.geojson` (MultiPolygon = sum of significant parts)
- Raw: `bhuvan/bhuvan_jaivoorja_district_residue.csv` (594 districts)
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
- calibrated_intersection: 17
- keep_already_in_intersection: 6
- conflict_keep_des_priority: 39
- bhuvan_missing_keep: 42

## Step 5 — Outputs
- `data/rcr_all_crops_all_states.xlsx`
- `data/rcr_all_crops_all_states.csv`
- `calibration/step4_rcr_audit.csv`
