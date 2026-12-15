import { clamp, round } from "./geo";
import type { BiomassEstimate, IndexPoint, WeatherDay } from "./types";

function mean(values: number[]): number {
  if (!values.length) return 0;
  return values.reduce((a, b) => a + b, 0) / values.length;
}

function vigorFromNdvi(ndvi: number): BiomassEstimate["vigor"] {
  if (ndvi < 0.25) return "sparse";
  if (ndvi < 0.45) return "moderate";
  if (ndvi < 0.65) return "vigorous";
  return "dense";
}

function moistureFromNdwi(ndwi: number): BiomassEstimate["moistureStress"] {
  if (ndwi < -0.1) return "high";
  if (ndwi < 0.15) return "moderate";
  return "low";
}

export function plainVigor(vigor: BiomassEstimate["vigor"]): string {
  switch (vigor) {
    case "sparse":
      return "thin cover";
    case "moderate":
      return "medium cover";
    case "vigorous":
      return "healthy plants";
    case "dense":
      return "thick cover";
  }
}

export function plainMoisture(stress: BiomassEstimate["moistureStress"]): string {
  switch (stress) {
    case "high":
      return "dry";
    case "moderate":
      return "ok moisture";
    case "low":
      return "well watered";
  }
}

/**
 * Crop-oriented proxies from optical indices.
 * FVC / LAI / AGB use commonly cited empirical ranges for field crops;
 * they are decision-support estimates, not lab biomass assays.
 */
export function estimateBiomass(
  indices: IndexPoint[],
  areaHa: number,
  weather: WeatherDay[],
): BiomassEstimate {
  const recent = indices.slice(-8);
  const ndvis = recent.map((p) => p.ndvi);
  const evis = recent.map((p) => p.evi);
  const ndwis = recent.map((p) => p.ndwi);

  const meanNdvi = mean(ndvis);
  const peakNdvi = ndvis.length ? Math.max(...ndvis) : 0;
  const meanEvi = mean(evis);
  const meanNdwi = mean(ndwis);

  const fvc = clamp((meanNdvi - 0.18) / (0.82 - 0.18), 0, 1);
  const lai = round(clamp(-Math.log(Math.max(0.05, 1 - 0.92 * fvc)) / 0.55, 0, 7), 2);
  const agbTonnesPerHa = round(0.35 + 14.5 * fvc ** 1.35 + 1.8 * Math.max(0, meanEvi), 2);
  const totalAgbTonnes = round(agbTonnesPerHa * areaHa, 1);

  const precip7 = weather.slice(-7).reduce((s, d) => s + d.precipMm, 0);
  const soil = weather
    .slice(-7)
    .map((d) => d.soilMoisture)
    .filter((v): v is number => v != null);
  const meanSoil = soil.length ? mean(soil) : null;

  let cultivationScore = 40;
  cultivationScore += clamp(meanNdvi, 0, 0.85) * 35;
  cultivationScore += clamp(meanNdwi + 0.2, 0, 0.6) * 20;
  if (precip7 > 5 && precip7 < 80) cultivationScore += 8;
  if (meanSoil != null && meanSoil > 0.18 && meanSoil < 0.45) cultivationScore += 7;
  if (meanNdvi < 0.2) cultivationScore -= 12;
  cultivationScore = round(clamp(cultivationScore, 0, 100), 0);

  const notes: string[] = [];
  notes.push(
    `About ${(fvc * 100).toFixed(0)}% of the ground looks plant-covered (leaf layer score ${lai}).`,
  );
  notes.push(
    `Estimated crop mass ≈ ${agbTonnesPerHa} tonnes per hectare — roughly ${totalAgbTonnes} tonnes in this ${round(areaHa, 1)} ha circle.`,
  );
  if (meanNdwi < -0.05) {
    notes.push("Plants look dry — rain or irrigation timing may matter.");
  } else if (meanNdwi > 0.2) {
    notes.push("Plant moisture looks healthy for green growth.");
  }
  if (precip7 >= 40) {
    notes.push(`About ${precip7.toFixed(0)} mm of rain fell in the last week — clouds may hide some satellite views.`);
  }

  return {
    meanNdvi: round(meanNdvi, 3),
    peakNdvi: round(peakNdvi, 3),
    meanEvi: round(meanEvi, 3),
    meanNdwi: round(meanNdwi, 3),
    fvc: round(fvc, 3),
    lai,
    agbTonnesPerHa,
    totalAgbTonnes,
    vigor: vigorFromNdvi(meanNdvi),
    moistureStress: moistureFromNdwi(meanNdwi),
    cultivationScore,
    notes,
  };
}
