import { clamp, round } from "./geo";
import type { IndexPoint } from "./types";

/** India-biased seasonal greenness curve for sample / offline mode. */
function seasonalNdvi(dayOfYear: number, lat: number): number {
  const monsoon = Math.exp(-0.5 * ((dayOfYear - 220) / 55) ** 2);
  const rabi = Math.exp(-0.5 * ((dayOfYear - 40) / 40) ** 2) * 0.55;
  const base = lat > 23 ? 0.22 : 0.28;
  return clamp(base + 0.42 * monsoon + 0.22 * rabi, 0.08, 0.86);
}

export function buildSampleIndices(lat: number, days = 120): IndexPoint[] {
  const out: IndexPoint[] = [];
  const now = new Date();
  for (let i = days; i >= 0; i -= 5) {
    const d = new Date(now);
    d.setUTCDate(d.getUTCDate() - i);
    const start = Date.UTC(d.getUTCFullYear(), 0, 0);
    const doy = Math.floor((d.getTime() - start) / 86400000);
    const ndvi = seasonalNdvi(doy, lat) + (Math.sin(i / 7) * 0.02);
    const evi = clamp(ndvi * 0.92 - 0.02 + Math.cos(i / 11) * 0.015, 0.05, 0.8);
    const ndwi = clamp(ndvi * 0.55 - 0.18 + Math.sin(i / 13) * 0.04, -0.35, 0.45);
    out.push({
      date: d.toISOString().slice(0, 10),
      ndvi: round(ndvi, 3),
      evi: round(evi, 3),
      ndwi: round(ndwi, 3),
    });
  }
  return out;
}
