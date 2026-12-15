"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { LayerGroup, Map as LeafletMap, TileLayer } from "leaflet";

type Props = {
  lat: number;
  lon: number;
  radiusKm: number;
  label?: string;
  vigor?: string;
  moistureStress?: string;
  /** full = edge-to-edge hero backdrop; card = bordered panel */
  variant?: "full" | "card";
};

type Basemap = "satellite" | "streets";

type MapBundle = {
  map: LeafletMap;
  overlays: LayerGroup;
  satellite: TileLayer;
  streets: TileLayer;
};

function snapshotUrl(lat: number, lon: number, radiusKm: number): string {
  const q = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radiusKm: String(radiusKm),
    w: "1600",
    h: "900",
  });
  return `/api/map/snapshot?${q}`;
}

export function AoiMap({
  lat,
  lon,
  radiusKm,
  label = "Area of interest",
  vigor,
  moistureStress,
  variant = "card",
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const bundleRef = useRef<MapBundle | null>(null);
  const [basemap, setBasemap] = useState<Basemap>("satellite");
  const [interactive, setInteractive] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);
  const [imgLoaded, setImgLoaded] = useState(false);

  const snapshot = useMemo(() => snapshotUrl(lat, lon, radiusKm), [lat, lon, radiusKm]);
  const mapKey = `${lat.toFixed(5)}:${lon.toFixed(5)}:${radiusKm}:${variant}`;

  useEffect(() => {
    setImgFailed(false);
    setImgLoaded(false);
  }, [snapshot]);

  useEffect(() => {
    let cancelled = false;
    let resizeObserver: ResizeObserver | null = null;
    let map: LeafletMap | null = null;

    async function mount() {
      const el = containerRef.current;
      if (!el) return;

      const leafletMod = await import("leaflet");
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const L = ((leafletMod as any).default ?? leafletMod) as typeof import("leaflet");
      if (cancelled || !containerRef.current) return;

      if (!document.getElementById("leaflet-css")) {
        const link = document.createElement("link");
        link.id = "leaflet-css";
        link.rel = "stylesheet";
        link.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        document.head.appendChild(link);
      }

      if (bundleRef.current) {
        bundleRef.current.map.remove();
        bundleRef.current = null;
      }
      el.innerHTML = "";

      map = L.map(el, {
        center: [lat, lon],
        zoom: zoomForRadius(radiusKm),
        zoomControl: true,
        attributionControl: true,
        scrollWheelZoom: true,
      });

      // Same-origin tile proxy — works behind Cursor CSP / restricted client networks.
      const satellite = L.tileLayer("/api/map/tile/{z}/{x}/{y}?layer=satellite", {
        maxZoom: 18,
        attribution: "Imagery © Esri / Maxar (proxied)",
      });
      const streets = L.tileLayer("/api/map/tile/{z}/{x}/{y}.png?layer=streets", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap (proxied)",
      });

      satellite.addTo(map);
      const overlays = L.layerGroup().addTo(map);

      const circle = L.circle([lat, lon], {
        radius: Math.max(radiusKm, 0.05) * 1000,
        color: "#c6f54c",
        weight: 3,
        fillColor: "#c6f54c",
        fillOpacity: 0.2,
      }).addTo(overlays);

      L.circleMarker([lat, lon], {
        radius: 7,
        color: "#0b3d2e",
        weight: 2,
        fillColor: "#c6f54c",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>${escapeHtml(label)}</strong><br/>r = ${radiusKm} km${
            vigor && vigor !== "—"
              ? `<br/>${escapeHtml(vigor)} canopy · stress ${escapeHtml(moistureStress || "—")}`
              : ""
          }`,
        )
        .addTo(overlays);

      try {
        map.fitBounds(circle.getBounds().pad(0.4), { animate: false, maxZoom: 16 });
      } catch {
        map.setView([lat, lon], zoomForRadius(radiusKm));
      }

      if (cancelled) {
        map.remove();
        return;
      }

      bundleRef.current = { map, overlays, satellite, streets };
      setInteractive(true);

      const refresh = () => map?.invalidateSize({ animate: false });
      [0, 80, 250, 600].forEach((ms) => window.setTimeout(refresh, ms));
      resizeObserver = new ResizeObserver(refresh);
      resizeObserver.observe(el);
    }

    void mount().catch(() => {
      if (!cancelled) setInteractive(false);
    });

    return () => {
      cancelled = true;
      resizeObserver?.disconnect();
      if (bundleRef.current) {
        bundleRef.current.map.remove();
        bundleRef.current = null;
      } else if (map) {
        map.remove();
      }
      setInteractive(false);
    };
  }, [mapKey, lat, lon, radiusKm, label, vigor, moistureStress]);

  useEffect(() => {
    const bundle = bundleRef.current;
    if (!bundle || !interactive) return;
    const { map, satellite, streets } = bundle;
    if (basemap === "satellite") {
      if (map.hasLayer(streets)) map.removeLayer(streets);
      if (!map.hasLayer(satellite)) satellite.addTo(map);
    } else {
      if (map.hasLayer(satellite)) map.removeLayer(satellite);
      if (!map.hasLayer(streets)) streets.addTo(map);
    }
    map.invalidateSize({ animate: false });
  }, [basemap, interactive, mapKey]);

  const shellClass = variant === "full" ? "map-shell map-shell-full" : "map-shell";

  return (
    <div className={shellClass} id="satellite-map">
      {variant === "card" && (
        <div className="map-toolbar">
          <div>
            <h3>Satellite map</h3>
            <p>{interactive ? "Live tiles · pan / zoom" : "Loading field imagery…"}</p>
          </div>
          <BasemapToggle basemap={basemap} setBasemap={setBasemap} />
        </div>
      )}

      <div className={`map-frame${variant === "full" ? " map-frame-full" : ""}`}>
        {!imgFailed && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            className={`map-snapshot${imgLoaded ? " map-snapshot-ready" : ""}${
              interactive && basemap === "satellite" ? " map-snapshot-dim" : ""
            }${basemap === "streets" && interactive ? " map-snapshot-hide" : ""}`}
            src={snapshot}
            alt={`Satellite view near ${label}`}
            onLoad={() => setImgLoaded(true)}
            onError={() => setImgFailed(true)}
          />
        )}

        {imgFailed && !interactive && (
          <div className="map-fallback-msg">Satellite imagery unavailable for this AOI.</div>
        )}

        {!interactive && imgLoaded && (
          <svg className="map-aoi-overlay" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
            <circle cx="50" cy="50" r="28" fill="rgba(198,245,76,0.2)" stroke="#c6f54c" strokeWidth="1.4" />
            <circle cx="50" cy="50" r="1.6" fill="#c6f54c" stroke="#0b3d2e" strokeWidth="0.7" />
          </svg>
        )}

        <div
          key={mapKey}
          ref={containerRef}
          className={`map-canvas${interactive ? " map-canvas-live" : " map-canvas-pending"}`}
        />

        <div className="map-caption">
          <span>
            {lat.toFixed(4)}, {lon.toFixed(4)} · {radiusKm} km
          </span>
          {variant === "full" ? (
            <BasemapToggle basemap={basemap} setBasemap={setBasemap} />
          ) : vigor && vigor !== "—" ? (
            <span>
              {vigor} canopy · stress {moistureStress}
            </span>
          ) : (
            <span>Assess to lock AOI stats</span>
          )}
        </div>
      </div>
    </div>
  );
}

function BasemapToggle({
  basemap,
  setBasemap,
}: {
  basemap: Basemap;
  setBasemap: (b: Basemap) => void;
}) {
  return (
    <div className="map-toggle" role="group" aria-label="Basemap">
      <button type="button" aria-pressed={basemap === "satellite"} onClick={() => setBasemap("satellite")}>
        Satellite
      </button>
      <button type="button" aria-pressed={basemap === "streets"} onClick={() => setBasemap("streets")}>
        Streets
      </button>
    </div>
  );
}

function zoomForRadius(radiusKm: number): number {
  if (radiusKm <= 0.3) return 15;
  if (radiusKm <= 0.8) return 14;
  if (radiusKm <= 1.2) return 13;
  return 12;
}

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
