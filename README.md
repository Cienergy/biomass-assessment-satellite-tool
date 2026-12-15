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

Static UI on Pages + **hosted Next.js API** (Bhuvan Jaivoorja blocks browser CORS, so crop calls must hit a server).

1. Publish Canopy on Grok Build as **public** (so `/api/assess` is reachable without sign-in)
2. Put that origin in [`public/canopy-api.json`](public/canopy-api.json) as `{ "apiBase": "https://…" }`
3. Pages setting: **Deploy from a branch → `gh-pages` / (root)**

CI: `.github/workflows/github-pages.yml` builds `out/` (API routes removed for the static export) and publishes `gh-pages`.

Site: [https://cienergy.github.io/biomass-assessment-satellite-tool/](https://cienergy.github.io/biomass-assessment-satellite-tool/)

## Live satellite data

Primary path uses the public [Planetary Computer](https://planetarycomputer.microsoft.com/) STAC + statistics API over your AOI polygon. `AGROMONITORING_API_KEY` is optional and only used if Planetary Computer fails.

## API

`POST /api/assess`

```json
{ "mode": "pin", "pin": "400001", "radiusKm": 1 }
```

Also supports `"mode": "coords"` with `lat` / `lon`, or `"mode": "place"` with `place`.
