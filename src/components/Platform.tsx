"use client";

import dynamic from "next/dynamic";
import { useMemo, useState, useTransition } from "react";
import type { AssessmentResult } from "@/lib/types";
import { IndexChart } from "./IndexChart";

const AoiMap = dynamic(() => import("./AoiMap").then((m) => m.AoiMap), {
  ssr: false,
  loading: () => <div className="map-shell map-loading">Loading satellite map…</div>,
});

type Mode = "coords" | "pin" | "place";

const DEFAULTS = {
  lat: "19.0760",
  lon: "72.8777",
  pin: "400001",
  place: "Nashik, Maharashtra",
  radiusKm: "1",
};

export function Platform() {
  const [mode, setMode] = useState<Mode>("pin");
  const [lat, setLat] = useState(DEFAULTS.lat);
  const [lon, setLon] = useState(DEFAULTS.lon);
  const [pin, setPin] = useState(DEFAULTS.pin);
  const [place, setPlace] = useState(DEFAULTS.place);
  const [radiusKm, setRadiusKm] = useState(DEFAULTS.radiusKm);
  const [result, setResult] = useState<AssessmentResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  const weatherSlice = useMemo(() => result?.weather.slice(-7) ?? [], [result]);

  const mapView = useMemo(() => {
    if (result) {
      return {
        lat: result.location.lat,
        lon: result.location.lon,
        radiusKm: result.location.radiusKm,
        label: result.location.label,
        vigor: result.biomass.vigor,
        moistureStress: result.biomass.moistureStress,
      };
    }
    const parsedLat = Number(lat);
    const parsedLon = Number(lon);
    const parsedRadius = Number(radiusKm);
    return {
      lat: Number.isFinite(parsedLat) ? parsedLat : 19.076,
      lon: Number.isFinite(parsedLon) ? parsedLon : 72.8777,
      radiusKm: Number.isFinite(parsedRadius) && parsedRadius > 0 ? parsedRadius : 1,
      label: mode === "pin" ? `PIN ${pin || "—"}` : mode === "place" ? place || "Place" : "Coordinates",
      vigor: "—",
      moistureStress: "—",
    };
  }, [result, lat, lon, radiusKm, mode, pin, place]);

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    startTransition(async () => {
      try {
        const payload =
          mode === "coords"
            ? { mode, lat, lon, radiusKm }
            : mode === "pin"
              ? { mode, pin, radiusKm }
              : { mode, place, radiusKm };

        const res = await fetch("/api/assess", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.error || "Assessment failed");
        }
        setResult(data as AssessmentResult);
        requestAnimationFrame(() => {
          document.getElementById("results")?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
      } catch (err) {
        setResult(null);
        setError(err instanceof Error ? err.message : "Assessment failed");
      }
    });
  }

  return (
    <>
      <header className="hero">
        <div className="hero-sky" aria-hidden />
        <div className="field-mosaic" aria-hidden />
        <div className="hero-content">
          <h1 className="brand">
            <span>Cienergy · satellite cultivation</span>
            Canopy
          </h1>
          <p className="lede">
            Read NDVI, EVI, NDWI, soil moisture, and crop-mass proxies for any Indian coordinate, PIN, or place —
            within the radius you set.
          </p>

          <form className="panel" onSubmit={onSubmit}>
            <div className="mode-tabs" role="tablist" aria-label="Location input">
              {(
                [
                  ["pin", "PIN code"],
                  ["coords", "Coordinates"],
                  ["place", "Place"],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={mode === id}
                  onClick={() => setMode(id)}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="form-grid">
              {mode === "coords" && (
                <>
                  <div className="field">
                    <label htmlFor="lat">Latitude</label>
                    <input
                      id="lat"
                      inputMode="decimal"
                      value={lat}
                      onChange={(e) => setLat(e.target.value)}
                      required
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="lon">Longitude</label>
                    <input
                      id="lon"
                      inputMode="decimal"
                      value={lon}
                      onChange={(e) => setLon(e.target.value)}
                      required
                    />
                  </div>
                </>
              )}
              {mode === "pin" && (
                <div className="field span-2">
                  <label htmlFor="pin">Indian PIN</label>
                  <input
                    id="pin"
                    inputMode="numeric"
                    pattern="\d{6}"
                    maxLength={6}
                    value={pin}
                    onChange={(e) => setPin(e.target.value)}
                    placeholder="560001"
                    required
                  />
                </div>
              )}
              {mode === "place" && (
                <div className="field span-2">
                  <label htmlFor="place">Place or village</label>
                  <input
                    id="place"
                    value={place}
                    onChange={(e) => setPlace(e.target.value)}
                    placeholder="Wardha, Maharashtra"
                    required
                  />
                </div>
              )}
              <div className="field">
                <label htmlFor="radius">Radius (km)</label>
                <input
                  id="radius"
                  inputMode="decimal"
                  min={0.1}
                  max={1.8}
                  step={0.1}
                  value={radiusKm}
                  onChange={(e) => setRadiusKm(e.target.value)}
                  required
                />
              </div>
              <div className="actions">
                <button type="submit" disabled={pending}>
                  {pending ? "Reading canopy…" : "Assess biomass"}
                </button>
              </div>
            </div>
            <p className="hint">
              Live Sentinel-2 vegetation via Microsoft Planetary Computer (no key). Weather / soil moisture via
              Open-Meteo. Agromonitoring is optional if you already have a key.
            </p>
          </form>
        </div>
      </header>

      <main className="page" id="results">
        {error && (
          <div className="notice error" role="alert">
            {error}
          </div>
        )}

        <div className="section-head">
          <div>
            <h2>Field view</h2>
            <p>
              {result
                ? result.location.label
                : "Satellite preview of your AOI — assess a PIN, place, or coordinate to refresh it."}
            </p>
          </div>
          {result && (
            <div className="meta">
              <div>
                {result.location.lat.toFixed(5)}, {result.location.lon.toFixed(5)}
              </div>
              <div>
                r = {result.location.radiusKm} km · {result.location.areaHa} ha
              </div>
              <div>
                veg · {result.dataSource.vegetation} · weather · {result.dataSource.weather}
              </div>
            </div>
          )}
        </div>

        <AoiMap
          lat={mapView.lat}
          lon={mapView.lon}
          radiusKm={mapView.radiusKm}
          label={mapView.label}
          vigor={mapView.vigor}
          moistureStress={mapView.moistureStress}
        />

        {result && (
          <>
            {result.dataSource.sampleNotice && (
              <div className="notice" role="status">
                {result.dataSource.sampleNotice}
              </div>
            )}

            <div className="section-head">
              <div>
                <h2>Field pulse</h2>
                <p>Vegetation indices and biomass for the AOI above.</p>
              </div>
            </div>

            <div className="metrics metrics-row">
              <div className="metric">
                <div className="k">Latest NDVI</div>
                <div className="v">{result.latest?.ndvi.toFixed(3) ?? "—"}</div>
                <div className="s">Green vigor · mean {result.biomass.meanNdvi}</div>
              </div>
              <div className="metric">
                <div className="k">Latest EVI</div>
                <div className="v">{result.latest?.evi.toFixed(3) ?? "—"}</div>
                <div className="s">Enhanced vegetation · mean {result.biomass.meanEvi}</div>
              </div>
              <div className="metric">
                <div className="k">Latest NDWI</div>
                <div className="v">{result.latest?.ndwi.toFixed(3) ?? "—"}</div>
                <div className="s">Canopy moisture · mean {result.biomass.meanNdwi}</div>
              </div>
              <div className="metric">
                <div className="k">AGB proxy</div>
                <div className="v">{result.biomass.agbTonnesPerHa}</div>
                <div className="s">t/ha · ~{result.biomass.totalAgbTonnes} t in AOI</div>
              </div>
            </div>

            <IndexChart points={result.indices} />

            <div className="biomass-card">
              <h3>Biomass & cultivation readiness</h3>
              <p>
                Empirical crop-mass proxies from fractional cover and LAI — useful for aggregation planning, not a
                lab assay.
              </p>
              <div className="score-row">
                <div className="score" style={{ ["--score" as string]: result.biomass.cultivationScore }}>
                  <div>
                    {result.biomass.cultivationScore}
                    <small>Score</small>
                  </div>
                </div>
                <div className="bars">
                  <div className="bar">
                    <label>
                      <span>Fractional cover</span>
                      <span>{(result.biomass.fvc * 100).toFixed(0)}%</span>
                    </label>
                    <div className="track">
                      <div className="fill" style={{ width: `${result.biomass.fvc * 100}%` }} />
                    </div>
                  </div>
                  <div className="bar">
                    <label>
                      <span>Leaf area index</span>
                      <span>{result.biomass.lai}</span>
                    </label>
                    <div className="track">
                      <div className="fill" style={{ width: `${Math.min(100, (result.biomass.lai / 6) * 100)}%` }} />
                    </div>
                  </div>
                  <div className="bar">
                    <label>
                      <span>Peak NDVI</span>
                      <span>{result.biomass.peakNdvi}</span>
                    </label>
                    <div className="track">
                      <div className="fill" style={{ width: `${Math.min(100, result.biomass.peakNdvi * 100)}%` }} />
                    </div>
                  </div>
                </div>
              </div>
              <ul className="notes">
                {result.biomass.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>

            <div className="weather-card">
              <h3>Weather & soil moisture</h3>
              <p>Last seven days around the AOI centroid (Open-Meteo).</p>
              <div className="weather-grid">
                {weatherSlice.map((day) => (
                  <div className="day" key={day.date}>
                    <div>{day.date.slice(5)}</div>
                    <strong>
                      {day.tempMaxC.toFixed(0)}°/{day.tempMinC.toFixed(0)}°
                    </strong>
                    <div>{day.precipMm.toFixed(1)} mm</div>
                    <div>
                      soil {day.soilMoisture != null ? day.soilMoisture.toFixed(2) : "—"}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </main>

      <footer className="footer">
        Canopy uses Microsoft Planetary Computer (Sentinel-2) for vegetation indices and Open-Meteo for weather / soil
        moisture. PIN and place lookup via OpenStreetMap Nominatim. Designed for Cienergy biomass aggregation
        workflows.
      </footer>
    </>
  );
}
