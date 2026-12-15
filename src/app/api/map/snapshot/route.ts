export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function clamp(n: number, min: number, max: number) {
  return Math.min(max, Math.max(min, n));
}

function bboxForRadius(lat: number, lon: number, radiusKm: number) {
  const pad = 1.7;
  const dLat = (radiusKm * pad) / 111.32;
  const dLon = (radiusKm * pad) / (111.32 * Math.cos((lat * Math.PI) / 180) || 0.01);
  return {
    minLon: lon - dLon,
    minLat: lat - dLat,
    maxLon: lon + dLon,
    maxLat: lat + dLat,
  };
}

/** Same-origin Esri World Imagery snapshot — avoids client CSP / egress blocks. */
export async function GET(request: Request) {
  const url = new URL(request.url);
  const lat = clamp(Number(url.searchParams.get("lat")), -85, 85);
  const lon = clamp(Number(url.searchParams.get("lon")), -180, 180);
  const radiusKm = Math.max(0.05, clamp(Number(url.searchParams.get("radiusKm") ?? "1"), 0, 300));
  const w = clamp(Number(url.searchParams.get("w") ?? "1280"), 320, 1600);
  const h = clamp(Number(url.searchParams.get("h") ?? "720"), 240, 1200);

  if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
    return Response.json({ error: "lat and lon required" }, { status: 400 });
  }

  const b = bboxForRadius(lat, lon, radiusKm);
  const upstream = new URL(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export",
  );
  upstream.searchParams.set("bbox", `${b.minLon},${b.minLat},${b.maxLon},${b.maxLat}`);
  upstream.searchParams.set("bboxSR", "4326");
  upstream.searchParams.set("imageSR", "3857");
  upstream.searchParams.set("size", `${Math.round(w)},${Math.round(h)}`);
  upstream.searchParams.set("format", "jpg");
  upstream.searchParams.set("f", "image");

  const res = await fetch(upstream.toString(), {
    headers: { Accept: "image/jpeg,image/*" },
    cache: "force-cache",
    next: { revalidate: 3600 },
  });

  if (!res.ok) {
    return Response.json({ error: `Upstream imagery failed (${res.status})` }, { status: 502 });
  }

  const bytes = await res.arrayBuffer();
  return new Response(bytes, {
    headers: {
      "content-type": res.headers.get("content-type") || "image/jpeg",
      "cache-control": "public, max-age=3600, s-maxage=3600",
    },
  });
}
