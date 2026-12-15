import { bhuvanCropsToStats, fetchBhuvanBioPotential } from "./bhuvanBioenergy";
import { clamp, round } from "./geo";
import type { CropKind, CropProductionBundle, CropStat, CropYearPoint } from "./types";

const UPAG =
  "https://data.upag.gov.in/v1/upag/api-data-share/apy/estimates";

const CROPS = [
  { key: "wheat" as const, upag: "wheat", label: "Wheat" },
  { key: "rice" as const, upag: "rice", label: "Rice" },
  { key: "sugarcane" as const, upag: "sugarcane_used_as_such", label: "Sugarcane" },
];

/** Map common Nominatim / place strings to UPAg state slugs. */
const STATE_SLUGS: Array<{ match: RegExp; slug: string; label: string }> = [
  { match: /maharashtra/i, slug: "maharashtra", label: "Maharashtra" },
  { match: /uttar\s*pradesh|\bup\b/i, slug: "uttar_pradesh", label: "Uttar Pradesh" },
  { match: /madhya\s*pradesh|\bmp\b/i, slug: "madhya_pradesh", label: "Madhya Pradesh" },
  { match: /rajasthan/i, slug: "rajasthan", label: "Rajasthan" },
  { match: /punjab/i, slug: "punjab", label: "Punjab" },
  { match: /haryana/i, slug: "haryana", label: "Haryana" },
  { match: /bihar/i, slug: "bihar", label: "Bihar" },
  { match: /west\s*bengal/i, slug: "west_bengal", label: "West Bengal" },
  { match: /gujarat/i, slug: "gujarat", label: "Gujarat" },
  { match: /karnataka/i, slug: "karnataka", label: "Karnataka" },
  { match: /tamil\s*nadu/i, slug: "tamil_nadu", label: "Tamil Nadu" },
  { match: /andhra\s*pradesh/i, slug: "andhra_pradesh", label: "Andhra Pradesh" },
  { match: /telangana/i, slug: "telangana", label: "Telangana" },
  { match: /odisha|orissa/i, slug: "odisha", label: "Odisha" },
  { match: /chhattisgarh/i, slug: "chhattisgarh", label: "Chhattisgarh" },
  { match: /jharkhand/i, slug: "jharkhand", label: "Jharkhand" },
  { match: /assam/i, slug: "assam", label: "Assam" },
  { match: /kerala/i, slug: "kerala", label: "Kerala" },
  { match: /himachal/i, slug: "himachal_pradesh", label: "Himachal Pradesh" },
  { match: /uttarakhand|uttaranchal/i, slug: "uttarakhand", label: "Uttarakhand" },
];

type UpagRow = {
  state?: string;
  crop?: string;
  season?: string;
  crop_year?: string;
  metric?: string;
  value?: number | null;
  unit_of_measure?: string | null;
  value_kg_per_ha?: number | null;
  value_tonnes_per_ha?: number | null;
};

type StateYearRow = {
  year: string;
  /** State sown area in hectares. */
  areaHa: number;
  yieldKgHa: number;
};

type StateCropSeries = {
  crop: CropKind;
  label: string;
  series: StateYearRow[];
};

/**
 * Published DES / MoA-style state APY (area lakh ha, production lakh t, yield kg/ha).
 * Used only as yield + crop-mix priors; results are scaled to the selected circle.
 */
const CURATED: Record<
  string,
  Record<string, Array<{ year: string; areaLakhHa: number; productionLakhT: number; yieldKgHa: number }>>
