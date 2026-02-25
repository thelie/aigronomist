"use client";

import dynamic from "next/dynamic";
import { useState, useEffect, useCallback } from "react";
import { useSession } from "next-auth/react";
import { farmsApi, fieldsApi } from "@/lib/api";
import type { Farm, Field, GeoJSONPolygon } from "@/lib/api";
import { CreateFieldModal } from "@/components/map/CreateFieldModal";

// Leaflet must not render on the server
const FieldMap = dynamic(
  () => import("@/components/map/FieldMap").then((m) => m.FieldMap),
  { ssr: false, loading: () => <div className="h-full w-full bg-gray-100" /> },
);

export default function MapPage() {
  const { data: session } = useSession();
  const token = (session as any)?.accessToken as string | undefined;

  const [farms, setFarms] = useState<Farm[]>([]);
  const [fields, setFields] = useState<Field[]>([]);
  const [drawnPolygon, setDrawnPolygon] = useState<GeoJSONPolygon | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [loading, setLoading] = useState(true);

  // Fetch all farms and their fields
  const refresh = useCallback(async () => {
    if (!token) return;
    try {
      const farmList = await farmsApi.list(token);
      setFarms(farmList);
      const allFields = await Promise.all(
        farmList.map((f) => fieldsApi.list(token, f.id)),
      );
      setFields(allFields.flat());
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  function handlePolygonDrawn(geojson: GeoJSONPolygon) {
    setDrawnPolygon(geojson);
    if (farms.length === 0) {
      alert("Create a farm first before adding fields.");
      return;
    }
    setModalOpen(true);
  }

  async function handleSaveField(data: {
    farmId: string;
    name: string;
    cropType: string;
    plantingDate: string;
    geojson: GeoJSONPolygon | null;
  }) {
    if (!token) return;
    await fieldsApi.create(token, data.farmId, {
      name: data.name,
      geojson: data.geojson ?? undefined,
      crop_type: data.cropType || undefined,
      planting_date: data.plantingDate || undefined,
    });
    setModalOpen(false);
    setDrawnPolygon(null);
    await refresh();
  }

  return (
    <div className="relative h-full w-full" data-testid="map-page">
      {loading ? (
        <div className="flex h-full items-center justify-center text-gray-500">
          Loading fields…
        </div>
      ) : (
        <FieldMap
          farms={farms}
          fields={fields}
          onPolygonDrawn={handlePolygonDrawn}
        />
      )}

      <CreateFieldModal
        open={modalOpen}
        farms={farms}
        drawnPolygon={drawnPolygon}
        onSave={handleSaveField}
        onCancel={() => {
          setModalOpen(false);
          setDrawnPolygon(null);
        }}
      />
    </div>
  );
}
