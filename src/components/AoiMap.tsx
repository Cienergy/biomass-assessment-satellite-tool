"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Circle, CircleMarker, LayerGroup, Map as LeafletMap, TileLayer } from "leaflet";
import type { IndexPoint } from "@/lib/types";

export type MapLayers = {
  satellite: boolean;
  streets: boolean;
  labels: boolean;
  aoi: boolean;
  center: boolean;
  ndviPoints: boolean;
};

export const DEFAULT_LAYERS: MapLayers = {
  satellite: true,
  streets: false,
  labels: true,
  aoi: true,
  center: true,
  ndviPoints: false,
};

type Props = {
  lat: number;
  lon: number;
  radiusKm: number;
  label?: string;
  vigor?: string;
  moistureStress?: string;
  layers: MapLayers;
  onLayersChange: (next: MapLayers) => void;
  indices?: IndexPoint[];
};

type MapBundle = {
  map: LeafletMap;
  overlays: LayerGroup;
  satellite: TileLayer;
  streets: TileLayer;
  labels: TileLayer;
  aoi: Circle | null;
  center: CircleMarker | null;
  ndviGroup: LayerGroup;
};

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

function ndviColor(ndvi: number): string {
  if (ndvi < 0.2) return "#a56b3a";
  if (ndvi < 0.4) return "#c6a15b";
  if (ndvi < 0.55) return "#7fad4a";
  if (ndvi < 0.7) return "#1f6a4f";
  return "#0b3d2e";
}

