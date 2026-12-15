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

  const isBhuvan = crops.source === "bhuvan-jaivoorja";
  const gross = crop.grossBiomassTonnes ?? crop.productionTonnes;
  const surplus = crop.surplusBiomassTonnes;
  const energy = crop.bioenergyGJ;
  const accent = ACCENT[crop.crop];
  const maxBar = Math.max(
    ...crop.series.map((s) => s.productionTonnes),
    gross,
    surplus ?? 0,
    1,
  );

  const place =
    crops.district && crops.district !== "—"
      ? `${crops.district}, ${crops.state}`
      : crops.state;

  return (
    <section className="crop-panel" aria-labelledby="crop-panel-title">
      <div className="section-head">
        <div>
          <h2 id="crop-panel-title">Wheat, rice & sugarcane</h2>
          <p>
            {isBhuvan
              ? `Crop-residue biomass in your selected circle (${formatHa(crops.aoiAreaHa)} ha) · ${place}`
              : `Estimated for your selected circle (${formatHa(crops.aoiAreaHa)} ha · ${(crops.cultivatedFraction * 100).toFixed(0)}% plant cover) using ${crops.state} yields`}
          </p>
        </div>
        <div className="meta">
          <div>
            {isBhuvan
              ? "Bhuvan Jaivoorja · AOI"
              : crops.source === "upag"
                ? "UPAg yields · AOI scaled"
                : "Reference yields · AOI scaled"}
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
                {crop.label} in this circle
                {isBhuvan ? " · residue biomass" : ` · ${crop.year}`}
              </p>
              <div className="crop-hero-value">
                {formatTonnes(gross)}
                <span>t</span>
              </div>
              <p className="crop-hero-note">
                {isBhuvan
                  ? "Gross crop-residue biomass over the selected area (Bhuvan)"
                  : "Estimated production in selected area"}
              </p>
            </div>

            <div className="crop-stat-rail">
              {isBhuvan ? (
                <>
                  <div className="crop-stat">
                    <span className="k">Surplus residue</span>
                    <strong>
                      {formatTonnes(surplus ?? 0)} <small>t</small>
                    </strong>
                  </div>
                  <div className="crop-stat">
                    <span className="k">Bioenergy potential</span>
                    <strong>
                      {(energy ?? 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}{" "}
                      <small>GJ</small>
                    </strong>
                  </div>
                  <div className="crop-stat">
                    <span className="k">Circle area</span>
                    <strong>
                      {formatHa(crops.aoiAreaHa)} <small>ha</small>
                    </strong>
                  </div>
                </>
              ) : (
                <>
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
                </>
              )}
            </div>
          </div>

          <div className="crop-trend">
            <div className="crop-trend-head">
              <h3>{isBhuvan ? "Residue in this circle" : "Production in this circle over years"}</h3>
              <span>t</span>
            </div>
            <ul className="crop-bars">
              {crop.series.map((row) => {
                const width = Math.max(6, (row.productionTonnes / maxBar) * 100);
                return (
                  <li key={row.year}>
                    <div className="crop-bar-meta">
                      <span className="year">{row.year}</span>
                      <span className="vals">
                        {formatTonnes(row.productionTonnes)} t
                        {!isBhuvan && (
                          <>
                            <span className="sep">·</span>
                            {formatHa(row.areaHa)} ha
                            <span className="sep">·</span>
                            {row.yieldKgHa.toLocaleString()} kg/ha
                          </>
                        )}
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
