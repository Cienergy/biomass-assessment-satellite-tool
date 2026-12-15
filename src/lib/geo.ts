const EARTH_RADIUS_M = 6371008.8;

export function toRadians(deg: number): number {
  return (deg * Math.PI) / 180;
}

export function toDegrees(rad: number): number {
  return (rad * 180) / Math.PI;
}

/** Approximate circle as a closed lon/lat ring (GeoJSON order). */
export function circlePolygon(
  lat: number,
  lon: number,
  radiusKm: number,
  steps = 64,
): number[][] {
  const radiusM = radiusKm * 1000;
  const ring: number[][] = [];
  for (let i = 0; i <= steps; i += 1) {
    const bearing = (2 * Math.PI * i) / steps;
    const lat1 = toRadians(lat);
    const lon1 = toRadians(lon);
    const angDist = radiusM / EARTH_RADIUS_M;
    const lat2 = Math.asin(
      Math.sin(lat1) * Math.cos(angDist) +
        Math.cos(lat1) * Math.sin(angDist) * Math.cos(bearing),
    );
    const lon2 =
      lon1 +
      Math.atan2(
        Math.sin(bearing) * Math.sin(angDist) * Math.cos(lat1),
        Math.cos(angDist) - Math.sin(lat1) * Math.sin(lat2),
      );
    ring.push([toDegrees(lon2), toDegrees(lat2)]);
  }
  return ring;
}

export function circleAreaHa(radiusKm: number): number {
  return (Math.PI * radiusKm * radiusKm * 100) / 1;
}

/** Destination point given start lat/lon, distance (km), and bearing (deg). */
export function destinationPoint(
  lat: number,
  lon: number,
  distanceKm: number,
  bearingDeg: number,
): { lat: number; lon: number } {
  const lat1 = toRadians(lat);
  const lon1 = toRadians(lon);
  const angDist = (distanceKm * 1000) / EARTH_RADIUS_M;
  const bearing = toRadians(bearingDeg);
  const lat2 = Math.asin(
    Math.sin(lat1) * Math.cos(angDist) +
      Math.cos(lat1) * Math.sin(angDist) * Math.cos(bearing),
  );
  const lon2 =
    lon1 +
    Math.atan2(
      Math.sin(bearing) * Math.sin(angDist) * Math.cos(lat1),
      Math.cos(angDist) - Math.sin(lat1) * Math.sin(lat2),
    );
  return { lat: toDegrees(lat2), lon: toDegrees(lon2) };
}

/**
 * Sample points inside an AOI circle for spatial weather averages.
 * Always includes the center; adds ring samples as radius grows.
 */
export function sampleAoiPoints(
  lat: number,
  lon: number,
  radiusKm: number,
): { lat: number; lon: number }[] {
  const points: { lat: number; lon: number }[] = [{ lat, lon }];
  if (radiusKm <= 2) return points;

  const midR = Math.max(1, radiusKm * 0.5);
  for (const bearing of [0, 90, 180, 270]) {
    points.push(destinationPoint(lat, lon, midR, bearing));
  }

  if (radiusKm >= 25) {
    const outerR = Math.max(midR + 1, radiusKm * 0.85);
    for (const bearing of [45, 135, 225, 315]) {
      points.push(destinationPoint(lat, lon, outerR, bearing));
    }
  }

  return points;
}

export function clamp(n: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, n));
}

export function round(n: number, digits = 3): number {
  const f = 10 ** digits;
  return Math.round(n * f) / f;
}
