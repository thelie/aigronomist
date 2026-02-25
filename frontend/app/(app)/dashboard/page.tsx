"use client";

import { useState, useEffect, useCallback } from "react";
import { useSession } from "next-auth/react";
import dynamic from "next/dynamic";

import FieldSelector from "@/components/dashboard/FieldSelector";
import YieldForecastCard from "@/components/dashboard/YieldForecastCard";
import WeatherWidget from "@/components/dashboard/WeatherWidget";
import PrescriptionCard from "@/components/dashboard/PrescriptionCard";

import {
  farmsApi,
  fieldsApi,
  dashboardApi,
  type Farm,
  type Field,
  type NdviObservation,
  type WeatherEntry,
  type YieldPrediction,
  type Prescription,
} from "@/lib/api";

// NdviChart uses recharts — safe to import normally (no SSR issues)
const NdviChart = dynamic(
  () => import("@/components/dashboard/NdviChart"),
  { ssr: false, loading: () => <div className="h-48 animate-pulse bg-gray-100 rounded" /> },
);

export default function DashboardPage() {
  const { data: session } = useSession();
  const token = (session as { accessToken?: string })?.accessToken ?? "";

  const [farms, setFarms] = useState<Farm[]>([]);
  const [fields, setFields] = useState<Field[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);

  const [ndvi, setNdvi] = useState<NdviObservation[]>([]);
  const [weather, setWeather] = useState<WeatherEntry[]>([]);
  const [prediction, setPrediction] = useState<YieldPrediction | null>(null);
  const [prescription, setPrescription] = useState<Prescription | null>(null);

  const [loading, setLoading] = useState(false);
  const [generatingRx, setGeneratingRx] = useState(false);

  // Load all farms and their fields on mount
  useEffect(() => {
    if (!token) return;
    farmsApi.list(token).then(async (farmList) => {
      setFarms(farmList);
      const allFields = (
        await Promise.all(farmList.map((f) => fieldsApi.list(token, f.id)))
      ).flat();
      setFields(allFields);
      if (allFields.length > 0 && !selectedFieldId) {
        setSelectedFieldId(allFields[0].id);
      }
    });
  }, [token]);

  // Load field-specific data when selection changes
  const loadFieldData = useCallback(
    async (fieldId: string) => {
      if (!token) return;
      setLoading(true);
      try {
        const [ndviData, wxData, predictions, prescriptions] = await Promise.allSettled([
          dashboardApi.getNdvi(token, fieldId),
          dashboardApi.getWeather(token, fieldId),
          dashboardApi.getPredictions(token, fieldId),
          dashboardApi.getPrescriptions(token, fieldId),
        ]);

        setNdvi(ndviData.status === "fulfilled" ? ndviData.value : []);
        setWeather(wxData.status === "fulfilled" ? wxData.value : []);
        setPrediction(
          predictions.status === "fulfilled" && predictions.value.length > 0
            ? predictions.value[0]
            : null,
        );
        setPrescription(
          prescriptions.status === "fulfilled" && prescriptions.value.length > 0
            ? prescriptions.value[0]
            : null,
        );
      } finally {
        setLoading(false);
      }
    },
    [token],
  );

  useEffect(() => {
    if (selectedFieldId) loadFieldData(selectedFieldId);
  }, [selectedFieldId, loadFieldData]);

  const handleGeneratePrescription = async () => {
    if (!selectedFieldId || !token) return;
    setGeneratingRx(true);
    try {
      await dashboardApi.triggerPrescription(token, selectedFieldId);
      // Poll isn't implemented here — instruct user to refresh
    } finally {
      setGeneratingRx(false);
    }
  };

  const selectedField = fields.find((f) => f.id === selectedFieldId) ?? null;

  return (
    <div className="flex h-full flex-col overflow-auto p-6 gap-6">
      {/* Field selector */}
      <section>
        <h2 className="text-sm font-medium text-gray-500 mb-2 uppercase tracking-wide">
          Select Field
        </h2>
        <FieldSelector
          farms={farms}
          fields={fields}
          selectedFieldId={selectedFieldId}
          onSelect={(id) => setSelectedFieldId(id)}
        />
      </section>

      {selectedField && (
        <>
          {/* Field header */}
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-semibold text-gray-800">
              {selectedField.name}
            </h1>
            {selectedField.crop_type && (
              <span className="rounded-full bg-green-100 px-2 py-0.5 text-xs text-green-700">
                {selectedField.crop_type}
              </span>
            )}
            {selectedField.area_ha && (
              <span className="text-sm text-gray-400">
                {selectedField.area_ha.toFixed(1)} ha
              </span>
            )}
          </div>

          {loading ? (
            <div className="grid gap-4 animate-pulse">
              <div className="h-48 bg-gray-100 rounded" />
              <div className="h-32 bg-gray-100 rounded" />
            </div>
          ) : (
            <div className="grid gap-4 lg:grid-cols-3">
              {/* Left column: NDVI chart + weather */}
              <div className="lg:col-span-2 flex flex-col gap-4">
                <section>
                  <h2 className="text-sm font-medium text-gray-500 mb-2 uppercase tracking-wide">
                    NDVI / NDWI Timeseries
                  </h2>
                  <div className="rounded-lg border bg-white p-4">
                    <NdviChart observations={ndvi} />
                  </div>
                </section>

                <section>
                  <h2 className="text-sm font-medium text-gray-500 mb-2 uppercase tracking-wide">
                    Weather
                  </h2>
                  <WeatherWidget entries={weather} />
                </section>
              </div>

              {/* Right column: yield + prescription */}
              <div className="flex flex-col gap-4">
                <section>
                  <h2 className="text-sm font-medium text-gray-500 mb-2 uppercase tracking-wide">
                    Yield Forecast
                  </h2>
                  <YieldForecastCard prediction={prediction} />
                </section>

                <section>
                  <h2 className="text-sm font-medium text-gray-500 mb-2 uppercase tracking-wide">
                    Prescription
                  </h2>
                  <PrescriptionCard
                    prescription={prescription}
                    onGenerate={handleGeneratePrescription}
                    generating={generatingRx}
                  />
                </section>
              </div>
            </div>
          )}
        </>
      )}

      {fields.length === 0 && !loading && (
        <div className="flex flex-col items-center justify-center h-64 text-gray-400">
          <p>No fields yet.</p>
          <a href="/map" className="mt-2 text-green-600 hover:underline">
            Go to the Map to draw your first field →
          </a>
        </div>
      )}
    </div>
  );
}
