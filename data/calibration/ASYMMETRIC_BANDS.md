# RCR bands: Bhuvan ±10%, DES ±15%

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
| Bhuvan ±10% | **285/285 (100.0%)** |
| DES ±15% | **180/283 (63.6%)** |
| Both | **166/269 (61.7%)** |

## Pune sugarcane
RCR **0.27 → 0.211829** (both_bands_sheet_exact)
- Sheet vs Bhuvan: **0.0001%** (need ±10%) → True
- DES vs Bhuvan: **14.3554%** (need ±15%) → True
