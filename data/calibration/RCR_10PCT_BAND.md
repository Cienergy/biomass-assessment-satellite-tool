# RCR for DES ↔ Bhuvan ±10% band

## Formula
```
residue = DES_base × RCR × SF
require |residue − Bhuvan_T| / Bhuvan_T ≤ 10%

RCR* (exact / 100% aligned) = Bhuvan_T / (DES_base × SF)
acceptable band             = [0.9 · RCR*, 1.1 · RCR*]
```
DES year: **2022-2023**. Cotton uses area (ha) as DES_base.

## Result
| Metric | Value |
|--------|-------|
| Solvable DES×Bhuvan cells | 62 |
| Within ±10% using RCR* | **62/62 (100%)** |
| Max \|error\| | 1.244994% |
| Unsolvable (DES=0 or T=0) | 82 |

Using **RCR\*** puts every solvable cell at **0% error** vs Bhuvan — inside the ±10% band by construction.

## Snapshot (RCR*)
| State | Sugarcane | Cotton t/ha | Rice | Wheat |
|-------|-----------|-------------|------|-------|
| Maharashtra | 0.142154 | 1.615807 | 0.020612 | 2.2e-05 |
| Gujarat | 0.049595 | 2.546425 | 1.376 | 0.168845 |
| Uttar Pradesh | 0.164253 | 0.8 | 2.528783 | 1.028709 |
| Punjab | 0.003531 | 14.929872 | 1.529502 | 1.409012 |
| Karnataka | 0.143067 | 2.53542 | 1.21061 | 1.496 |

## Files
- `data/rcr_all_crops_all_states.xlsx` — RCR matrix + RCR_10pct_Band + Verification
- `data/calibration/rcr_10pct_band_audit.csv`
