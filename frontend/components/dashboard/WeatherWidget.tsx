"use client";

import type { WeatherEntry } from "@/lib/api";

interface Props {
  entries: WeatherEntry[];
}

const DAYS_TO_SHOW = 7;

export default function WeatherWidget({ entries }: Props) {
  if (entries.length === 0) {
    return (
      <div
        data-testid="weather-widget-empty"
        className="rounded-lg border bg-white p-4 text-sm text-gray-400"
      >
        No weather data yet.
      </div>
    );
  }

  // Show most recent 7 days (historical + forecast)
  const recent = entries.slice(-DAYS_TO_SHOW);

  return (
    <div data-testid="weather-widget" className="rounded-lg border bg-white p-4">
      <p className="mb-3 text-xs font-medium text-gray-500 uppercase tracking-wide">
        Weather (last {DAYS_TO_SHOW} days)
      </p>
      <div className="grid grid-cols-7 gap-1 text-center text-xs">
        {recent.map((entry) => (
          <div
            key={entry.date}
            className={`rounded p-1 ${entry.is_forecast ? "bg-blue-50" : "bg-gray-50"}`}
          >
            <p className="font-medium text-gray-600">{entry.date.slice(5)}</p>
            {entry.temp_max !== null && (
              <p className="text-orange-500">{Math.round(entry.temp_max)}°</p>
            )}
            {entry.temp_min !== null && (
              <p className="text-blue-400">{Math.round(entry.temp_min)}°</p>
            )}
            {entry.rainfall_mm !== null && entry.rainfall_mm > 0 && (
              <p className="text-blue-600">{entry.rainfall_mm.toFixed(0)}mm</p>
            )}
            {entry.is_forecast && (
              <p className="text-gray-400 text-[10px]">fcst</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
