import {
  createCirclePolygon,
  deletePolygon,
  fetchVegetationIndices,
  hasAgromonitoringKey,
} from "./agromonitoring";
import { estimateBiomass } from "./biomass";
import { circleAreaHa, circlePolygon, round } from "./geo";

function bboxSpanKm(ring: number[][]): number {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const [x, y] of ring) {
    minX = Math.min(minX, x);
    minY = Math.min(minY, y);
    maxX = Math.max(maxX, x);
    maxY = Math.max(maxY, y);
  }
  const midLat = (minY + maxY) / 2;
  const dLat = (maxY - minY) * 111.32;
  const dLon = (maxX - minX) * 111.32 * Math.cos((midLat * Math.PI) / 180);
  return Math.max(dLat, dLon);
}
import { fetchCropProduction } from "./crops";
import { geocodePin, geocodePlace } from "./geocode";
import {
  fetchAoiAvgRainfall3y,
  fetchWeather,
  synthesizeRainfallClimate,
} from "./openmeteo";
import { fetchPlanetaryIndices } from "./planetary";
import { buildSampleIndices } from "./sample";
import type {
  AssessRequestBody,
  AssessmentResult,
  RainfallClimate,
  ResolvedLocation,
  WeatherDay,
} from "./types";

const MAX_RADIUS_KM = 300;
const MIN_RADIUS_KM = 0;
/** Tiny buffer so a 0 km radius still has a drawable / sampleable footprint. */
const GEOMETRY_FLOOR_KM = 0.05;

export function geometryRadiusKm(radiusKm: number): number {
  return Math.max(radiusKm, GEOMETRY_FLOOR_KM);
}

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
    throw new Error(`How far around must be between ${MIN_RADIUS_KM} and ${MAX_RADIUS_KM} km`);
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

    // Optional: Agromonitoring for smaller fields only (free-tier area limits).
    const areaHaApprox = Math.PI * ((bboxSpanKm(ring) / 2) ** 2) * 100;
    if (hasAgromonitoringKey() && areaHaApprox <= 1000) {
      let polyId: string | null = null;
      try {
        polyId = await createCirclePolygon(`canopy-${Date.now()}`, ring);
        const indices = await fetchVegetationIndices(polyId);
        return {
          indices,
          vegetationSource: "agromonitoring",
          sampleNotice: `Primary satellite feed failed (${pcMsg}); switched to a backup satellite source.`,
        };
      } catch (agroError) {
        const agroMsg = agroError instanceof Error ? agroError.message : "backup failed";
        return {
          indices: buildSampleIndices(lat),
          vegetationSource: "sample",
          sampleNotice: `Live satellite photos could not be loaded (${pcMsg}; backup: ${agroMsg}). Showing a seasonal sample for now — weather stays live when available.`,
        };
      } finally {
        if (polyId) await deletePolygon(polyId);
      }
    }

    return {
      indices: buildSampleIndices(lat),
      vegetationSource: "sample",
      sampleNotice: `Live satellite photos could not be loaded (${pcMsg}). Showing a seasonal sample for now — weather stays live when available.`,
    };
  }
}

export async function runAssessment(body: AssessRequestBody): Promise<AssessmentResult> {
  const location = await resolveLocation(body);
  const ring = circlePolygon(location.lat, location.lon, geometryRadiusKm(location.radiusKm));

  let weather: WeatherDay[] = [];
  let weatherSource: AssessmentResult["dataSource"]["weather"] = "open-meteo";
  let rainfallClimate: RainfallClimate | null = null;

  const weatherTask = fetchWeather(location.lat, location.lon, location.radiusKm)
    .then((days) => {
      weather = days;
    })
    .catch(() => {
      weatherSource = "sample";
      weather = [];
    });

  const rainfallTask = fetchAoiAvgRainfall3y(location.lat, location.lon, location.radiusKm)
    .then((climate) => {
      rainfallClimate = climate;
    })
    .catch(() => {
      rainfallClimate = null;
    });

  const vegetationTask = loadVegetation(ring, location.lat);

  const [{ indices, vegetationSource, sampleNotice }] = await Promise.all([
    vegetationTask,
    weatherTask,
    rainfallTask,
  ]);

  if (!weather.length) {
    weather = synthesizeWeather(location.lat);
  }
  if (!rainfallClimate) {
    rainfallClimate = synthesizeRainfallClimate(location.lat);
  }

  const biomass = estimateBiomass(indices, location.areaHa, weather);
  const crops = await fetchCropProduction(
    location.lat,
    location.lon,
    location.label,
    location.areaHa,
    biomass.fvc,
    ring,
  );
  const latest = indices.length ? indices[indices.length - 1] : null;

  const notices = [sampleNotice, crops.notice].filter(Boolean).join(" ");

  return {
    location,
    dataSource: {
      vegetation: vegetationSource,
      weather: weatherSource,
      crops: crops.source,
      sampleNotice: notices || undefined,
    },
    indices,
    latest,
    weather,
    rainfallClimate,
    biomass,
    crops,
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
