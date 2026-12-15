export type GeocodeHit = {
  lat: number;
  lon: number;
  label: string;
};

const NOMINATIM = "https://nominatim.openstreetmap.org/search";

async function nominatim(params: Record<string, string>): Promise<GeocodeHit> {
  const url = new URL(NOMINATIM);
  for (const [key, value] of Object.entries(params)) {
    url.searchParams.set(key, value);
  }
  url.searchParams.set("format", "json");
  url.searchParams.set("limit", "1");

  const res = await fetch(url.toString(), {
    headers: {
      "User-Agent": "Cienergy-Canopy-Biomass/1.0 (it@cienergy.in)",
      Accept: "application/json",
    },
    next: { revalidate: 0 },
  });

  if (!res.ok) {
    throw new Error(`Geocoding failed (${res.status})`);
  }

  const rows = (await res.json()) as Array<{
    lat: string;
    lon: string;
    display_name: string;
  }>;

  if (!rows.length) {
    throw new Error("No location found for that query");
  }

  return {
    lat: Number(rows[0].lat),
    lon: Number(rows[0].lon),
    label: rows[0].display_name,
  };
}

export async function geocodePin(pin: string): Promise<GeocodeHit> {
  const cleaned = pin.replace(/\s+/g, "").trim();
  if (!/^\d{6}$/.test(cleaned)) {
    throw new Error("Indian PIN must be a 6-digit postal code");
  }
  try {
    return await nominatim({
      postalcode: cleaned,
      country: "India",
      countrycodes: "in",
    });
  } catch {
    return nominatim({
      q: `${cleaned}, India`,
      countrycodes: "in",
    });
  }
}

export async function geocodePlace(place: string): Promise<GeocodeHit> {
  const q = place.trim();
  if (q.length < 2) {
    throw new Error("Place name is too short");
  }
  return nominatim({
    q,
    countrycodes: "in",
  });
}
