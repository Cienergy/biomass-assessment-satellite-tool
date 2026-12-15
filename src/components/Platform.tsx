"use client";

import dynamic from "next/dynamic";
import { useMemo, useState, useTransition } from "react";
import { plainMoisture, plainVigor } from "@/lib/biomass";
import { STATIC_EXPORT, withBase } from "@/lib/site";
import type { AssessmentResult, AssessRequestBody } from "@/lib/types";
import { CropPanel } from "./CropPanel";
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
  radiusKm: "10",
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

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    startTransition(async () => {
      try {
        const payload: AssessRequestBody =
          mode === "coords"
            ? { mode, lat, lon, radiusKm }
            : mode === "pin"
              ? { mode, pin, radiusKm }
              : { mode, place, radiusKm };

        let data: AssessmentResult;
        if (STATIC_EXPORT) {
          // GitHub Pages has no Node API routes — run the same assess lib in-browser.
          const { runAssessment } = await import("@/lib/assess");
          data = await runAssessment(payload);
        } else {
          const res = await fetch(withBase("/api/assess"), {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify(payload),
          });
          const json = await res.json();
          if (!res.ok) {
            throw new Error(json.error || "Could not load field data");
          }
          data = json as AssessmentResult;
        }
        setResult(data);
        requestAnimationFrame(() => {
          document.getElementById("map-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
      } catch (err) {
        setResult(null);
        setError(err instanceof Error ? err.message : "Could not load field data");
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
            <span>Cienergy · farm from space</span>
            Canopy
          </h1>
          <p className="lede">
            Check how green and moist a farm area looks from satellite photos — pick a postal code, place, or map
            point, then set how far around it to look (0–300 km).
          </p>

          <form className="panel" onSubmit={onSubmit}>
            <div className="mode-tabs" role="tablist" aria-label="How to find the place">
              {(
                [
                  ["pin", "Postal code"],
                  ["coords", "Map point"],
                  ["place", "Town / village"],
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

            <div className={`form-grid form-grid--${mode}`}>
              {mode === "coords" && (
                <>
                  <div className="field">
                    <label htmlFor="lat">Latitude (°)</label>
                    <input
                      id="lat"
                      inputMode="decimal"
                      value={lat}
                      onChange={(e) => setLat(e.target.value)}
                      required
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="lon">Longitude (°)</label>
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
                <div className="field field-grow">
                  <label htmlFor="pin">Postal code (PIN)</label>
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
                <div className="field field-grow">
                  <label htmlFor="place">Town or village</label>
                  <input
                    id="place"
                    value={place}
                    onChange={(e) => setPlace(e.target.value)}
                    placeholder="Wardha, Maharashtra"
                    required
                  />
                </div>
              )}
              <div className="field field-radius">
                <label htmlFor="radius">Radius (km)</label>
                <input
                  id="radius"
                  inputMode="decimal"
                  min={0}
                  max={300}
                  step={1}
                  value={radiusKm}
                  onChange={(e) => setRadiusKm(e.target.value)}
                  required
                />
              </div>
              <div className="actions">
                <span className="field-label-slot" aria-hidden="true">
                  Go
                </span>
                <button type="submit" disabled={pending}>
                  {pending ? "Checking…" : "Get field data"}
                </button>
              </div>
            </div>
            <p className="hint">
              We pull plant and moisture signals from free satellite photos, plus recent weather. After you run a
              check, a satellite map of your circle appears below.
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

        {result && (
          <>
            {result.dataSource.sampleNotice && (
              <div className="notice" role="status">
                {result.dataSource.sampleNotice}
              </div>
            )}

            <section id="map-section" className="map-section">
              <div className="section-head">
                <div>
                  <h2>Satellite map</h2>
                  <p>{result.location.label} — switch Satellite, Road, or Vegetation view.</p>
                </div>
                <div className="meta">
                  <div>
                    {result.location.lat.toFixed(4)}°, {result.location.lon.toFixed(4)}°
                  </div>
                  <div>
                    {result.location.radiusKm} km around · {result.location.areaHa.toLocaleString()} ha
                  </div>
                </div>
              </div>

              <AoiMap
                lat={result.location.lat}
                lon={result.location.lon}
                radiusKm={result.location.radiusKm}
                label={result.location.label}
                vigor={plainVigor(result.biomass.vigor)}
                moistureStress={plainMoisture(result.biomass.moistureStress)}
              />
            </section>

            <CropPanel crops={result.crops} />

            <div className="section-head">
              <div>
                <h2>Field snapshot</h2>
                <p>Simple plant and moisture numbers for this circle.</p>
              </div>
              <div className="meta">
                <div>
                  Plants from{" "}
                  {result.dataSource.vegetation === "planetary-computer"
                    ? "live satellite"
                    : result.dataSource.vegetation === "agromonitoring"
                      ? "live satellite"
                      : "sample season"}{" "}
                  · weather from {result.dataSource.weather === "open-meteo" ? "live forecast" : "sample"}
                </div>
              </div>
            </div>

            <div className="metrics metrics-row">
              <div className="metric">
                <div className="k">Plant cover (index)</div>
                <div className="v">{result.latest?.ndvi.toFixed(2) ?? "—"}</div>
                <div className="s">
                  How green the land looks · avg {result.biomass.meanNdvi.toFixed(2)} (0–1)
                </div>
              </div>
              <div className="metric">
                <div className="k">Avg rainfall (mm/year)</div>
                <div className="v">{result.rainfallClimate.avgAnnualMm.toLocaleString()}</div>
                <div className="s">
                  AOI average · last 3 years ({result.rainfallClimate.startYear}–
                  {result.rainfallClimate.endYear})
                  {result.rainfallClimate.source === "sample" ? " · sample" : ""}
                </div>
              </div>
              <div className="metric">
                <div className="k">Moisture (index)</div>
                <div className="v">{result.latest?.ndwi.toFixed(2) ?? "—"}</div>
                <div className="s">
                  Water in plants · avg {result.biomass.meanNdwi.toFixed(2)} (index)
                </div>
              </div>
              <div className="metric">
                <div className="k">Crop mass (t/ha)</div>
                <div className="v">{result.biomass.agbTonnesPerHa}</div>
                <div className="s">
                  tonnes per hectare · ~{result.biomass.totalAgbTonnes.toLocaleString()} t total
                </div>
              </div>
            </div>

            <IndexChart points={result.indices} />

            <div className="biomass-card">
              <h3>Crop mass & growing readiness</h3>
              <p>
                Rough farm planning numbers from satellite greenness — helpful for biomass aggregation, not a lab
                weigh-in.
              </p>
              <div className="score-row">
                <div className="score" style={{ ["--score" as string]: result.biomass.cultivationScore }}>
                  <div>
                    {result.biomass.cultivationScore}
                    <small>Ready? (/100)</small>
                  </div>
                </div>
                <div className="bars">
                  <div className="bar">
                    <label>
                      <span>Ground covered by plants (%)</span>
                      <span>{(result.biomass.fvc * 100).toFixed(0)}%</span>
                    </label>
                    <div className="track">
                      <div className="fill" style={{ width: `${result.biomass.fvc * 100}%` }} />
                    </div>
                  </div>
                  <div className="bar">
                    <label>
                      <span>Leaf layer thickness (m²/m²)</span>
                      <span>{result.biomass.lai} m²/m²</span>
                    </label>
                    <div className="track">
                      <div className="fill" style={{ width: `${Math.min(100, (result.biomass.lai / 6) * 100)}%` }} />
                    </div>
                  </div>
                  <div className="bar">
                    <label>
                      <span>Peak plant cover (index)</span>
                      <span>{result.biomass.peakNdvi.toFixed(2)} index</span>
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
              <h3>Weather & soil wetness</h3>
              <p>Last seven days at the center of your circle.</p>
              <div className="weather-grid">
                {weatherSlice.map((day) => (
                  <div className="day" key={day.date}>
                    <div>{day.date.slice(5)}</div>
                    <strong>
                      {day.tempMaxC.toFixed(0)}°C / {day.tempMinC.toFixed(0)}°C
                    </strong>
                    <div>{day.precipMm.toFixed(1)} mm rain</div>
                    <div>
                      soil{" "}
                      {day.soilMoisture != null ? `${day.soilMoisture.toFixed(2)} m³/m³` : "—"}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </main>

      <footer className="footer">
        Canopy reads free satellite photos for plant cover and moisture, plus live weather. Built for Cienergy
        biomass planning.
      </footer>
    </>
  );
}
