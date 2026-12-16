# biomass-assessment-satellite-tool

Crop-residue RCR triangulation against DES Agri district APY and Bhuvan JAIVOORJA residue API.

## Prepared reference data

See [`data/DATA_SOURCES.md`](data/DATA_SOURCES.md).

- **DES Agri** pan-India district crop area/production/yield (all crops)
- **Bhuvan JAIVOORJA** district-wise gross/surplus biomass via `analysis/getBioPotential.php`

## Scripts

- `scripts/fetch_bhuvan_district_residue.py` — refresh Bhuvan district residue table
