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
};

type Basemap = "satellite" | "streets";

type MapBundle = {
  map: LeafletMap;
  overlays: LayerGroup;
  satellite: TileLayer;
  labels: TileLayer;
  streets: TileLayer;
};

/** Approx degrees for a radius at this latitude (good enough for static snapshot framing). */
function bboxForRadius(lat: number, lon: number, radiusKm: number) {
  const pad = 1.6;
  const dLat = (radiusKm * pad) / 111.32;
  const dLon = (radiusKm * pad) / (111.32 * Math.cos((lat * Math.PI) / 180) || 0.01);
  return {
    minLon: lon - dLon,
    minLat: lat - dLat,
    maxLon: lon + dLon,
    maxLat: lat + dLat,
  };
}

function staticSatelliteUrl(lat: number, lon: number, radiusKm: number): string {
  const b = bboxForRadius(lat, lon, radiusKm);
  const params = new URLSearchParams({
    bbox: `${b.minLon},${b.minLat},${b.maxLon},${b.maxLat}`,
    bboxSR: "4326",
    imageSR: "3857",
    size: "1280,720",
    format: "jpg",
    f: "image",
  });
  return `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?${params}`;
}

export function AoiMap({
  lat,
  lon,
  radiusKm,
  label = "Area of interest",
          vigor,
  moistureStress,
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const bundleRef = useRef<MapBundle | null>(null);
  const [basemap, setBasemap] = useState<Basemap>("satellite");
  const [interactive, setInteractive] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);

  const snapshot = useMemo(() => staticSatelliteUrl(lat, lon, radiusKm), [lat, lon, radiusKm]);
  const mapKey = `${lat.toFixed(5)}:${lon.toFixed(5)}:${radiusKm}`;

  // Interactive Leaflet layer (progressive enhancement over the static snapshot).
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

      // Ensure CSS is present even if the CSS module import was tree-shaken.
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

      // Clear any leftover Leaflet id on the node after remounts.
      el.innerHTML = "";

      map = L.map(el, {
        center: [lat, lon],
        zoom: zoomForRadius(radiusKm),
        zoomControl: true,
        attributionControl: true,
        scrollWheelZoom: true,
      });

      const satellite = L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 19,
          attribution:
            "Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
        },
      );
      const labels = L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
        { maxZoom: 19, opacity: 0.9 },
      );
      const streets = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      });

      satellite.addTo(map);
      labels.addTo(map);
      const overlays = L.layerGroup().addTo(map);

      const circle = L.circle([lat, lon], {
        radius: Math.max(radiusKm, 0.05) * 1000,
        color: "#c6f54c",
        weight: 2.5,
        fillColor: "#c6f54c",
        fillOpacity: 0.18,
      }).addTo(overlays);

      L.circleMarker([lat, lon], {
        radius: 6,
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
        map.fitBounds(circle.getBounds().pad(0.35), { animate: false, maxZoom: 16 });
      } catch {
        map.setView([lat, lon], zoomForRadius(radiusKm));
      }

      if (cancelled) {
        map.remove();
        return;
      }

      bundleRef.current = { map, overlays, satellite, labels, streets };
      setInteractive(true);

      const refresh = () => map?.invalidateSize({ animate: false });
      window.setTimeout(refresh, 0);
      window.setTimeout(refresh, 100);
      window.setTimeout(refresh, 400);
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
    const { map, satellite, labels, streets } = bundle;

    if (basemap === "satellite") {
      if (map.hasLayer(streets)) map.removeLayer(streets);
      if (!map.hasLayer(satellite)) satellite.addTo(map);
      if (!map.hasLayer(labels)) labels.addTo(map);
    } else {
      if (map.hasLayer(satellite)) map.removeLayer(satellite);
      if (map.hasLayer(labels)) map.removeLayer(labels);
      if (!map.hasLayer(streets)) streets.addTo(map);
    }
    map.invalidateSize({ animate: false });
  }, [basemap, interactive, mapKey]);

  return (
    <div className="map-shell" id="satellite-map">
      <div className="map-toolbar">
        <div>
          <h3>Satellite map</h3>
          <p>
            {interactive
              ? "Live tiles · pan / zoom · AOI circle on the field"
              : "Satellite snapshot of your AOI (interactive tiles loading…)"}
          </p>
        </div>
        <div className="map-toggle" role="group" aria-label="Basemap">
          <button
            type="button"
            aria-pressed={basemap === "satellite"}
            onClick={() => setBasemap("satellite")}
          >
            Satellite
          </button>
          <button
            type="button"
            aria-pressed={basemap === "streets"}
            onClick={() => setBasemap("streets")}
          >
            Streets
          </button>
        </div>
      </div>

      <div className="map-frame">
        {/* Always-visible satellite snapshot so the map never renders as an empty pane. */}
        {!imgFailed && (
          // External Esri export URL — next/image not used for this dynamic AOI snapshot.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            className={`map-snapshot${interactive && basemap === "satellite" ? " map-snapshot-dim" : ""}${basemap === "streets" && interactive ? " map-snapshot-hide" : ""}`}
            src={snapshot}
            alt={`Satellite view near ${label}`}
            onError={() => setImgFailed(true)}
          />
        )}

        {!interactive && !imgFailed && (
          <svg className="map-aoi-overlay" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden>
            <circle cx="50" cy="50" r="28" fill="rgba(198,245,76,0.18)" stroke="#c6f54c" strokeWidth="1.2" />
            <circle cx="50" cy="50" r="1.4" fill="#c6f54c" stroke="#0b3d2e" strokeWidth="0.6" />
          </svg>
        )}

        <div
          key={mapKey}
          ref={containerRef}
          className={`map-canvas${interactive ? " map-canvas-live" : " map-canvas-pending"}`}
          role="presentation"
        />

        <div className="map-caption">
          <span>
            {lat.toFixed(4)}, {lon.toFixed(4)} · {radiusKm} km
          </span>
          {vigor && vigor !== "—" ? (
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
