import { round } from "./geo";
import type { CropKind, CropStat } from "./types";

const ENDPOINT =
  "https://bhuvan-app1.nrsc.gov.in/bioenergy/analysis/getBioPotential.php";

const LAYERS = [
  "p1_wheat_grossbiomass",
  "p1_kharifrice_grossbiomass",
  "p1_rabirice_grossbiomass",
  "p1_sugarcane_grossbiomass",
  "p1_wheat_surplusbiomass",
  "p1_kharifrice_surplusbiomass",
  "p1_rabirice_surplusbiomass",
  "p1_sugarcane_surplusbiomass",
  "p1_wheat_bioenergy",
  "p1_kharifrice_bioenergy",
  "p1_rabirice_bioenergy",
  "p1_sugarcane_bioenergy",
  "p1_total_bioenergy",
].join(",");

export type BhuvanBioResult = {
  state: string;
  district: string;
  fetchAreaSqKm: number;
  crops: Array<{
    crop: CropKind;
    label: string;
    grossBiomassTonnes: number;
    surplusBiomassTonnes: number;
    bioenergyGJ: number;
  }>;
  totalBioenergyGJ: number | null;
};

function ringToWktPolygon(ring: number[][]): string {
  const coords = ring.map(([lon, lat]) => `${lon} ${lat}`).join(", ");
  return `POLYGON((${coords}))`;
}

function parseCell(raw: string): number | null {
  const t = raw.replace(/<[^>]+>/g, "").replace(/,/g, "").trim();
  if (!t || /^ns$/i.test(t) || t === "-" || t === "—") return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
}

function cellsInRow(html: string, label: string): string[] {
  const row = html.match(
    new RegExp(
      `<tr[^>]*>\\s*<td[^>]*>\\s*(?:<[^>]+>)*\\s*${label}[\\s\\S]*?</tr>`,
      "i",
    ),
  );
  if (!row) return [];
  return [...row[0].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/gi)].map((m) => m[1]);
}

function fieldValue(html: string, label: string): string | null {
  const re = new RegExp(
    `${label}[\\s\\S]*?<td[^>]*>([\\s\\S]*?)<\\/td>`,
    "i",
  );
  const m = html.match(re);
  if (!m) return null;
  return m[1].replace(/<[^>]+>/g, "").trim();
}

/**
 * Bhuvan Jaivoorja AOI analysis for crop-residue biomass / bioenergy.
 * POST analysis/getBioPotential.php with WKT point + polygon (same as the public map UI).
 */
export async function fetchBhuvanBioPotential(
  lat: number,
  lon: number,
  ring: number[][],
): Promise<BhuvanBioResult> {
  const body = new URLSearchParams({
    bio_layers: LAYERS,
    poi_geom: `POINT(${lon} ${lat})`,
    aoi_geom: ringToWktPolygon(ring),
  });

  const res = await fetch(ENDPOINT, {
    method: "POST",
    headers: {
      "content-type": "application/x-www-form-urlencoded",
      accept: "text/html",
      "user-agent": "Cienergy-Canopy-Biomass/1.0",
      referer: "https://bhuvan-app1.nrsc.gov.in/bioenergy/index.php",
    },
    body: body.toString(),
    cache: "no-store",
  });

  if (!res.ok) {
    throw new Error(`Bhuvan bioenergy analysis failed (${res.status})`);
  }

  const html = await res.text();
  if (!html.includes("bio_analysis_data")) {
    throw new Error("Bhuvan bioenergy returned no analysis table");
  }

  // Columns after label: Kharif Rice, Rabi Rice, Wheat, Cotton, Sugarcane, Total
  const gross = cellsInRow(html, "Gross Biomass over fetch area").slice(1);
  const surplus = cellsInRow(html, "Surplus biomass over fetch area").slice(1);
  const energy = cellsInRow(html, "Bioenergy potential over fetch area").slice(1);

  const kharifRiceG = parseCell(gross[0] ?? "");
  const rabiRiceG = parseCell(gross[1] ?? "");
  const wheatG = parseCell(gross[2] ?? "");
  const sugarG = parseCell(gross[4] ?? "");

  const kharifRiceS = parseCell(surplus[0] ?? "");
  const rabiRiceS = parseCell(surplus[1] ?? "");
  const wheatS = parseCell(surplus[2] ?? "");
  const sugarS = parseCell(surplus[4] ?? "");

  const kharifRiceE = parseCell(energy[0] ?? "");
  const rabiRiceE = parseCell(energy[1] ?? "");
  const wheatE = parseCell(energy[2] ?? "");
  const sugarE = parseCell(energy[4] ?? "");
  const totalE = parseCell(energy[5] ?? "");

  const ktToT = (kt: number | null) => round((kt ?? 0) * 1000, 1);

  const crops: BhuvanBioResult["crops"] = [
    {
      crop: "wheat",
      label: "Wheat",
      grossBiomassTonnes: ktToT(wheatG),
      surplusBiomassTonnes: ktToT(wheatS),
      bioenergyGJ: round(wheatE ?? 0, 2),
    },
    {
      crop: "rice",
      label: "Rice",
      grossBiomassTonnes: ktToT((kharifRiceG ?? 0) + (rabiRiceG ?? 0)),
      surplusBiomassTonnes: ktToT((kharifRiceS ?? 0) + (rabiRiceS ?? 0)),
      bioenergyGJ: round((kharifRiceE ?? 0) + (rabiRiceE ?? 0), 2),
    },
    {
      crop: "sugarcane",
      label: "Sugarcane",
      grossBiomassTonnes: ktToT(sugarG),
      surplusBiomassTonnes: ktToT(sugarS),
      bioenergyGJ: round(sugarE ?? 0, 2),
    },
  ];

  const areaRaw = fieldValue(html, "Fetch Area");
  const fetchAreaSqKm = areaRaw ? Number(areaRaw) : NaN;

  return {
    state: fieldValue(html, "State of Site Location") ?? "—",
    district: fieldValue(html, "District of Site Location") ?? "—",
    fetchAreaSqKm: Number.isFinite(fetchAreaSqKm) ? fetchAreaSqKm : 0,
    crops,
    totalBioenergyGJ: totalE,
  };
}

export function bhuvanCropsToStats(result: BhuvanBioResult): CropStat[] {
  return result.crops.map((c) => ({
    crop: c.crop,
    label: c.label,
    areaHa: 0,
    productionTonnes: c.grossBiomassTonnes,
    yieldKgHa: 0,
    yieldTonnesPerHa: 0,
    year: "Bhuvan",
    series: [
      {
        year: "Gross residue",
        areaHa: 0,
        productionTonnes: c.grossBiomassTonnes,
        yieldKgHa: 0,
        yieldTonnesPerHa: 0,
      },
      {
        year: "Surplus residue",
        areaHa: 0,
        productionTonnes: c.surplusBiomassTonnes,
        yieldKgHa: 0,
        yieldTonnesPerHa: 0,
      },
    ],
    grossBiomassTonnes: c.grossBiomassTonnes,
    surplusBiomassTonnes: c.surplusBiomassTonnes,
    bioenergyGJ: c.bioenergyGJ,
  }));
}
