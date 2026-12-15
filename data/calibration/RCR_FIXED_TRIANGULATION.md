# Fixed RCR — triangulation ≤15%

## Rule
1. If Bhuvan surplus is usable: set RCR so **sheet** and **DES** residues are within **±15% of Bhuvan** when their bands intersect.
2. If sheet & DES bases diverge too much for one RCR: use **DES-based** RCR (official APY).
3. If Bhuvan is noise/undercount (<5% of expected residue): **keep prior RCR** (avoids rice/wheat → ~0).

## Result
- Pass: **34/34 (100.0%)**
- Still fail: 0 (base mismatch too large for any RCR)

## MH Sugarcane
`0.146587 → 0.146587` · sheet-Bhuvan -0.0% · DES-Bhuvan 3.12% · sheet-DES -3.02% · **ok=True**

## Outputs
- `data/Location_Analysis_RCR_fixed.xlsx` — full workbook with Assumptions RCR overwritten
- `data/rcr_fixed_triangulation.xlsx` — RCR matrix + audit
- `data/rcr_all_crops_all_states.csv`
