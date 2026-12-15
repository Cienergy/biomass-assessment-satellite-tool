"use client";

import type { IndexPoint } from "@/lib/types";

type Props = {
  points: IndexPoint[];
};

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
  const height = 200;
  const minY = -0.2;
  const maxY = 0.95;

  const ndvi = seriesPath(points, "ndvi", width, height, minY, maxY);
  const evi = seriesPath(points, "evi", width, height, minY, maxY);
  const ndwi = seriesPath(points, "ndwi", width, height, minY, maxY);

  const first = points[0]?.date ?? "—";
  const last = points[points.length - 1]?.date ?? "—";

  return (
    <div className="chart-card">
      <h3>How greenness changed over time</h3>
      <p>
        Plant cover, plant vigor, and moisture from {first} to {last}
      </p>
      <svg
        className="chart"
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
        role="img"
        aria-label="Plant health over time"
      >
        {[0.25, 0.5, 0.75].map((t) => (
          <line
            key={t}
            x1={0}
            x2={width}
            y1={height * (1 - t)}
            y2={height * (1 - t)}
            stroke="#d7e6db"
            strokeDasharray="4 6"
          />
        ))}
        <path className="line ndvi" d={ndvi} />
        <path className="line evi" d={evi} />
        <path className="line ndwi" d={ndwi} />
      </svg>
      <div className="legend">
        <span>
          <i style={{ background: "#1f6a4f" }} />
          Plant cover
        </span>
        <span>
          <i style={{ background: "#a56b3a" }} />
          Plant vigor
        </span>
        <span>
          <i style={{ background: "#2f6fed" }} />
          Moisture
        </span>
      </div>
    </div>
  );
}
