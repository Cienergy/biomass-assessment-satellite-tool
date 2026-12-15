export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ z: string; x: string; y: string }> };

/**
 * Same-origin proxy for Esri World Imagery XYZ tiles.
 * Query `?layer=streets` switches to OSM.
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
  const upstream =
    layer === "streets"
      ? `https://tile.openstreetmap.org/${zi}/${xi}/${yi}.png`
      : layer === "labels"
        ? `https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/${zi}/${yi}/${xi}`
        : `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${zi}/${yi}/${xi}`;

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
