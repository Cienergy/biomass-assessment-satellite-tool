# Canopy — biomass assessment satellite tool

Single-page platform for farm- / polygon-level cultivation signals:

- **Location**: Indian PIN, place name, or lat/lon + radius (km)
- **Vegetation**: NDVI, EVI, NDWI (Agromonitoring / Sentinel-2 & Landsat when `AGROMONITORING_API_KEY` is set)
- **Weather**: temperature, rainfall, ET₀, soil moisture (Open-Meteo)
- **Biomass**: fractional cover, LAI, above-ground biomass proxy (t/ha and AOI total), cultivation score

## Develop

```bash
npm install
npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000).

## Live satellite data

Bind `AGROMONITORING_API_KEY` in [Apps → App Secrets](https://cursor.com/dashboard/apps/security/secrets) (from [Agromonitoring](https://agromonitoring.com/api/)). Without it, the app still runs with seasonal sample vegetation for the queried AOI and live Open-Meteo weather.

## API

`POST /api/assess`

```json
{ "mode": "pin", "pin": "400001", "radiusKm": 1 }
```

Also supports `"mode": "coords"` with `lat` / `lon`, or `"mode": "place"` with `place`.
