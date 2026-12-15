import { round } from "./geo";
import type { IndexPoint } from "./types";

const BASE = "https://api.agromonitoring.com/agro/1.0";

type PolygonResponse = {
  id: string;
  name?: string;
};

type NdviHistoryRow = {
  dt: number;
  data?: {
    mean?: number;
    max?: number;
    min?: number;
    median?: number;
  };
  // older payload shapes
  mean?: number;
};

type ImageSearchRow = {
  dt: number;
  type?: string;
  image?: {
    ndvi?: string;
    evi?: string;
    ndwi?: string;
  };
  stats?: {
    ndvi?: string;
    evi?: string;
    ndwi?: string;
  };
  data?: {
    ndvi?: number;
    evi?: number;
    ndwi?: number;
  };
};

type StatsPayload = {
  mean?: number;
  std?: number;
  min?: number;
  max?: number;
  median?: number;
};

function apiKey(): string | undefined {
  const key = process.env.AGROMONITORING_API_KEY?.trim();
  return key || undefined;
}

export function hasAgromonitoringKey(): boolean {
  return Boolean(apiKey());
}

async function agroFetch(path: string, init?: RequestInit): Promise<Response> {
  const key = apiKey();
  if (!key) throw new Error("AGROMONITORING_API_KEY is not set");
  const url = new URL(`${BASE}${path}`);
  url.searchParams.set("appid", key);
  return fetch(url.toString(), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
}

export async function createCirclePolygon(
  name: string,
  ring: number[][],
): Promise<string> {
  const res = await agroFetch("/polygons", {
    method: "POST",
    body: JSON.stringify({
      name,
      geo_json: {
        type: "Feature",
        properties: {},
        geometry: {
          type: "Polygon",
          coordinates: [ring],
        },
      },
    }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Agromonitoring polygon create failed (${res.status}): ${text.slice(0, 200)}`);
  }
  const body = (await res.json()) as PolygonResponse;
  return body.id;
}

export async function deletePolygon(polyId: string): Promise<void> {
  try {
    await agroFetch(`/polygons/${encodeURIComponent(polyId)}`, { method: "DELETE" });
  } catch {
    // best-effort cleanup
  }
}

async function fetchStatsMean(url: string | undefined): Promise<number | null> {
  if (!url) return null;
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) return null;
    const body = (await res.json()) as StatsPayload;
    return typeof body.mean === "number" ? body.mean : null;
  } catch {
    return null;
  }
}

export async function fetchVegetationIndices(polyId: string): Promise<IndexPoint[]> {
  const end = Math.floor(Date.now() / 1000);
  const start = end - 120 * 24 * 3600;

  // Prefer image search (NDVI/EVI/NDWI stats URLs) when available.
  const searchRes = await agroFetch(
    `/image/search?polyid=${encodeURIComponent(polyId)}&start=${start}&end=${end}`,
  );

  if (searchRes.ok) {
    const rows = (await searchRes.json()) as ImageSearchRow[];
    const points: IndexPoint[] = [];
    const sorted = [...rows].sort((a, b) => a.dt - b.dt);

    // Cap remote stats fetches to keep latency reasonable.
    const sample = sorted.filter((_, i) => i % Math.max(1, Math.floor(sorted.length / 24)) === 0).slice(-24);

    for (const row of sample) {
      const ndvi =
        row.data?.ndvi ??
        (await fetchStatsMean(row.stats?.ndvi ?? row.image?.ndvi));
      const evi =
        row.data?.evi ??
        (await fetchStatsMean(row.stats?.evi ?? row.image?.evi));
      const ndwi =
        row.data?.ndwi ??
        (await fetchStatsMean(row.stats?.ndwi ?? row.image?.ndwi));

      if (ndvi == null && evi == null && ndwi == null) continue;

      const date = new Date(row.dt * 1000).toISOString().slice(0, 10);
      const n = ndvi ?? 0.3;
      points.push({
        date,
        ndvi: round(n, 3),
        evi: round(evi ?? clampApprox(n * 0.9), 3),
        ndwi: round(ndwi ?? clampApprox(n * 0.5 - 0.15), 3),
      });
    }

    if (points.length) return dedupeByDate(points);
  }

  // Fallback: NDVI history endpoint only.
  const histRes = await agroFetch(
    `/ndvi/history?polyid=${encodeURIComponent(polyId)}&start=${start}&end=${end}`,
  );
  if (!histRes.ok) {
    const text = await histRes.text();
    throw new Error(`Agromonitoring NDVI history failed (${histRes.status}): ${text.slice(0, 200)}`);
  }

  const history = (await histRes.json()) as NdviHistoryRow[];
  return dedupeByDate(
    history
      .map((row) => {
        const ndvi = row.data?.mean ?? row.mean;
        if (typeof ndvi !== "number") return null;
        return {
          date: new Date(row.dt * 1000).toISOString().slice(0, 10),
          ndvi: round(ndvi, 3),
          evi: round(clampApprox(ndvi * 0.9 - 0.02), 3),
          ndwi: round(clampApprox(ndvi * 0.55 - 0.16), 3),
        } satisfies IndexPoint;
      })
      .filter((p): p is IndexPoint => p != null),
  );
}

function clampApprox(n: number): number {
  return Math.min(0.95, Math.max(-0.4, n));
}

function dedupeByDate(points: IndexPoint[]): IndexPoint[] {
  const map = new Map<string, IndexPoint>();
  for (const p of points) map.set(p.date, p);
  return [...map.values()].sort((a, b) => a.date.localeCompare(b.date));
}
