# Step-by-step RCR calibration

## Step 1 — DES Agri production/area
- Source: `data/des_agri/crop-wise-area-production-yield.csv`
- Year: **2022-2023**
- Aggregate: prefer `Total` season; else sum seasons
- Output: `calibration/step1_des_state_crop.csv`

## Step 2 — Bhuvan JAIVOORJA surplus
- Source: district AOI queries → `bhuvan/bhuvan_jaivoorja_district_residue.csv`
- Sum districts → state surplus (t) for Rice, Wheat, Cotton, Sugarcane
- Coverage diagnostic vs typical DES×(RCR×SF): `calibration/step2_bhuvan_coverage.csv`

## Step 3 — Taluka sums vs DES
- Excel `Agro-Residue` taluka production summed by state×crop
- Compared to DES state totals: `calibration/step3_taluka_vs_des.csv`
- Finding: MH rice/sugarcane align (~±5%); cotton and many GJ crops diverge.
- **Calibration uses DES as production/area base** (authoritative).

## Step 4 — RCR rules (numbers from both sources)

For each state × {Rice, Wheat, Cotton, Sugarcane}:

1. `E(RCR) = DES_base × SF × RCR`  
   - Cotton: `DES_area_ha × SF × RCR`  
   - Others: `DES_production_t × SF × RCR`
2. Bhuvan band: `[0.9·T, 1.1·T]` where `T` = Bhuvan state surplus (t)
3. Plausible RCR band:
   - Rice/Wheat: 0.8–2.5 t/t
   - Sugarcane: **0.20–0.45** t/t (rejects ~0.14)
   - Cotton: 1.0–12.0 t/ha
4. Plausible residue band: `E` using that RCR band
5. **Intersection** = Bhuvan±10% ∩ plausible residue band
   - If current `E` already inside → **keep RCR**
   - If intersection non-empty → set RCR so `E` hits point in intersection closest to `T`
   - If intersection **empty** → **keep workbook RCR** (DES/plausible priority; do not force Bhuvan undercount)

Non-Bhuvan crops: keep existing RCR; fill missing from state median; "No factor" → 0.

### Counts
- calibrated_intersection: **18**
- keep_already_in_intersection: **7**
- conflict_keep_des_priority: **36**
- bhuvan_missing_keep: **43**

## Step 5 — Outputs
- `data/rcr_all_crops_all_states.xlsx` (RCR + Calibration_Audit)
- `data/rcr_all_crops_all_states.csv`
- `data/rcr_all_crops_all_states_long.csv`
- `calibration/step4_rcr_audit.csv`
