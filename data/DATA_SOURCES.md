# Data sources prepared for RCR triangulation

## A) DES Agri — district APY (pan-India, all crops)

Official portal: https://data.desagri.gov.in/website/crops-apy-report-web

Open compiled dump used here (DES-sourced via India Data Portal), because the live DES host presents a TLS intermediate-certificate problem in this environment. Content matches DES district APY structure (state, district, crop, season, area, production, yield).

| File | Description |
|------|-------------|
| `des_agri/crop-wise-area-production-yield.csv` | Full historical district APY, **1997-98 → 2022-23**, 455,359 rows, 34 states/UTs, 737 districts, 115 crop names |
| `des_agri/des_apy_latest_year_district.csv` | Latest DES crop-wise year slice: **2022-23** (21,849 rows, 56 crops with data that year) |
| `des_agri/cropwise-area-production-yield-upag.csv` | UPAG district APY through **2024-25** |
| `des_agri/upag_apy_latest_year_district.csv` | UPAG latest-year slice: **2024-25** (13,872 rows) |

## B) Bhuvan JAIVOORJA — residue API

Portal: https://bhuvan-app1.nrsc.gov.in/bioenergy/

**API (verified):** `POST https://bhuvan-app1.nrsc.gov.in/bioenergy/analysis/getBioPotential.php`

Form fields:
- `bio_layers` — comma-separated mapcache layer names
- `poi_geom` — WKT `POINT(lon lat)`
- `aoi_geom` — WKT `POLYGON((...))` fetch area

Surplus / gross biomass layers available for: **kharif rice, rabi rice, wheat, cotton, sugarcane** (units: kilo tons over fetch area; bioenergy in GJ).

| File / script | Description |
|---------------|-------------|
| `scripts/fetch_bhuvan_district_residue.py` | Pan-India district AOI querier |
| `bhuvan/india_districts.geojson` | District polygons used as AOIs |
| `bhuvan/bhuvan_jaivoorja_district_residue.csv` | District-wise API results (gross / surplus / bioenergy), **594 districts** |
| `bhuvan/bhuvan_jaivoorja_district_residue.jsonl` | Same results, line-delimited JSON |

Pan-India surplus biomass totals from district AOI queries (kilo tons): kharif rice ~29.2k, rabi rice ~2.3k, wheat ~20.2k, cotton ~21.9k, sugarcane ~25.2k.

## Intended triangulation (next step after Excel upload)

For each state/crop, adjust RCR so estimated residue from production × RCR × surplus fraction lies within **±10%** of:
1. Bhuvan JAIVOORJA residue (district AOI / summed districts)
2. DES Agri district production-based check (taluka sum ↔ district ↔ Bhuvan)
