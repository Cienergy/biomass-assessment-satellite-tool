# Canopy — biomass assessment satellite tool

Single-page platform for farm- / polygon-level cultivation signals:

- **Location**: Indian PIN, place name, or lat/lon + radius (km)
- **Vegetation**: NDVI, EVI, NDWI from **Microsoft Planetary Computer** Sentinel-2 L2A (no API key). Optional Agromonitoring fallback if `AGROMONITORING_API_KEY` is set.
- **Weather**: temperature, rainfall, ET₀, soil moisture (Open-Meteo)
- **Biomass**: fractional cover, LAI, above-ground biomass proxy (t/ha and AOI total), cultivation score

## Develop

```bash
npm install
npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000).

## Live satellite data

Primary path uses the public [Planetary Computer](https://planetarycomputer.microsoft.com/) STAC + statistics API over your AOI polygon. `AGROMONITORING_API_KEY` is optional and only used if Planetary Computer fails.

## API

`POST /api/assess`

```json
{ "mode": "pin", "pin": "400001", "radiusKm": 1 }
```

Also supports `"mode": "coords"` with `lat` / `lon`, or `"mode": "place"` with `place`.
