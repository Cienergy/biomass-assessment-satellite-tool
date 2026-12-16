# Dual ±10% band RCR calibration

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
| Sheet residue (old RCR 0.27) | 1,592,299 t |
| Bhuvan surplus | 1,249,240 t |
| Old sheet vs Bhuvan | **27.46%** (outside ±10%) |
| DES production | 16,859,990 t |
| RCR_sheet* / RCR_DES* | 0.211829 / 0.185237 |
| Dual band | [0.190646, 0.203761] |
| **RCR_new (district)** | **0.197203** (dual_band_midpoint) |
| New sheet vs Bhuvan | -6.9% |
| New DES-residue vs Bhuvan | 6.46% |
| Both within ±10%? | **True** |

## Results
- District both within ±10%: **144/269**
- State both within ±10%: **8/12**
- State all-available within ±10%: **57/68**

## Files
- `data/rcr_all_crops_all_states.xlsx` (Pune_Example, RCR, audits)
- `calibration/pune_worked_example.csv`
- `calibration/rcr_dual_band_state_audit.csv`
- `calibration/rcr_dual_band_district_audit.csv`