> = {
  all_india: {
    wheat: [
      { year: "2021-22", areaLakhHa: 304.7, productionLakhT: 1078.6, yieldKgHa: 3537 },
      { year: "2022-23", areaLakhHa: 318.3, productionLakhT: 1105.5, yieldKgHa: 3471 },
      { year: "2023-24", areaLakhHa: 318.3, productionLakhT: 1132.9, yieldKgHa: 3559 },
    ],
    rice: [
      { year: "2021-22", areaLakhHa: 463.8, productionLakhT: 1294.7, yieldKgHa: 2791 },
      { year: "2022-23", areaLakhHa: 475.9, productionLakhT: 1357.6, yieldKgHa: 2853 },
      { year: "2023-24", areaLakhHa: 478.3, productionLakhT: 1378.3, yieldKgHa: 2882 },
    ],
    sugarcane: [
      { year: "2021-22", areaLakhHa: 51.5, productionLakhT: 4318.1, yieldKgHa: 83846 },
      { year: "2022-23", areaLakhHa: 58.9, productionLakhT: 4905.3, yieldKgHa: 83281 },
      { year: "2023-24", areaLakhHa: 59.0, productionLakhT: 4531.6, yieldKgHa: 76790 },
    ],
  },
  maharashtra: {
    wheat: [
      { year: "2021-22", areaLakhHa: 9.9, productionLakhT: 17.8, yieldKgHa: 1798 },
      { year: "2022-23", areaLakhHa: 10.2, productionLakhT: 18.4, yieldKgHa: 1804 },
      { year: "2023-24", areaLakhHa: 10.5, productionLakhT: 19.1, yieldKgHa: 1819 },
    ],
    rice: [
      { year: "2021-22", areaLakhHa: 15.4, productionLakhT: 34.2, yieldKgHa: 2221 },
      { year: "2022-23", areaLakhHa: 15.8, productionLakhT: 35.1, yieldKgHa: 2222 },
      { year: "2023-24", areaLakhHa: 16.0, productionLakhT: 35.8, yieldKgHa: 2238 },
    ],
    sugarcane: [
      { year: "2021-22", areaLakhHa: 12.4, productionLakhT: 1124.0, yieldKgHa: 90645 },
      { year: "2022-23", areaLakhHa: 14.8, productionLakhT: 1385.0, yieldKgHa: 93581 },
      { year: "2023-24", areaLakhHa: 14.5, productionLakhT: 1280.0, yieldKgHa: 88276 },
    ],
  },
  uttar_pradesh: {
    wheat: [
      { year: "2021-22", areaLakhHa: 98.5, productionLakhT: 353.0, yieldKgHa: 3584 },
      { year: "2022-23", areaLakhHa: 99.2, productionLakhT: 358.0, yieldKgHa: 3609 },
      { year: "2023-24", areaLakhHa: 99.8, productionLakhT: 365.0, yieldKgHa: 3657 },
    ],
    rice: [
      { year: "2021-22", areaLakhHa: 58.2, productionLakhT: 155.0, yieldKgHa: 2663 },
      { year: "2022-23", areaLakhHa: 59.0, productionLakhT: 160.0, yieldKgHa: 2712 },
      { year: "2023-24", areaLakhHa: 59.5, productionLakhT: 163.0, yieldKgHa: 2739 },
    ],
    sugarcane: [
      { year: "2021-22", areaLakhHa: 22.5, productionLakhT: 1770.0, yieldKgHa: 78667 },
      { year: "2022-23", areaLakhHa: 23.0, productionLakhT: 1850.0, yieldKgHa: 80435 },
      { year: "2023-24", areaLakhHa: 23.2, productionLakhT: 1800.0, yieldKgHa: 77586 },
    ],
  },
  punjab: {
    wheat: [
      { year: "2021-22", areaLakhHa: 35.2, productionLakhT: 148.0, yieldKgHa: 4205 },
      { year: "2022-23", areaLakhHa: 35.0, productionLakhT: 146.0, yieldKgHa: 4171 },
      { year: "2023-24", areaLakhHa: 35.1, productionLakhT: 149.0, yieldKgHa: 4245 },
    ],
    rice: [
      { year: "2021-22", areaLakhHa: 31.5, productionLakhT: 129.0, yieldKgHa: 4095 },
      { year: "2022-23", areaLakhHa: 31.8, productionLakhT: 132.0, yieldKgHa: 4151 },
      { year: "2023-24", areaLakhHa: 31.6, productionLakhT: 131.0, yieldKgHa: 4146 },
    ],
    sugarcane: [
      { year: "2021-22", areaLakhHa: 0.9, productionLakhT: 72.0, yieldKgHa: 80000 },
      { year: "2022-23", areaLakhHa: 0.9, productionLakhT: 74.0, yieldKgHa: 82222 },
      { year: "2023-24", areaLakhHa: 0.9, productionLakhT: 73.0, yieldKgHa: 81111 },
    ],
  },
};

export async function resolveIndianState(
  lat: number,
  lon: number,
  hintLabel?: string,
): Promise<{ slug: string; label: string }> {
  const fromHint = matchState(hintLabel ?? "");
  if (fromHint) return fromHint;

  try {
    const url = new URL("https://nominatim.openstreetmap.org/reverse");
    url.searchParams.set("lat", String(lat));
    url.searchParams.set("lon", String(lon));
    url.searchParams.set("format", "json");
    url.searchParams.set("zoom", "8");
    const res = await fetch(url.toString(), {
      headers: {
        "User-Agent": "Cienergy-Canopy-Biomass/1.0 (it@cienergy.in)",
        Accept: "application/json",
      },
      cache: "no-store",
    });
    if (res.ok) {
      const body = (await res.json()) as {
        display_name?: string;
        address?: { state?: string };
      };
      const hit = matchState(body.address?.state ?? "") || matchState(body.display_name ?? "");
      if (hit) return hit;
    }
  } catch {
    // fall through
  }

  return { slug: "all_india", label: "All India" };
}

