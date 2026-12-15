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
  productionTonnes: number;
  yieldKgHa: number;
  yieldTonnesPerHa: number;
  year: string;
  series: CropYearPoint[];
};

export type CropProductionBundle = {
  state: string;
  stateSlug: string;
  source: "upag" | "curated-moa";
  /** Plant-covered fraction of the selected circle used for the estimate (0–1). */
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
    crops: "upag" | "curated-moa";
    sampleNotice?: string;
  };
  indices: IndexPoint[];
  latest: IndexPoint | null;
  weather: WeatherDay[];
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
