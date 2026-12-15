"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { LayerGroup, Map as LeafletMap, TileLayer } from "leaflet";
import "leaflet/dist/leaflet.css";

type Props = {
  lat: number;
  lon: number;
  radiusKm: number;
  label: string;
  vigor: string;
  moistureStress: string;
};

type Basemap = "satellite" | "streets";

type MapBundle = {
  map: LeafletMap;
  overlays: LayerGroup;
  satellite: TileLayer;
  labels: TileLayer;
  streets: TileLayer;
};

export function AoiMap({ lat, lon, radiusKm, label, vigor, moistureStress }: Props) {
  const mapId = useId().replace(/:/g, "");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const bundleRef = useRef<MapBundle | null>(null);
  const [basemap, setBasemap] = useState<Basemap>("satellite");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let map: LeafletMap | null = null;

    async function mount() {
      const el = containerRef.current;
      if (!el) return;

      const L = await import("leaflet");
      if (cancelled || !containerRef.current) return;

      // Destroy any leftover instance on this node (React Strict Mode remounts).
      if (bundleRef.current) {
        bundleRef.current.map.remove();
        bundleRef.current = null;
      }

      map = L.map(el, {
        center: [lat, lon],
        zoom: 13,
        zoomControl: true,
        attributionControl: true,
        scrollWheelZoom: false,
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

      if (cancelled) {
        map.remove();
        return;
      }

      bundleRef.current = { map, overlays, satellite, labels, streets };
      setReady(true);

      // Leaflet needs a layout pass before tiles/circle math work reliably.
      window.setTimeout(() => {
        if (!cancelled && map) map.invalidateSize();
      }, 50);
    }

    void mount();

    return () => {
      cancelled = true;
      setReady(false);
      if (bundleRef.current) {
        bundleRef.current.map.remove();
        bundleRef.current = null;
      } else if (map) {
        map.remove();
      }
    };
    // Mount once per component instance; AOI updates are handled below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const bundle = bundleRef.current;
    if (!bundle || !ready) return;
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
    map.invalidateSize();
  }, [basemap, ready]);

  useEffect(() => {
    let cancelled = false;

    async function drawAoi() {
      const bundle = bundleRef.current;
      if (!bundle || !ready || cancelled) return;

      const L = await import("leaflet");
      if (cancelled || !bundleRef.current) return;

      const { map, overlays } = bundleRef.current;
      overlays.clearLayers();

      map.setView([lat, lon], map.getZoom() || 13, { animate: false });
      map.invalidateSize();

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
          `<strong>${escapeHtml(label)}</strong><br/>r = ${radiusKm} km<br/>${escapeHtml(vigor)} canopy · stress ${escapeHtml(moistureStress)}`,
        )
        .addTo(overlays);

      try {
        map.fitBounds(circle.getBounds().pad(0.35), { animate: true, maxZoom: 16 });
      } catch {
        map.setView([lat, lon], zoomForRadius(radiusKm));
      }
    }

    void drawAoi();
    return () => {
      cancelled = true;
    };
  }, [lat, lon, radiusKm, label, vigor, moistureStress, ready]);

  return (
    <div className="map-shell">
      <div className="map-toolbar">
        <div>
          <h3>Satellite map</h3>
          <p>AOI over live imagery · pan / zoom to inspect the field</p>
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
        <div id={`aoi-map-${mapId}`} ref={containerRef} className="map-canvas" />
        <div className="map-caption">
          <span>AOI · {radiusKm} km radius</span>
          <span>
            {vigor} canopy · stress {moistureStress}
          </span>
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
