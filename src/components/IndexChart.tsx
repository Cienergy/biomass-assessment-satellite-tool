"use client";

import type { IndexPoint } from "@/lib/types";

type Props = {
  points: IndexPoint[];
};

const MIN_Y = -0.2;
const MAX_Y = 1.0;
const Y_TICKS = [1.0, 0.8, 0.6, 0.4, 0.2, 0.0, -0.2];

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

export function IndexChart({ points }: Props) {
  const width = 640;
  const height = 220;
  const padLeft = 44;
  const padRight = 8;
  const padTop = 8;
  const padBottom = 8;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const ndvi = seriesPath(points, "ndvi", plotW, plotH, MIN_Y, MAX_Y);
  const evi = seriesPath(points, "evi", plotW, plotH, MIN_Y, MAX_Y);
  const ndwi = seriesPath(points, "ndwi", plotW, plotH, MIN_Y, MAX_Y);

  const first = points[0]?.date ?? "—";
  const last = points[points.length - 1]?.date ?? "—";

  return (
    <div className="chart-card">
      <h3>How greenness changed over time</h3>
      <p>
        Plant cover, plant vigor, and moisture index (0–1 scale) from {first} to {last}
      </p>
      <svg
        className="chart"
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label="Plant health over time with Y-axis index values"
      >
        <text
          x={4}
          y={padTop + 10}
          className="chart-axis-unit"
        >
          index
        </text>
        {Y_TICKS.map((value) => {
          const yNorm = (value - MIN_Y) / (MAX_Y - MIN_Y);
          const y = padTop + (1 - yNorm) * plotH;
          return (
            <g key={value}>
              <line
                x1={padLeft}
                x2={padLeft + plotW}
                y1={y}
                y2={y}
                stroke="#d7e6db"
                strokeDasharray="4 6"
              />
              <text x={padLeft - 8} y={y + 4} textAnchor="end" className="chart-axis-label">
                {value.toFixed(1)}
              </text>
            </g>
          );
        })}
        <g transform={`translate(${padLeft}, ${padTop})`}>
          <path className="line ndvi" d={ndvi} />
          <path className="line evi" d={evi} />
          <path className="line ndwi" d={ndwi} />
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
