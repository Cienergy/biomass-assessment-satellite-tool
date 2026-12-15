import { round, sampleAoiPoints } from "./geo";
import type { RainfallClimate, WeatherDay } from "./types";

type OpenMeteoDaily = {
  time: string[];
  temperature_2m_max?: number[];
  temperature_2m_min?: number[];
  precipitation_sum?: number[];
  et0_fao_evapotranspiration?: number[];
  relative_humidity_2m_mean?: number[];
};

type OpenMeteoHourly = {
  time: string[];
  soil_moisture_0_to_7cm?: number[];
};

type OpenMeteoResponse = {
  daily?: OpenMeteoDaily;
  hourly?: OpenMeteoHourly;
};

function averageSoilByDay(
  times: string[],
  values: number[],
): Map<string, number> {
  const buckets = new Map<string, number[]>();
  for (let i = 0; i < times.length; i += 1) {
    const day = times[i].slice(0, 10);
    const v = values[i];
    if (!Number.isFinite(v)) continue;
    const list = buckets.get(day) ?? [];
    list.push(v);
    buckets.set(day, list);
  }
  const out = new Map<string, number>();
  for (const [day, list] of buckets) {
    out.set(day, list.reduce((a, b) => a + b, 0) / list.length);
  }
  return out;
}

function mean(values: number[]): number {
  if (!values.length) return 0;
  return values.reduce((a, b) => a + b, 0) / values.length;
}

function parseResponses(payload: unknown): OpenMeteoResponse[] {
  if (Array.isArray(payload)) return payload as OpenMeteoResponse[];
  if (payload && typeof payload === "object") return [payload as OpenMeteoResponse];
  return [];
}

/**
 * Fetch weather averaged across sample points inside the AOI circle.
 * Precipitation (and other daily fields) are spatial means so rainfall
 * reflects the circle, not only the center point.
 */
export async function fetchWeather(
  lat: number,
  lon: number,
  radiusKm = 0,
): Promise<WeatherDay[]> {
  const points = sampleAoiPoints(lat, lon, Math.max(0, radiusKm));
  // Cap Open-Meteo batch size; for tiny AOIs this is just the center.
  const sample = points.slice(0, 9);

  const url = new URL("https://api.open-meteo.com/v1/forecast");
  url.searchParams.set("latitude", sample.map((p) => p.lat).join(","));
  url.searchParams.set("longitude", sample.map((p) => p.lon).join(","));
  url.searchParams.set("timezone", "Asia/Kolkata");
  url.searchParams.set(
    "daily",
    [
      "temperature_2m_max",
      "temperature_2m_min",
      "precipitation_sum",
      "et0_fao_evapotranspiration",
      "relative_humidity_2m_mean",
    ].join(","),
  );
  url.searchParams.set("hourly", "soil_moisture_0_to_7cm");
  url.searchParams.set("past_days", "30");
  url.searchParams.set("forecast_days", "1");

  const res = await fetch(url.toString(), { next: { revalidate: 0 } });
  if (!res.ok) {
    throw new Error(`Open-Meteo weather failed (${res.status})`);
  }

  const responses = parseResponses(await res.json());
  if (!responses.length || !responses[0].daily?.time?.length) {
    throw new Error("Open-Meteo weather returned no daily data");
  }

  const days = responses[0].daily!.time;
  const soilMaps = responses.map((r) =>
    averageSoilByDay(r.hourly?.time ?? [], r.hourly?.soil_moisture_0_to_7cm ?? []),
  );

  return days.map((date, i) => {
    const precip = mean(
      responses.map((r) => r.daily?.precipitation_sum?.[i]).filter((v): v is number => Number.isFinite(v)),
    );
    const tempMax = mean(
      responses.map((r) => r.daily?.temperature_2m_max?.[i]).filter((v): v is number => Number.isFinite(v)),
    );
    const tempMin = mean(
      responses.map((r) => r.daily?.temperature_2m_min?.[i]).filter((v): v is number => Number.isFinite(v)),
    );
    const et0 = mean(
      responses
        .map((r) => r.daily?.et0_fao_evapotranspiration?.[i])
        .filter((v): v is number => Number.isFinite(v)),
    );
    const humidityVals = responses
      .map((r) => r.daily?.relative_humidity_2m_mean?.[i])
      .filter((v): v is number => Number.isFinite(v));
    const soilVals = soilMaps
      .map((m) => m.get(date))
      .filter((v): v is number => v != null && Number.isFinite(v));

    return {
      date,
      tempMaxC: round(tempMax, 1),
      tempMinC: round(tempMin, 1),
      precipMm: round(precip, 1),
      et0Mm: round(et0, 2),
      humidity: humidityVals.length ? round(mean(humidityVals), 0) : null,
      soilMoisture: soilVals.length ? round(mean(soilVals), 3) : null,
    };
  });
}