export function AoiMap({
  lat,
  lon,
  radiusKm,
  label = "Area of interest",
  vigor,
  moistureStress,
  layers,
  onLayersChange,
  indices = [],
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const bundleRef = useRef<MapBundle | null>(null);
  const [ready, setReady] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);
  const [imgLoaded, setImgLoaded] = useState(false);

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
      const streets = L.tileLayer("/api/map/tile/{z}/{x}/{y}.png?layer=streets", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap (proxied)",
      });
      const labels = L.tileLayer("/api/map/tile/{z}/{x}/{y}?layer=labels", {
        maxZoom: 18,
        opacity: 0.95,
        attribution: "Labels © Esri (proxied)",
      });

      const overlays = L.layerGroup().addTo(map);
      const ndviGroup = L.layerGroup();

      const aoi = L.circle([lat, lon], {
        radius: Math.max(radiusKm, 0.05) * 1000, // 0 km still draws a tiny circle
        color: "#c6f54c",
        weight: 2.5,
        fillColor: "#c6f54c",
        fillOpacity: 0.16,
      });

      const center = L.circleMarker([lat, lon], {
        radius: 7,
        color: "#0b3d2e",
        weight: 2,
        fillColor: "#c6f54c",
        fillOpacity: 1,
      }).bindPopup(
        `<strong>${escapeHtml(label)}</strong><br/>${radiusKm} km around${
          vigor && vigor !== "—"
            ? `<br/>${escapeHtml(vigor)} · ${escapeHtml(moistureStress || "—")}`
            : ""
        }`,
      );

      if (cancelled) {
        map.remove();
        return;
      }

      bundleRef.current = {
        map,
        overlays,
        satellite,
        streets,
        labels,
        aoi,
        center,
        ndviGroup,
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

  // Apply layer visibility whenever toggles or readiness change.
  useEffect(() => {
    const bundle = bundleRef.current;
    if (!bundle || !ready) return;
    const { map, satellite, streets, labels, aoi, center, ndviGroup, overlays } = bundle;

    // Basemap: streets wins when on; else satellite; else none.
    if (layers.streets) {
      if (map.hasLayer(satellite)) map.removeLayer(satellite);
      if (!map.hasLayer(streets)) streets.addTo(map);
    } else if (layers.satellite) {
      if (map.hasLayer(streets)) map.removeLayer(streets);
      if (!map.hasLayer(satellite)) satellite.addTo(map);
    } else {
      if (map.hasLayer(satellite)) map.removeLayer(satellite);
      if (map.hasLayer(streets)) map.removeLayer(streets);
    }

    // Re-add labels after the basemap so place names stay above imagery.
    if (layers.labels) {
      if (map.hasLayer(labels)) map.removeLayer(labels);
      labels.addTo(map);
    } else if (map.hasLayer(labels)) {
      map.removeLayer(labels);
    }

    if (aoi) {
      if (layers.aoi) {
        if (!overlays.hasLayer(aoi)) aoi.addTo(overlays);
      } else if (overlays.hasLayer(aoi)) {
        overlays.removeLayer(aoi);
      }
    }

    if (center) {
      if (layers.center) {
        if (!overlays.hasLayer(center)) center.addTo(overlays);
      } else if (overlays.hasLayer(center)) {
        overlays.removeLayer(center);
      }
    }

    if (layers.ndviPoints) {
      if (!map.hasLayer(ndviGroup)) ndviGroup.addTo(map);
    } else if (map.hasLayer(ndviGroup)) {
      map.removeLayer(ndviGroup);
    }

    map.invalidateSize({ animate: false });
  }, [layers, ready, mapKey]);

  // Rebuild NDVI sample markers when indices change.
  useEffect(() => {
    let cancelled = false;

    async function paintNdvi() {
      const bundle = bundleRef.current;
      if (!bundle || !ready || cancelled) return;
      const leafletMod = await import("leaflet");
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const L = ((leafletMod as any).default ?? leafletMod) as typeof import("leaflet");
      if (cancelled || !bundleRef.current) return;

      const { ndviGroup } = bundleRef.current;
      ndviGroup.clearLayers();

      // Spread recent NDVI samples around the AOI as a simple vigor cloud.
      const recent = indices.slice(-8);
      recent.forEach((point, i) => {
        const angle = (i / Math.max(recent.length, 1)) * Math.PI * 2;
        const ring = radiusKm * 0.55;
        const dLat = (Math.sin(angle) * ring) / 111.32;
        const dLon = (Math.cos(angle) * ring) / (111.32 * Math.cos((lat * Math.PI) / 180) || 1);
        L.circleMarker([lat + dLat, lon + dLon], {
          radius: 8,
          color: "#fff",
          weight: 1,
          fillColor: ndviColor(point.ndvi),
          fillOpacity: 0.85,
        })
          .bindPopup(`Plant cover ${point.ndvi.toFixed(2)} · ${point.date}`)
          .addTo(ndviGroup);
      });
    }

    void paintNdvi();
    return () => {
      cancelled = true;
    };
  }, [indices, ready, lat, lon, radiusKm, mapKey]);

  function toggle(key: keyof MapLayers) {
    if (key === "satellite") {
      onLayersChange({ ...layers, satellite: !layers.satellite, streets: false });
      return;
    }
    if (key === "streets") {
      onLayersChange({ ...layers, streets: !layers.streets, satellite: layers.streets ? true : false });
      return;
    }
    onLayersChange({ ...layers, [key]: !layers[key] });
  }

  const showSnapshot =
    !imgFailed && (!ready || (!layers.satellite && !layers.streets) || (layers.satellite && !layers.streets));

  return (
    <div className="map-shell map-shell-section" id="satellite-map">
      <div className="layer-panel" role="group" aria-label="Map layers">
        <LayerToggle label="Satellite photo" active={layers.satellite && !layers.streets} onClick={() => toggle("satellite")} />
        <LayerToggle label="Road map" active={layers.streets} onClick={() => toggle("streets")} />
        <LayerToggle label="Place names" active={layers.labels} onClick={() => toggle("labels")} />
        <LayerToggle label="Search circle" active={layers.aoi} onClick={() => toggle("aoi")} />
        <LayerToggle label="Center pin" active={layers.center} onClick={() => toggle("center")} />
        <LayerToggle
          label="Greenness dots"
          active={layers.ndviPoints}
          onClick={() => toggle("ndviPoints")}
          disabled={indices.length === 0}
        />
      </div>

      <div className="map-frame map-frame-section">
        {showSnapshot && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            className={`map-snapshot${imgLoaded ? " map-snapshot-ready" : ""}${
              ready && layers.satellite && !layers.streets ? " map-snapshot-dim" : ""
            }${ready && layers.streets ? " map-snapshot-hide" : ""}`}
            src={snapshot}
            alt={`Satellite view near ${label}`}
            onLoad={() => setImgLoaded(true)}
            onError={() => setImgFailed(true)}
          />
        )}

        {imgFailed && !ready && <div className="map-fallback-msg">Satellite imagery unavailable.</div>}

        {!ready && imgLoaded && (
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
            {lat.toFixed(4)}, {lon.toFixed(4)} · {radiusKm} km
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

function LayerToggle({
  label,
  active,
  onClick,
  disabled,
}: {
  label: string;
  active: boolean;
  onClick: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      className={`layer-toggle${active ? " is-on" : ""}`}
      aria-pressed={active}
      disabled={disabled}
      onClick={onClick}
    >
      <span className="layer-dot" aria-hidden />
      {label}
    </button>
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
