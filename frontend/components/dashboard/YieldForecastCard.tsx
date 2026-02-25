"use client";

import type { YieldPrediction } from "@/lib/api";

interface Props {
  prediction: YieldPrediction | null;
}

export default function YieldForecastCard({ prediction }: Props) {
  if (!prediction || prediction.predicted_yield_t_ha === null) {
    return (
      <div
        data-testid="yield-card-empty"
        className="rounded-lg border bg-white p-4 text-sm text-gray-400"
      >
        No yield forecast yet. Run a prediction to see results.
      </div>
    );
  }

  const { predicted_yield_t_ha, confidence_low, confidence_high, predicted_at } = prediction;

  return (
    <div data-testid="yield-card" className="rounded-lg border bg-white p-4">
      <p className="text-xs text-gray-500">Yield Forecast</p>
      <p className="mt-1 text-3xl font-bold text-green-700">
        {predicted_yield_t_ha.toFixed(1)}{" "}
        <span className="text-base font-normal text-gray-500">t/ha</span>
      </p>
      {confidence_low !== null && confidence_high !== null && (
        <p className="mt-1 text-sm text-gray-500">
          90% CI: {confidence_low.toFixed(1)} – {confidence_high.toFixed(1)} t/ha
        </p>
      )}
      <p className="mt-2 text-xs text-gray-400">
        Predicted {new Date(predicted_at).toLocaleDateString()}
      </p>
    </div>
  );
}
