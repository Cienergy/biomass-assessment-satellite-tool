# Canopy — biomass assessment satellite tool

Single-page platform for farm- / polygon-level cultivation signals:

- **Location**: Indian postal code (PIN), place name, or map point + radius **0–300 km**
- **Vegetation**: plant cover / vigor / moisture from **Microsoft Planetary Computer** Sentinel-2 (no API key). Optional Agromonitoring fallback if `AGROMONITORING_API_KEY` is set.
- **Weather**: temperature, rainfall, soil wetness (Open-Meteo)
- **Crop mass**: plant cover %, leaf layer (m²/m²), tonnes per hectare and circle total, growing-readiness score (/100)
- **Wheat / rice / sugarcane**: **Bhuvan Jaivoorja** AOI crop-residue biomass / bioenergy for the selected circle (`analysis/getBioPotential.php`). Falls back to UPAg/curated yield scaling if Bhuvan is unreachable.
- **Map section** (after check): satellite view with search circle (no layer toggles, no dots)
- **Greenness chart**: dated time series with X (date) and Y (index) axes
- **Units** shown on metrics, chart axes, weather (°C, mm, m³/m³), and crop tables

## Develop

```bash
npm install
npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000).

## GitHub Pages

Static export runs the assessment libraries in the browser (no Node API routes).

```bash
# locally (API routes are moved aside by CI; for a manual check:)
mv src/app/api /tmp/canopy-api && GITHUB_PAGES=true npm run build; mv /tmp/canopy-api src/app/api
```

CI workflow: `.github/workflows/github-pages.yml` builds `out/` and publishes the **`gh-pages`** branch.

**Required Pages setting** (this is why a 404 appears if left on “GitHub Actions”):

1. Open [Settings → Pages](https://github.com/Cienergy/biomass-assessment-satellite-tool/settings/pages)
2. **Build and deployment → Source:** Deploy from a branch
3. **Branch:** `gh-pages` / **Folder:** `/ (root)` → Save

Site: [https://cienergy.github.io/biomass-assessment-satellite-tool/](https://cienergy.github.io/biomass-assessment-satellite-tool/)

## Live satellite data

Primary path uses the public [Planetary Computer](https://planetarycomputer.microsoft.com/) STAC + statistics API over your AOI polygon. `AGROMONITORING_API_KEY` is optional and only used if Planetary Computer fails.

## API

`POST /api/assess`

```json
{ "mode": "pin", "pin": "400001", "radiusKm": 1 }
```

Also supports `"mode": "coords"` with `lat` / `lon`, or `"mode": "place"` with `place`.
