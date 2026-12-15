/** Public site knobs for Node vs GitHub Pages static export. */
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
export const STATIC_EXPORT = process.env.NEXT_PUBLIC_STATIC_EXPORT === "true";

export function withBase(path: string): string {
  if (!path.startsWith("/")) return path;
  if (!BASE_PATH) return path;
  return `${BASE_PATH}${path}`;
}

/** NASA GIBS 8-day NDVI period start (~16 days back). */
export function vegetationTileDate(now = new Date()): string {
  const d = new Date(now);
  d.setUTCDate(d.getUTCDate() - 16);
  return d.toISOString().slice(0, 10);
}

export function mapTileUrlTemplate(
  layer: "satellite" | "road" | "vegetation" | "labels",
): string {
  if (!STATIC_EXPORT) {
    const suffix = layer === "road" ? ".png" : "";
    return withBase(`/api/map/tile/{z}/{x}/{y}${suffix}?layer=${layer}`);
  }

  if (layer === "road") {
    return "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  }
  if (layer === "vegetation") {
    const day = vegetationTileDate();
    return `https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_NDVI_8Day/default/${day}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`;
  }
  if (layer === "labels") {
    return "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}";
  }
  return "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
}

export function snapshotImageUrl(lat: number, lon: number, radiusKm: number): string {
  const q = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radiusKm: String(radiusKm),
    w: "1400",
    h: "800",
  });

  if (!STATIC_EXPORT) {
    return withBase(`/api/map/snapshot?${q}`);
  }

  const pad = 1.7;
  const dLat = (Math.max(radiusKm, 0.05) * pad) / 111.32;
  const dLon =
    (Math.max(radiusKm, 0.05) * pad) / (111.32 * Math.cos((lat * Math.PI) / 180) || 0.01);
  const bbox = `${lon - dLon},${lat - dLat},${lon + dLon},${lat + dLat}`;
  const upstream = new URL(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export",
  );
  upstream.searchParams.set("bbox", bbox);
  upstream.searchParams.set("bboxSR", "4326");
  upstream.searchParams.set("imageSR", "3857");
  upstream.searchParams.set("size", "1400,800");
  upstream.searchParams.set("format", "jpg");
  upstream.searchParams.set("f", "image");
  return upstream.toString();
}
