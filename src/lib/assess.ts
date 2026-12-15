import {
  createCirclePolygon,
  deletePolygon,
  fetchVegetationIndices,
  hasAgromonitoringKey,
} from "./agromonitoring";
import { estimateBiomass } from "./biomass";
import { circleAreaHa, circlePolygon, round } from "./geo";
import { geocodePin, geocodePlace } from "./geocode";
import { fetchWeather } from "./openmeteo";
import { fetchPlanetaryIndices } from "./planetary";
import { buildSampleIndices } from "./sample";
import type { AssessRequestBody, AssessmentResult, ResolvedLocation, WeatherDay } from "./types";

const MAX_RADIUS_KM = 1.8;
const MIN_RADIUS_KM = 0.1;

function parseNumber(value: number | string | undefined, label: string): number {
  if (value === undefined || value === "") {
    throw new Error(`${label} is required`);
  }
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n)) throw new Error(`${label} must be a number`);
  return n;
}

export async function resolveLocation(body: AssessRequestBody): Promise<ResolvedLocation> {
  const radiusKm = clampRadius(parseNumber(body.radiusKm ?? 1, "radiusKm"));
  const mode = body.mode ?? (body.pin ? "pin" : body.place ? "place" : "coords");

  if (mode === "coords") {
    const lat = parseNumber(body.lat, "lat");
    const lon = parseNumber(body.lon, "lon");
    if (lat < -90 || lat > 90) throw new Error("lat out of range");
    if (lon < -180 || lon > 180) throw new Error("lon out of range");
    return {
      lat: round(lat, 6),
      lon: round(lon, 6),
      label: `${lat.toFixed(5)}, ${lon.toFixed(5)}`,
      source: "coords",
      radiusKm,
      areaHa: round(circleAreaHa(radiusKm), 2),
    };
  }

  if (mode === "pin") {
    if (!body.pin?.trim()) throw new Error("pin is required");
    const hit = await geocodePin(body.pin);
    return {
      lat: round(hit.lat, 6),
      lon: round(hit.lon, 6),
      label: `${body.pin.trim()} · ${hit.label}`,
      source: "pin",
      radiusKm,
      areaHa: round(circleAreaHa(radiusKm), 2),
    };
  }

  if (!body.place?.trim()) throw new Error("place is required");
  const hit = await geocodePlace(body.place);
  return {
    lat: round(hit.lat, 6),
    lon: round(hit.lon, 6),
    label: hit.label,
    source: "place",
    radiusKm,
    areaHa: round(circleAreaHa(radiusKm), 2),
  };
}

function clampRadius(radiusKm: number): number {
  if (radiusKm < MIN_RADIUS_KM || radiusKm > MAX_RADIUS_KM) {
    throw new Error(`radiusKm must be between ${MIN_RADIUS_KM} and ${MAX_RADIUS_KM}`);
  }
  return round(radiusKm, 3);
}

async function loadVegetation(
  ring: number[][],
  lat: number,
): Promise<{
  indices: AssessmentResult["indices"];
  vegetationSource: AssessmentResult["dataSource"]["vegetation"];
  sampleNotice?: string;
}> {
  // Primary: Microsoft Planetary Computer Sentinel-2 (no API key).
  try {
    const indices = await fetchPlanetaryIndices(ring);
    return { indices, vegetationSource: "planetary-computer" };
  } catch (pcError) {
    const pcMsg = pcError instanceof Error ? pcError.message : "Planetary Computer unavailable";

    // Optional: Agromonitoring if a key is bound (site/API may be flaky).
    if (hasAgromonitoringKey()) {
      let polyId: string | null = null;
      try {
        polyId = await createCirclePolygon(`canopy-${Date.now()}`, ring);
        const indices = await fetchVegetationIndices(polyId);
        return {
          indices,
          vegetationSource: "agromonitoring",
          sampleNotice: `Planetary Computer failed (${pcMsg}); using Agromonitoring instead.`,
        };
      } catch (agroError) {
        const agroMsg = agroError instanceof Error ? agroError.message : "Agromonitoring failed";
        return {
          indices: buildSampleIndices(lat),
          vegetationSource: "sample",
          sampleNotice: `Live satellite pulls failed (PC: ${pcMsg}; Agromonitoring: ${agroMsg}). Showing seasonal sample indices; weather remains live when available.`,
        };
      } finally {
        if (polyId) await deletePolygon(polyId);
      }
    }

    return {
      indices: buildSampleIndices(lat),
      vegetationSource: "sample",
      sampleNotice: `Live Sentinel-2 via Planetary Computer failed (${pcMsg}). Showing seasonal sample indices; weather remains live when available.`,
    };
  }
}

export async function runAssessment(body: AssessRequestBody): Promise<AssessmentResult> {
  const location = await resolveLocation(body);
  const ring = circlePolygon(location.lat, location.lon, location.radiusKm);

  let weather: WeatherDay[] = [];
  let weatherSource: AssessmentResult["dataSource"]["weather"] = "open-meteo";
  try {
    weather = await fetchWeather(location.lat, location.lon);
  } catch {
    weatherSource = "sample";
    weather = [];
  }

  const { indices, vegetationSource, sampleNotice } = await loadVegetation(ring, location.lat);

  if (!weather.length) {
    weather = synthesizeWeather(location.lat);
  }

  const biomass = estimateBiomass(indices, location.areaHa, weather);
  const latest = indices.length ? indices[indices.length - 1] : null;

  return {
    location,
    dataSource: {
      vegetation: vegetationSource,
      weather: weatherSource,
      sampleNotice,
    },
    indices,
    latest,
    weather,
    biomass,
    polygon: {
      type: "Polygon",
      coordinates: [ring],
    },
    fetchedAt: new Date().toISOString(),
  };
}

function synthesizeWeather(lat: number) {
  const out = [];
  const now = new Date();
  for (let i = 30; i >= 0; i -= 1) {
    const d = new Date(now);
    d.setUTCDate(d.getUTCDate() - i);
    const warm = lat < 24 ? 34 : 30;
    out.push({
      date: d.toISOString().slice(0, 10),
      tempMaxC: warm - (i % 5),
      tempMinC: warm - 12,
      precipMm: i % 6 === 0 ? 8 : 0.2,
      et0Mm: 4.2,
      humidity: 62,
      soilMoisture: 0.22,
    });
  }
  return out;
}
