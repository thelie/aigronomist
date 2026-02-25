"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import type { NdviObservation } from "@/lib/api";

interface Props {
  observations: NdviObservation[];
}

export default function NdviChart({ observations }: Props) {
  if (observations.length === 0) {
    return (
      <div
        data-testid="ndvi-chart-empty"
        className="flex h-48 items-center justify-center text-sm text-gray-400"
      >
        No satellite data yet. Trigger a refresh to fetch NDVI.
      </div>
    );
  }

  const data = observations.map((o) => ({
    date: o.date,
    ndvi: o.ndvi_mean !== null ? +o.ndvi_mean.toFixed(3) : null,
    ndwi: o.ndwi_mean !== null ? +o.ndwi_mean.toFixed(3) : null,
  }));

  return (
    <div data-testid="ndvi-chart" className="h-48 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, right: 8, bottom: 4, left: -8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11 }}
            tickFormatter={(d: string) => d.slice(5)} // show MM-DD
          />
          <YAxis domain={[-1, 1]} tick={{ fontSize: 11 }} />
          <Tooltip
            formatter={(value, name) => [
              typeof value === "number" ? value.toFixed(3) : String(value ?? "n/a"),
              String(name).toUpperCase(),
            ]}
          />
          <Legend />
          <Line
            type="monotone"
            dataKey="ndvi"
            stroke="#16a34a"
            strokeWidth={2}
            dot={false}
            name="NDVI"
          />
          <Line
            type="monotone"
            dataKey="ndwi"
            stroke="#2563eb"
            strokeWidth={2}
            dot={false}
            name="NDWI"
            strokeDasharray="4 2"
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
