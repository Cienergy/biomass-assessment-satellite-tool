export type LocationInput = {
  mode: "coords" | "pin" | "place";
  lat?: number;
  lon?: number;
  pin?: string;
  place?: string;
  radiusKm: number;
};

export type ResolvedLocation = {
  lat: number;
  lon: number;
  label: string;
  source: "coords" | "pin" | "place";
  radiusKm: number;
  areaHa: number;
};

export type IndexPoint = {
  date: string;
  ndvi: number;
  evi: number;
  ndwi: number;
};

export type WeatherDay = {
  date: string;
  tempMaxC: number;
  tempMinC: number;
  precipMm: number;
  et0Mm: number;
  soilMoisture: number | null;
  humidity: number | null;
};

/** AOI-average rainfall climate over recent complete years. */
export type RainfallClimate = {
  /** Mean annual rainfall across the AOI (mm/year). */
  avgAnnualMm: number;
  years: { year: number; totalMm: number }[];
  startYear: number;
  endYear: number;
  source: "open-meteo-archive" | "sample";
};

export type BiomassEstimate = {
  meanNdvi: number;
  peakNdvi: number;
  meanEvi: number;
  meanNdwi: number;
  fvc: number;
  lai: number;
  agbTonnesPerHa: number;
  totalAgbTonnes: number;
  vigor: "sparse" | "moderate" | "vigorous" | "dense";
  moistureStress: "high" | "moderate" | "low";
  cultivationScore: number;
  notes: string[];
};

export type CropKind = "wheat" | "rice" | "sugarcane";

export type CropYearPoint = {
  year: string;
  /** Estimated crop area inside the selected circle (hectares). */
  areaHa: number;
  /** Estimated production inside the selected circle (tonnes). */
  productionTonnes: number;
  yieldKgHa: number;
  yieldTonnesPerHa: number;
};

export type CropStat = {
  crop: CropKind;
  label: string;
  areaHa: number;
  /** Primary display mass for the circle (tonnes) — Bhuvan gross residue when available. */
  productionTonnes: number;
  yieldKgHa: number;
  yieldTonnesPerHa: number;
  year: string;
  series: CropYearPoint[];
  /** Bhuvan Jaivoorja crop-residue biomass inside the selected circle (tonnes). */
  grossBiomassTonnes?: number;
  surplusBiomassTonnes?: number;
  /** Bhuvan bioenergy potential for this crop in the circle (Giga Joule). */
  bioenergyGJ?: number;
};

export type CropProductionBundle = {
  state: string;
  stateSlug: string;
  district?: string;
  source: "bhuvan-jaivoorja" | "upag" | "curated-moa";
  /** Plant-covered fraction of the selected circle used for scaled estimates (0–1). */
  cultivatedFraction: number;
  aoiAreaHa: number;
  notice?: string;
  crops: CropStat[];
};

export type AssessmentResult = {
  location: ResolvedLocation;
  dataSource: {
    vegetation: "planetary-computer" | "agromonitoring" | "sample";
    weather: "open-meteo" | "sample";
    crops: "bhuvan-jaivoorja" | "upag" | "curated-moa";
    sampleNotice?: string;
  };
  indices: IndexPoint[];
  latest: IndexPoint | null;
  weather: WeatherDay[];
  /** AOI-average annual rainfall over the last three complete years. */
  rainfallClimate: RainfallClimate;
  biomass: BiomassEstimate;
  crops: CropProductionBundle;
  polygon: {
    type: "Polygon";
    coordinates: number[][][];
  };
  fetchedAt: string;
};

export type AssessRequestBody = {
  mode?: "coords" | "pin" | "place";
  lat?: number | string;
  lon?: number | string;
  pin?: string;
  place?: string;
  radiusKm?: number | string;
};
