"use client";

import { useEffect, useState } from "react";
import { MapContainer, TileLayer, GeoJSON, Popup } from "react-leaflet";
import type { LatLngExpression } from "leaflet";
import { DrawControl } from "./DrawControl";
import { FieldPopup } from "./FieldPopup";
import type { Farm, Field, GeoJSONPolygon } from "@/lib/api";

// Leaflet CSS must be imported client-side
import "leaflet/dist/leaflet.css";
import "leaflet-draw/dist/leaflet.draw.css";

interface Props {
  farms: Farm[];
  fields: Field[];
  onPolygonDrawn: (geojson: GeoJSONPolygon) => void;
  onFieldsRefresh?: () => void;
}

const DEFAULT_CENTER: LatLngExpression = [48.5, 31.5]; // Ukraine centre
const DEFAULT_ZOOM = 6;

function ndviColor(field: Field): string {
  // Placeholder coloring by crop type until real NDVI data available
  if (!field.crop_type) return "#94a3b8"; // gray
  return "#22c55e"; // green
}

export function FieldMap({ farms, fields, onPolygonDrawn }: Props) {
  const [activeField, setActiveField] = useState<Field | null>(null);

  // Fix Leaflet's default icon paths broken by webpack bundling (side effect only)
  useEffect(() => {
    import("leaflet").then((L) => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      delete (L.Icon.Default.prototype as any)._getIconUrl;
      L.Icon.Default.mergeOptions({
        iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
        iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
        shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
      });
    });
  }, []);

  return (
    <MapContainer
      center={DEFAULT_CENTER}
      zoom={DEFAULT_ZOOM}
      className="h-full w-full"
      data-testid="map-container"
    >
      <TileLayer
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
      />

      <DrawControl onPolygonDrawn={onPolygonDrawn} />

      {fields.map((field) =>
        field.geojson ? (
          <GeoJSON
            key={field.id}
            data={field.geojson as any}
            style={{
              color: ndviColor(field),
              weight: 2,
              fillOpacity: 0.25,
            }}
            eventHandlers={{
              click: () => setActiveField(field),
            }}
          >
            {activeField?.id === field.id && (
              <Popup
                eventHandlers={{ popupclose: () => setActiveField(null) }}
              >
                <FieldPopup
                  field={field}
                  onClose={() => setActiveField(null)}
                />
              </Popup>
            )}
          </GeoJSON>
        ) : null
      )}
    </MapContainer>
  );
}
