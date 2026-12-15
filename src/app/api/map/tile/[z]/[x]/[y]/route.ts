export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ z: string; x: string; y: string }> };

function vegetationDate(): string {
  // NASA GIBS 8-day NDVI products are keyed by period start dates.
  // Use a date ~16 days back so the composite is usually available.
  const d = new Date();
  d.setUTCDate(d.getUTCDate() - 16);
  return d.toISOString().slice(0, 10);
}

/**
 * Same-origin tile proxy:
 * - satellite: Esri World Imagery
 * - streets / road: OpenStreetMap
 * - vegetation: NASA GIBS MODIS NDVI (plant greenness)
 * - labels: Esri place labels
 */
export async function GET(request: Request, context: Ctx) {
  const { z, x, y } = await context.params;
  const zi = Number(z);
  const xi = Number(x);
  const yi = Number(String(y).replace(/\.png$/i, ""));
  if (![zi, xi, yi].every((n) => Number.isFinite(n) && n >= 0) || zi > 19) {
    return new Response("bad tile", { status: 400 });
  }

  const layer = new URL(request.url).searchParams.get("layer") || "satellite";
  let upstream: string;
  if (layer === "streets" || layer === "road") {
    upstream = `https://tile.openstreetmap.org/${zi}/${xi}/${yi}.png`;
  } else if (layer === "vegetation") {
    const day = vegetationDate();
    const level = Math.min(zi, 9);
    upstream = `https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_NDVI_8Day/default/${day}/GoogleMapsCompatible_Level9/${level}/${yi}/${xi}.jpg`;
  } else if (layer === "labels") {
    upstream = `https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/${zi}/${yi}/${xi}`;
  } else {
    upstream = `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${zi}/${yi}/${xi}`;
  }

  const res = await fetch(upstream, {
    headers: {
      Accept: "image/*",
      "User-Agent": "Cienergy-Canopy/1.0 (biomass assessment; it@cienergy.in)",
    },
    cache: "force-cache",
    next: { revalidate: 86400 },
  });

  if (!res.ok) {
    return new Response(`upstream ${res.status}`, { status: 502 });
  }

  return new Response(await res.arrayBuffer(), {
    headers: {
      "content-type": res.headers.get("content-type") || "image/jpeg",
      "cache-control": "public, max-age=86400, s-maxage=86400",
    },
  });
}
