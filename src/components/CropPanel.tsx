"use client";

import { useMemo, useState } from "react";
import type { CropProductionBundle, CropStat } from "@/lib/types";

type Props = {
  crops: CropProductionBundle;
};

const ACCENT: Record<CropStat["crop"], string> = {
  wheat: "#a56b3a",
  rice: "#1f6a4f",
  sugarcane: "#6a9a2a",
};

function formatTonnes(value: number): string {
  if (value >= 1000) return value.toLocaleString(undefined, { maximumFractionDigits: 0 });
  if (value >= 100) return value.toLocaleString(undefined, { maximumFractionDigits: 1 });
  return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function formatHa(value: number): string {
  if (value >= 100) return value.toLocaleString(undefined, { maximumFractionDigits: 0 });
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 });
}

export function CropPanel({ crops }: Props) {
  const list = crops.crops;
  const [active, setActive] = useState<CropStat["crop"]>(list[0]?.crop ?? "wheat");
  const crop = useMemo(
    () => list.find((c) => c.crop === active) ?? list[0],
    [list, active],
  );

  if (!crop) return null;

  const maxProduction = Math.max(...crop.series.map((s) => s.productionTonnes), 1);
  const accent = ACCENT[crop.crop];
  const prev = crop.series.length > 1 ? crop.series[crop.series.length - 2] : null;
  const deltaPct =
    prev && prev.productionTonnes > 0
      ? ((crop.productionTonnes - prev.productionTonnes) / prev.productionTonnes) * 100
      : null;

  return (
    <section className="crop-panel" aria-labelledby="crop-panel-title">
      <div className="section-head">
        <div>
          <h2 id="crop-panel-title">Wheat, rice & sugarcane</h2>
          <p>
            Estimated for your selected circle ({formatHa(crops.aoiAreaHa)} ha ·{" "}
            {(crops.cultivatedFraction * 100).toFixed(0)}% plant cover) using {crops.state} yields
          </p>
        </div>
        <div className="meta">
          <div>
            {crops.source === "upag" ? "UPAg yields · AOI scaled" : "Reference yields · AOI scaled"}
          </div>
        </div>
      </div>

      <div className="crop-shell" style={{ ["--crop-accent" as string]: accent }}>
        <div className="crop-tabs" role="tablist" aria-label="Crop">
          {list.map((item) => (
            <button
              key={item.crop}
              type="button"
              role="tab"
              aria-selected={item.crop === crop.crop}
              className={`crop-tab${item.crop === crop.crop ? " is-active" : ""}`}
              onClick={() => setActive(item.crop)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="crop-body" role="tabpanel">
          <div className="crop-hero">
            <div className="crop-hero-copy">
              <p className="crop-kicker">
                {crop.label} in this circle · {crop.year}
              </p>
              <div className="crop-hero-value">
                {formatTonnes(crop.productionTonnes)}
                <span>t</span>
              </div>
              <p className="crop-hero-note">
                Estimated production in selected area
                {deltaPct != null && (
                  <>
                    {" "}
                    ·{" "}
                    <em className={deltaPct >= 0 ? "up" : "down"}>
                      {deltaPct >= 0 ? "+" : ""}
                      {deltaPct.toFixed(1)}% vs prior year
                    </em>
                  </>
                )}
              </p>
            </div>

            <div className="crop-stat-rail">
              <div className="crop-stat">
                <span className="k">Crop area in circle</span>
                <strong>
                  {formatHa(crop.areaHa)} <small>ha</small>
                </strong>
              </div>
              <div className="crop-stat">
                <span className="k">Yield</span>
                <strong>
                  {crop.yieldKgHa.toLocaleString()} <small>kg/ha</small>
                </strong>
              </div>
              <div className="crop-stat">
                <span className="k">Yield</span>
                <strong>
                  {crop.yieldTonnesPerHa.toLocaleString()} <small>t/ha</small>
                </strong>
              </div>
            </div>
          </div>

          <div className="crop-trend">
            <div className="crop-trend-head">
              <h3>Production in this circle over years</h3>
              <span>t</span>
            </div>
            <ul className="crop-bars">
              {crop.series.map((row) => {
                const width = Math.max(6, (row.productionTonnes / maxProduction) * 100);
                const isLatest = row.year === crop.year;
                return (
                  <li key={row.year} className={isLatest ? "is-latest" : undefined}>
                    <div className="crop-bar-meta">
                      <span className="year">{row.year}</span>
                      <span className="vals">
                        {formatTonnes(row.productionTonnes)} t
                        <span className="sep">·</span>
                        {formatHa(row.areaHa)} ha
                        <span className="sep">·</span>
                        {row.yieldKgHa.toLocaleString()} kg/ha
                      </span>
                    </div>
                    <div className="crop-bar-track" aria-hidden>
                      <div className="crop-bar-fill" style={{ width: `${width}%` }} />
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}