/** Last three complete calendar years (Asia/Kolkata), e.g. 2023–2025 in Dec 2026. */
function lastThreeCompleteYears(now = new Date()): number[] {
  const endYear = now.getUTCFullYear() - 1;
  return [endYear - 2, endYear - 1, endYear];
}

/**
 * AOI-average annual rainfall over the last three complete years (mm/year),
 * from Open-Meteo historical archive, spatially averaged across the circle.
 */
export async function fetchAoiAvgRainfall3y(
  lat: number,
  lon: number,
  radiusKm = 0,
): Promise<RainfallClimate> {
  const years = lastThreeCompleteYears();
  const startDate = `${years[0]}-01-01`;
  const endDate = `${years[years.length - 1]}-12-31`;

  // Fewer sample points than near-term weather — 3y daily payloads are large.
  const sample = sampleAoiPoints(lat, lon, Math.max(0, radiusKm)).slice(0, 5);

  const url = new URL("https://archive-api.open-meteo.com/v1/archive");
  url.searchParams.set("latitude", sample.map((p) => p.lat).join(","));
  url.searchParams.set("longitude", sample.map((p) => p.lon).join(","));
  url.searchParams.set("start_date", startDate);
  url.searchParams.set("end_date", endDate);
  url.searchParams.set("daily", "precipitation_sum");
  url.searchParams.set("timezone", "Asia/Kolkata");

  const res = await fetch(url.toString(), { next: { revalidate: 0 } });
  if (!res.ok) {
    throw new Error(`Open-Meteo archive rainfall failed (${res.status})`);
  }

  const responses = parseResponses(await res.json());
  if (!responses.length || !responses[0].daily?.time?.length) {
    throw new Error("Open-Meteo archive returned no rainfall data");
  }

  const days = responses[0].daily!.time;
  const yearly = new Map<number, number>();
  for (const y of years) yearly.set(y, 0);

  for (let i = 0; i < days.length; i += 1) {
    const year = Number(days[i].slice(0, 4));
    if (!yearly.has(year)) continue;
    const dayMean = mean(
      responses
        .map((r) => r.daily?.precipitation_sum?.[i])
        .filter((v): v is number => Number.isFinite(v)),
    );
    yearly.set(year, (yearly.get(year) ?? 0) + dayMean);
  }

  const yearRows = years.map((year) => ({
    year,
    totalMm: round(yearly.get(year) ?? 0, 1),
  }));
  const avgAnnualMm = round(mean(yearRows.map((r) => r.totalMm)), 0);

  return {
    avgAnnualMm,
    years: yearRows,
    startYear: years[0],
    endYear: years[years.length - 1],
    source: "open-meteo-archive",
  };
}

/** Rough India-band fallback when the archive is unreachable. */
export function synthesizeRainfallClimate(lat: number): RainfallClimate {
  const years = lastThreeCompleteYears();
  // Crude lat band: wetter toward west coast / NE is not modeled; use central India prior.
  const base = lat > 28 ? 720 : lat > 22 ? 980 : lat > 15 ? 1100 : 1450;
  const yearRows = years.map((year, i) => ({
    year,
    totalMm: round(base * (0.92 + i * 0.05), 1),
  }));
  return {
    avgAnnualMm: round(mean(yearRows.map((r) => r.totalMm)), 0),
    years: yearRows,
    startYear: years[0],
    endYear: years[years.length - 1],
    source: "sample",
  };
}
