"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Circle, CircleMarker, LayerGroup, Map as LeafletMap, TileLayer } from "leaflet";

export type Basemap = "satellite" | "road" | "vegetation";

type Props = {
  lat: number;
  lon: number;
  radiusKm: number;
  label?: string;
  vigor?: string;
  moistureStress?: string;
  basemap?: Basemap;
  onBasemapChange?: (next: Basemap) => void;
};

type MapBundle = {
  map: LeafletMap;
  overlays: LayerGroup;
  satellite: TileLayer;
  road: TileLayer;
  vegetation: TileLayer;
  labels: TileLayer;
  aoi: Circle | null;
  center: CircleMarker | null;
};

const BASEMAPS: Array<{ id: Basemap; label: string; hint: string }> = [
  { id: "satellite", label: "Satellite", hint: "Photo view" },
  { id: "road", label: "Road", hint: "Streets & towns" },
  { id: "vegetation", label: "Vegetation", hint: "Plant greenness" },
];

function snapshotUrl(lat: number, lon: number, radiusKm: number): string {
  const q = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radiusKm: String(radiusKm),
    w: "1400",
    h: "800",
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
  basemap: basemapProp,
  onBasemapChange,
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const bundleRef = useRef<MapBundle | null>(null);
  const [ready, setReady] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);
  const [imgLoaded, setImgLoaded] = useState(false);
  const [basemapLocal, setBasemapLocal] = useState<Basemap>("satellite");
  const basemap = basemapProp ?? basemapLocal;
  const zoomBeforeVegRef = useRef<number | null>(null);

  function setBasemap(next: Basemap) {
    if (onBasemapChange) onBasemapChange(next);
    else setBasemapLocal(next);
  }

  const snapshot = useMemo(() => snapshotUrl(lat, lon, radiusKm), [lat, lon, radiusKm]);
  const mapKey = `${lat.toFixed(5)}:${lon.toFixed(5)}:${radiusKm}`;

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

      const satellite = L.tileLayer("/api/map/tile/{z}/{x}/{y}?layer=satellite", {
        maxZoom: 18,
        attribution: "Imagery © Esri / Maxar (proxied)",
      });
      const road = L.tileLayer("/api/map/tile/{z}/{x}/{y}.png?layer=road", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap (proxied)",
      });
      const vegetation = L.tileLayer("/api/map/tile/{z}/{x}/{y}?layer=vegetation", {
        maxZoom: 9,
        opacity: 0.92,
        attribution: "MODIS NDVI © NASA GIBS (proxied)",
      });
      const labels = L.tileLayer("/api/map/tile/{z}/{x}/{y}?layer=labels", {
        maxZoom: 18,
        opacity: 0.95,
        attribution: "Labels © Esri (proxied)",
      });

      const overlays = L.layerGroup().addTo(map);

      const aoi = L.circle([lat, lon], {
        radius: Math.max(radiusKm, 0.05) * 1000, // metres
        color: "#c6f54c",
        weight: 2.5,
        fillColor: "#c6f54c",
        fillOpacity: 0.16,
      }).addTo(overlays);

      const center = L.circleMarker([lat, lon], {
        radius: 7,
        color: "#0b3d2e",
        weight: 2,
        fillColor: "#c6f54c",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>${escapeHtml(label)}</strong><br/>${radiusKm} km around${
            vigor && vigor !== "—"
              ? `<br/>${escapeHtml(vigor)} · ${escapeHtml(moistureStress || "—")}`
              : ""
          }`,
        )
        .addTo(overlays);

      if (cancelled) {
        map.remove();
        return;
      }

      bundleRef.current = {
        map,
        overlays,
        satellite,
        road,
        vegetation,
        labels,
        aoi,
        center,
      };
      setReady(true);

      try {
        map.fitBounds(aoi.getBounds().pad(0.35), { animate: false, maxZoom: 16 });
      } catch {
        map.setView([lat, lon], zoomForRadius(radiusKm));
      }

      const refresh = () => map?.invalidateSize({ animate: false });
      [0, 100, 300].forEach((ms) => window.setTimeout(refresh, ms));
      resizeObserver = new ResizeObserver(refresh);
      resizeObserver.observe(el);
    }

    void mount().catch(() => {
      if (!cancelled) setReady(false);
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
      setReady(false);
    };
  }, [mapKey, lat, lon, radiusKm, label, vigor, moistureStress]);

  // Apply selected basemap whenever it changes.
  useEffect(() => {
    const bundle = bundleRef.current;
    if (!bundle || !ready) return;
    const { map, satellite, road, vegetation, labels } = bundle;

    const layers = [satellite, road, vegetation] as const;
    for (const layer of layers) {
      if (map.hasLayer(layer)) map.removeLayer(layer);
    }

    if (basemap === "vegetation") {
      if (zoomBeforeVegRef.current == null) zoomBeforeVegRef.current = map.getZoom();
      if (map.getZoom() > 9) map.setZoom(9, { animate: false });
    } else if (zoomBeforeVegRef.current != null) {
      map.setZoom(zoomBeforeVegRef.current, { animate: false });
      zoomBeforeVegRef.current = null;
    }

    const active =
      basemap === "road" ? road : basemap === "vegetation" ? vegetation : satellite;
    active.addTo(map);

    // Keep place names above satellite / vegetation; road map already has names.
    if (basemap === "road") {
      if (map.hasLayer(labels)) map.removeLayer(labels);
    } else {
      if (map.hasLayer(labels)) map.removeLayer(labels);
      labels.addTo(map);
    }

    map.invalidateSize({ animate: false });
  }, [basemap, ready, mapKey]);

  const showSnapshot = !imgFailed && (!ready || basemap === "satellite");

  return (
    <div className="map-shell map-shell-section" id="satellite-map">
      <div className="basemap-panel" role="radiogroup" aria-label="Map view">
        {BASEMAPS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="radio"
            aria-checked={basemap === item.id}
            className={`basemap-btn${basemap === item.id ? " is-on" : ""}`}
            onClick={() => setBasemap(item.id)}
          >
            <strong>{item.label}</strong>
            <span>{item.hint}</span>
          </button>
        ))}
      </div>

      <div className="map-frame map-frame-section">
        {showSnapshot && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            className={`map-snapshot${imgLoaded ? " map-snapshot-ready" : ""}${
              ready && basemap === "satellite" ? " map-snapshot-dim" : ""
            }${ready && basemap !== "satellite" ? " map-snapshot-hide" : ""}`}
            src={snapshot}
            alt={`Satellite view near ${label}`}
            onLoad={() => setImgLoaded(true)}
            onError={() => setImgFailed(true)}
          />
        )}

        {imgFailed && !ready && <div className="map-fallback-msg">Satellite imagery unavailable.</div>}

        {!ready && imgLoaded && basemap === "satellite" && (
          <svg className="map-aoi-overlay" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
            <circle cx="50" cy="50" r="28" fill="rgba(198,245,76,0.18)" stroke="#c6f54c" strokeWidth="1.3" />
            <circle cx="50" cy="50" r="1.5" fill="#c6f54c" stroke="#0b3d2e" strokeWidth="0.6" />
          </svg>
        )}

        <div
          key={mapKey}
          ref={containerRef}
          className={`map-canvas${ready ? " map-canvas-live" : " map-canvas-pending"}`}
        />

        <div className="map-caption">
          <span>
            {lat.toFixed(4)}°, {lon.toFixed(4)}° · {radiusKm} km ·{" "}
            {basemap === "road" ? "Road" : basemap === "vegetation" ? "Vegetation" : "Satellite"}
          </span>
          {vigor && vigor !== "—" ? (
            <span>
              {vigor} · {moistureStress}
            </span>
          ) : (
            <span>Area preview</span>
          )}
        </div>
      </div>
    </div>
  );
}

function zoomForRadius(radiusKm: number): number {
  if (radiusKm <= 0.3) return 15;
  if (radiusKm <= 0.8) return 14;
  if (radiusKm <= 1.5) return 13;
  if (radiusKm <= 4) return 12;
  if (radiusKm <= 12) return 11;
  if (radiusKm <= 30) return 10;
  if (radiusKm <= 80) return 9;
  if (radiusKm <= 160) return 8;
  return 7;
}

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
