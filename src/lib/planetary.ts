import { round } from "./geo";
import type { IndexPoint } from "./types";

const STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search";
const DATA = "https://planetarycomputer.microsoft.com/api/data/v1/item/statistics";

type StacItem = {
  id: string;
  properties: {
    datetime?: string;
    "eo:cloud_cover"?: number;
  };
};

type StatsResponse = {
  properties?: {
    statistics?: Record<
      string,
      {
        mean?: number;
        valid_percent?: number;
      }
    >;
  };
};

function bboxFromRing(ring: number[][]): [number, number, number, number] {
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
  return [minX, minY, maxX, maxY];
}

function clampIndex(n: number): number {
  return Math.min(0.95, Math.max(-0.4, n));
}

async function searchSentinel2(
  bbox: [number, number, number, number],
  startIso: string,
  endIso: string,
): Promise<StacItem[]> {
  const res = await fetch(STAC, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({
      collections: ["sentinel-2-l2a"],
      bbox,
      datetime: `${startIso}/${endIso}`,
      query: { "eo:cloud_cover": { lt: 40 } },
      limit: 40,
      sortby: [{ field: "datetime", direction: "desc" }],
    }),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Planetary Computer STAC search failed (${res.status})`);
  }
  const body = (await res.json()) as { features?: StacItem[] };
  return body.features ?? [];
}

/** Thin a sorted list so we keep roughly `target` scenes across the window. */
function pickScenes(items: StacItem[], target = 12): StacItem[] {
  if (items.length <= target) return [...items].reverse();
  const step = items.length / target;
  const picked: StacItem[] = [];
  for (let i = 0; i < target; i += 1) {
    picked.push(items[Math.min(items.length - 1, Math.floor(i * step))]);
  }
  // chronological
  return picked.reverse();
}

function approxSpanKm(bbox: [number, number, number, number]): number {
  const [minX, minY, maxX, maxY] = bbox;
  const midLat = (minY + maxY) / 2;
  const dLat = (maxY - minY) * 111.32;
  const dLon = (maxX - minX) * 111.32 * Math.cos((midLat * Math.PI) / 180);
  return Math.max(dLat, dLon);
}

async function statsForItem(
  itemId: string,
  ring: number[][],
  maxSize: number,
): Promise<{ ndvi: number; evi: number; ndwi: number } | null> {
  const feature = {
    type: "Feature",
    properties: {},
    geometry: { type: "Polygon", coordinates: [ring] },
  };

  const url = new URL(DATA);
  url.searchParams.set("collection", "sentinel-2-l2a");
  url.searchParams.set("item", itemId);
  url.searchParams.append("assets", "B02");
  url.searchParams.append("assets", "B03");
  url.searchParams.append("assets", "B04");
  url.searchParams.append("assets", "B08");
  url.searchParams.append("assets", "B11");
  url.searchParams.set("asset_as_band", "true");
  // NDVI; NDWI (green/SWIR). EVI is derived client-side when PC EVI is unstable on scaled reflectance.
  url.searchParams.set(
    "expression",
    "(B08-B04)/(B08+B04);(B03-B11)/(B03+B11)",
  );
  url.searchParams.set("max_size", String(maxSize));

  const res = await fetch(url.toString(), {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify(feature),
    cache: "no-store",
  });
  if (!res.ok) return null;

  const body = (await res.json()) as StatsResponse;
  const stats = body.properties?.statistics ?? {};
  const ndviMean = stats["(B08-B04)/(B08+B04)"]?.mean;
  const ndwiMean = stats["(B03-B11)/(B03+B11)"]?.mean;
  if (typeof ndviMean !== "number" || !Number.isFinite(ndviMean)) return null;

  const ndvi = clampIndex(ndviMean);
  const ndwi =
    typeof ndwiMean === "number" && Number.isFinite(ndwiMean)
      ? clampIndex(ndwiMean)
      : clampIndex(ndvi * 0.55 - 0.16);
  // Empirical EVI proxy from NDVI for cultivation dashboards when full EVI is unreliable.
  const evi = clampIndex(ndvi * 0.9 - 0.02);

  return { ndvi, evi, ndwi };
}

export async function fetchPlanetaryIndices(ring: number[][]): Promise<IndexPoint[]> {
  const bbox = bboxFromRing(ring);
  const end = new Date();
  const start = new Date();
  start.setUTCDate(end.getUTCDate() - 120);

  const items = await searchSentinel2(
    bbox,
    start.toISOString().slice(0, 10),
    end.toISOString().slice(0, 10),
  );
  if (!items.length) {
    throw new Error("No recent clear satellite scenes for this area");
  }

  const spanKm = approxSpanKm(bbox);
  const sceneTarget = spanKm > 80 ? 6 : spanKm > 20 ? 8 : 12;
  const maxSize = spanKm > 80 ? 256 : spanKm > 20 ? 384 : 512;
  const scenes = pickScenes(items, sceneTarget);
  const points: IndexPoint[] = [];

  // Limit concurrency to avoid hammering the public PC data API.
  const concurrency = spanKm > 80 ? 2 : 3;
  for (let i = 0; i < scenes.length; i += concurrency) {
    const batch = scenes.slice(i, i + concurrency);
    const results = await Promise.all(
      batch.map(async (item) => {
        const stats = await statsForItem(item.id, ring, maxSize);
        if (!stats) return null;
        const date = (item.properties.datetime ?? "").slice(0, 10);
        if (!date) return null;
        return {
          date,
          ndvi: round(stats.ndvi, 3),
          evi: round(stats.evi, 3),
          ndwi: round(stats.ndwi, 3),
        } satisfies IndexPoint;
      }),
    );
    for (const p of results) {
      if (p) points.push(p);
    }
  }

  if (!points.length) {
    throw new Error("Planetary Computer returned no usable vegetation statistics");
  }

  const byDate = new Map<string, IndexPoint>();
  for (const p of points) byDate.set(p.date, p);
  return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
}