function matchState(text: string): { slug: string; label: string } | null {
  for (const row of STATE_SLUGS) {
    if (row.match.test(text)) return { slug: row.slug, label: row.label };
  }
  return null;
}

/**
 * Prefer Bhuvan Jaivoorja AOI residue biomass for the selected circle.
 * Fall back to satellite cover × state yield mix when Bhuvan is unreachable.
 */
export async function fetchCropProduction(
  lat: number,
  lon: number,
  locationLabel: string | undefined,
  aoiAreaHa: number,
  cultivatedFraction: number,
  ring: number[][],
): Promise<CropProductionBundle> {
  const state = await resolveIndianState(lat, lon, locationLabel);
  const plantCover = clamp(cultivatedFraction, 0.02, 0.95);

  try {
    const bhuvan = await fetchBhuvanBioPotential(lat, lon, ring);
    return {
      state: bhuvan.state || state.label,
      stateSlug: state.slug,
      district: bhuvan.district,
      source: "bhuvan-jaivoorja",
      cultivatedFraction: round(plantCover, 3),
      aoiAreaHa: round(aoiAreaHa, 2),
      notice: `Crop-residue biomass for your selected circle from Bhuvan Jaivoorja (ISRO/NRSC bioenergy map)${
        bhuvan.district ? ` · ${bhuvan.district}, ${bhuvan.state}` : ""
      }.`,
      crops: bhuvanCropsToStats(bhuvan),
    };
  } catch {
    // fall through to scaled priors
  }

  let stateCrops: StateCropSeries[] = [];
  let source: CropProductionBundle["source"] = "curated-moa";
  let yieldLabel = state.label;

  try {
    stateCrops = await fetchUpagStateSeries(state.slug);
    if (stateCrops.length) {
      source = "upag";
    }
  } catch {
    stateCrops = [];
  }

  if (!stateCrops.length) {
    const curated = curatedStateSeries(state.slug);
    stateCrops = curated.crops;
    yieldLabel = curated.label;
    source = "curated-moa";
  }

  const crops = scaleStateSeriesToAoi(stateCrops, aoiAreaHa, plantCover);

  return {
    state: yieldLabel,
    stateSlug: state.slug,
    source,
    cultivatedFraction: round(plantCover, 3),
    aoiAreaHa: round(aoiAreaHa, 2),
    notice:
      source === "upag"
        ? `Bhuvan Jaivoorja was unreachable, so wheat/rice/sugarcane are estimated for your ${round(aoiAreaHa, 1)} ha circle using satellite plant cover (${(plantCover * 100).toFixed(0)}%) and ${yieldLabel} UPAg yields.`
        : `Bhuvan Jaivoorja was unreachable, so wheat/rice/sugarcane are estimated for your ${round(aoiAreaHa, 1)} ha circle using satellite plant cover (${(plantCover * 100).toFixed(0)}%) and ${yieldLabel} yield priors.`,
    crops,
  };
}

function scaleStateSeriesToAoi(
  stateCrops: StateCropSeries[],
  aoiAreaHa: number,
  plantCover: number,
): CropStat[] {
  const years = new Set<string>();
  for (const crop of stateCrops) {
    for (const row of crop.series) years.add(row.year);
  }
  const yearList = [...years].sort();

  return stateCrops.map((crop) => {
    const byYear = new Map(crop.series.map((r) => [r.year, r]));
    const series: CropYearPoint[] = yearList
      .map((year) => {
        const row = byYear.get(year);
        if (!row) return null;
        const totalMixHa = stateCrops.reduce((sum, c) => {
          const peer = c.series.find((s) => s.year === year);
          return sum + (peer?.areaHa ?? 0);
        }, 0);
        const share = totalMixHa > 0 ? row.areaHa / totalMixHa : 1 / stateCrops.length;
        const areaHa = aoiAreaHa * plantCover * share;
        const yieldTonnesPerHa = row.yieldKgHa / 1000;
        const productionTonnes = areaHa * yieldTonnesPerHa;
        return {
          year,
          areaHa: round(areaHa, 2),
          productionTonnes: round(productionTonnes, 1),
          yieldKgHa: round(row.yieldKgHa, 0),
          yieldTonnesPerHa: round(yieldTonnesPerHa, 2),
        } satisfies CropYearPoint;
      })
      .filter((r): r is CropYearPoint => r != null);

    const latest = series[series.length - 1];
    return {
      crop: crop.crop,
      label: crop.label,
      areaHa: latest?.areaHa ?? 0,
      productionTonnes: latest?.productionTonnes ?? 0,
      yieldKgHa: latest?.yieldKgHa ?? 0,
      yieldTonnesPerHa: latest?.yieldTonnesPerHa ?? 0,
      year: latest?.year ?? "—",
      series,
    } satisfies CropStat;
  });
}

