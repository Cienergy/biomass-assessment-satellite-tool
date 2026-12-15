import { round } from "./geo";
import type { WeatherDay } from "./types";

type OpenMeteoResponse = {
  daily?: {
    time: string[];
    temperature_2m_max?: number[];
    temperature_2m_min?: number[];
    precipitation_sum?: number[];
    et0_fao_evapotranspiration?: number[];
    relative_humidity_2m_mean?: number[];
  };
  hourly?: {
    time: string[];
    soil_moisture_0_to_7cm?: number[];
  };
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

export async function fetchWeather(lat: number, lon: number): Promise<WeatherDay[]> {
  const end = new Date();
  const start = new Date();
  start.setUTCDate(end.getUTCDate() - 30);

  const url = new URL("https://api.open-meteo.com/v1/forecast");
  url.searchParams.set("latitude", String(lat));
  url.searchParams.set("longitude", String(lon));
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

  const data = (await res.json()) as OpenMeteoResponse;
  const days = data.daily?.time ?? [];
  const soilByDay = averageSoilByDay(
    data.hourly?.time ?? [],
    data.hourly?.soil_moisture_0_to_7cm ?? [],
  );

  return days.map((date, i) => ({
    date,
    tempMaxC: round(data.daily?.temperature_2m_max?.[i] ?? 0, 1),
    tempMinC: round(data.daily?.temperature_2m_min?.[i] ?? 0, 1),
    precipMm: round(data.daily?.precipitation_sum?.[i] ?? 0, 1),
    et0Mm: round(data.daily?.et0_fao_evapotranspiration?.[i] ?? 0, 2),
    humidity:
      data.daily?.relative_humidity_2m_mean?.[i] != null
        ? round(data.daily.relative_humidity_2m_mean[i], 0)
        : null,
    soilMoisture: soilByDay.has(date) ? round(soilByDay.get(date)!, 3) : null,
  }));
}
