"use client";

import type { IndexPoint } from "@/lib/types";

type Props = {
  points: IndexPoint[];
};

const MIN_Y = -0.4;
const MAX_Y = 1.0;
const Y_TICKS = [1.0, 0.8, 0.6, 0.4, 0.2, 0.0, -0.2, -0.4];

function seriesPath(
  points: IndexPoint[],
  key: keyof Pick<IndexPoint, "ndvi" | "evi" | "ndwi">,
  width: number,
  height: number,
  minY: number,
  maxY: number,
): string {
  if (!points.length) return "";
  return points
    .map((p, i) => {
      const x = points.length === 1 ? width / 2 : (i / (points.length - 1)) * width;
      const yNorm = (p[key] - minY) / (maxY - minY || 1);
      const y = height - yNorm * height;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

function formatTickDate(iso: string): string {
  if (!iso || iso.length < 10) return iso;
  const [, m, d] = iso.split("-");
  return `${d}/${m}`;
}

export function IndexChart({ points }: Props) {
  const width = 720;
  const height = 280;
  const padLeft = 52;
  const padRight = 16;
  const padTop = 28;
  const padBottom = 42;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const ndvi = seriesPath(points, "ndvi", plotW, plotH, MIN_Y, MAX_Y);
  const evi = seriesPath(points, "evi", plotW, plotH, MIN_Y, MAX_Y);
  const ndwi = seriesPath(points, "ndwi", plotW, plotH, MIN_Y, MAX_Y);

  const first = points[0]?.date ?? "—";
  const last = points[points.length - 1]?.date ?? "—";

  const xTickIndexes =
    points.length <= 1
      ? [0]
      : points.length <= 6
        ? points.map((_, i) => i)
        : [
            0,
            Math.floor((points.length - 1) / 3),
            Math.floor(((points.length - 1) * 2) / 3),
            points.length - 1,
          ];

  return (
    <div className="chart-card">
      <h3>How greenness changed</h3>
      <p>
        Time series of plant cover, plant vigor, and moisture index (0–1) from {first} to {last}
      </p>
      <svg
        className="chart"
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label="Greenness time series with dated X-axis and index Y-axis"
      >
        <text x={padLeft} y={16} className="chart-axis-unit">
          index (0–1)
        </text>
        <text
          x={padLeft + plotW / 2}
          y={height - 6}
          textAnchor="middle"
          className="chart-axis-unit"
        >
          date (dd/mm)
        </text>

        {/* plot frame */}
        <rect
          x={padLeft}
          y={padTop}
          width={plotW}
          height={plotH}
          fill="rgba(255,255,255,0.35)"
          stroke="#d7e6db"
        />

        {Y_TICKS.map((value) => {
          const yNorm = (value - MIN_Y) / (MAX_Y - MIN_Y);
          const y = padTop + (1 - yNorm) * plotH;
          return (
            <g key={`y-${value}`}>
              <line
                x1={padLeft}
                x2={padLeft + plotW}
                y1={y}
                y2={y}
                stroke="#d7e6db"
                strokeDasharray="4 6"
              />
              <line x1={padLeft - 4} x2={padLeft} y1={y} y2={y} stroke="#7a9084" />
              <text x={padLeft - 8} y={y + 4} textAnchor="end" className="chart-axis-label">
                {value.toFixed(1)}
              </text>
            </g>
          );
        })}

        {xTickIndexes.map((i) => {
          const x =
            points.length <= 1 ? padLeft + plotW / 2 : padLeft + (i / (points.length - 1)) * plotW;
          const label = formatTickDate(points[i]?.date ?? "");
          return (
            <g key={`x-${i}`}>
              <line
                x1={x}
                x2={x}
                y1={padTop}
                y2={padTop + plotH}
                stroke="#eef4ef"
              />
              <line
                x1={x}
                x2={x}
                y1={padTop + plotH}
                y2={padTop + plotH + 5}
                stroke="#7a9084"
              />
              <text
                x={x}
                y={padTop + plotH + 20}
                textAnchor="middle"
                className="chart-axis-label"
              >
                {label}
              </text>
            </g>
          );
        })}

        <g transform={`translate(${padLeft}, ${padTop})`}>
          <path className="line ndvi" d={ndvi} />
          <path className="line evi" d={evi} />
          <path className="line ndwi" d={ndwi} />
          {points.map((p, i) => {
            const x = points.length === 1 ? plotW / 2 : (i / (points.length - 1)) * plotW;
            const yFor = (v: number) => {
              const yNorm = (v - MIN_Y) / (MAX_Y - MIN_Y);
              return (1 - yNorm) * plotH;
            };
            return (
              <g key={p.date}>
                <circle cx={x} cy={yFor(p.ndvi)} r={2.4} fill="#1f6a4f" />
                <circle cx={x} cy={yFor(p.evi)} r={2.4} fill="#a56b3a" />
                <circle cx={x} cy={yFor(p.ndwi)} r={2.4} fill="#2f6fed" />
              </g>
            );
          })}
        </g>
      </svg>
      <div className="legend">
        <span>
          <i style={{ background: "#1f6a4f" }} />
          Plant cover (index)
        </span>
        <span>
          <i style={{ background: "#a56b3a" }} />
          Plant vigor (index)
        </span>
        <span>
          <i style={{ background: "#2f6fed" }} />
          Moisture (index)
        </span>
      </div>
    </div>
  );
}
