# Residue from RCR + DES alignment

## Approach
1. Where Bhuvan surplus T > 0: **RCR = T / (DES_base x SF)** (no workbook-keep escape).
2. Residue: **residue = DES_base x RCR x SF** (cotton uses area).
3. DES alignment: compare Excel taluka production/area to DES 2022-2023 for MH/GJ/MP/UP.

## Alignment with DES
| Metric | Result |
|--------|--------|
| Pairs compared | 87 |
| Within +/-10% | **18/87 (20.7%)** |
| Within +/-20% | **29/87 (33.3%)** |

## Sugarcane note
MH sugarcane RCR is Bhuvan-derived (~0.14). Residue from DES then matches Bhuvan T by construction.
Taluka vs DES production alignment for sugarcane is a separate DES-consistency check.

## Files
- `data/rcr_all_crops_all_states.xlsx`
- `calibration/residue_from_des.csv`
- `calibration/alignment_taluka_vs_des.csv`