async function fetchUpagStateSeries(stateSlug: string): Promise<StateCropSeries[]> {
  const cropParam = CROPS.map((c) => c.upag).join(",");
  const url = new URL(UPAG);
  url.searchParams.set("from_year", "2021-22");
  url.searchParams.set("to_year", "2024-25");
  url.searchParams.set("crop", cropParam);
  url.searchParams.set("state", stateSlug);
  url.searchParams.set("season", "total");
  url.searchParams.set("estimation_cycle", "all");
  url.searchParams.set("page_size", "500");

  const res = await fetch(url.toString(), {
    headers: {
      Accept: "application/json",
      "User-Agent": "Cienergy-Canopy-Biomass/1.0",
    },
    cache: "no-store",
  });

  if (!res.ok) {
    throw new Error(`UPAg crop API failed (${res.status})`);
  }

  const body = (await res.json()) as { data?: UpagRow[]; records?: UpagRow[] };
  const rows = body.data ?? body.records ?? [];
  if (!Array.isArray(rows) || !rows.length) {
    throw new Error("UPAg returned no crop rows");
  }

  return CROPS.map((crop) => assembleStateSeries(crop.key, crop.label, rows)).filter(
    (c): c is StateCropSeries => c != null,
  );
}

function assembleStateSeries(
  key: CropKind,
  label: string,
  rows: UpagRow[],
): StateCropSeries | null {
  const relevant = rows.filter((r) => {
    const crop = (r.crop ?? "").toLowerCase();
    if (key === "wheat") return crop.includes("wheat");
    if (key === "rice") return crop.includes("rice") || crop.includes("paddy");
    return crop.includes("sugarcane") || crop.includes("sugar cane");
  });
  if (!relevant.length) return null;

  const byYear = new Map<string, { areaLakhHa?: number; yieldKgHa?: number }>();
  for (const row of relevant) {
    const year = row.crop_year ?? "";
    if (!year) continue;
    const bucket = byYear.get(year) ?? {};
    const metric = (row.metric ?? "").toLowerCase();
    const value = typeof row.value === "number" ? row.value : null;
    if (metric.includes("area") && value != null) bucket.areaLakhHa = value;
    if (metric.includes("yield")) {
      if (typeof row.value_kg_per_ha === "number") bucket.yieldKgHa = row.value_kg_per_ha;
      else if (value != null) bucket.yieldKgHa = value;
    }
    byYear.set(year, bucket);
  }

  const series = [...byYear.entries()]
    .map(([year, v]) => ({
      year,
      areaHa: round((v.areaLakhHa ?? 0) * 100_000, 0),
      yieldKgHa: round(v.yieldKgHa ?? 0, 0),
    }))
    .filter((s) => s.areaHa > 0 || s.yieldKgHa > 0)
    .sort((a, b) => a.year.localeCompare(b.year));

  if (!series.length) return null;
  return { crop: key, label, series };
}

function curatedStateSeries(stateSlug: string): { label: string; crops: StateCropSeries[] } {
  const table = CURATED[stateSlug] ?? CURATED.all_india;
  const label = CURATED[stateSlug]
    ? STATE_SLUGS.find((s) => s.slug === stateSlug)?.label ?? stateSlug
    : "All India";

  const crops: StateCropSeries[] = CROPS.map((crop) => {
    const seriesRaw = table[crop.key] ?? CURATED.all_india[crop.key];
    return {
      crop: crop.key,
      label: crop.label,
      series: seriesRaw.map((s) => ({
        year: s.year,
        areaHa: round(s.areaLakhHa * 100_000, 0),
        yieldKgHa: s.yieldKgHa,
      })),
    };
  });

  return { label, crops };
}
