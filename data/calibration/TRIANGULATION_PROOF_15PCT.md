# Triangulation proof (±15%) — updated RCR sheet

Workbook: `Location_Analysis_-_MH___GJ__1__51a7.xlsx`

## Method
For each state/district × Bhuvan crop (Rice, Wheat, Cotton, Sugarcane):
1. **Sheet residue** = sheet_base × RCR × SF (from updated Assumptions)
2. **DES residue** = DES_base × RCR × SF
3. **Bhuvan surplus** = JAIVOORJA API

Require every available pairwise error ≤ **15%**:
- |Sheet − Bhuvan| / Bhuvan
- |DES − Bhuvan| / Bhuvan
- |Sheet − DES| / DES

## Results
| Level | Pass ≤15% |
|-------|-----------|
| State | **54/62 (87.1%)** |
| District | **78/486 (16.0%)** |

### MH Sugarcane
| Item | Value |
|------|-------|
| RCR | 0.146587 |
| Sheet residue | 7,719,203 t |
| DES residue | 7,959,924 t |
| Bhuvan | 7,719,220 t |
| Sheet vs Bhuvan | -0.0% |
| DES vs Bhuvan | 3.12% |
| Sheet vs DES | -3.02% |
| Pass | **True** |

## Files
- `data/triangulation_proof_15pct.xlsx`
- `calibration/triangulation_state_15pct.csv`
- `calibration/triangulation_district_15pct.csv`
