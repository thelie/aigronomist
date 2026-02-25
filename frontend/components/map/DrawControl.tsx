"use client";

import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import type { GeoJSONPolygon } from "@/lib/api";

interface Props {
  onPolygonDrawn: (geojson: GeoJSONPolygon) => void;
}

/**
 * Integrates leaflet-draw into a react-leaflet MapContainer.
 * Emits a GeoJSON Polygon when the user finishes drawing.
 */
export function DrawControl({ onPolygonDrawn }: Props) {
  const map = useMap();
  const drawControlRef = useRef<any>(null);
  const drawnLayersRef = useRef<any>(null);

  useEffect(() => {
    // Dynamic import to avoid SSR issues (leaflet-draw touches window)
    let cleanup: (() => void) | undefined;

    import("leaflet").then((L) => {
      import("leaflet-draw").then(() => {
        if (drawControlRef.current) return; // already initialised

        const drawnItems = new (L as any).FeatureGroup();
        drawnLayersRef.current = drawnItems;
        map.addLayer(drawnItems);

        const drawControl = new (L as any).Control.Draw({
          draw: {
            polygon: {
              allowIntersection: false,
              showArea: true,
            },
            polyline: false,
            circle: false,
            circlemarker: false,
            rectangle: false,
            marker: false,
          },
          edit: {
            featureGroup: drawnItems,
          },
        });

        map.addControl(drawControl);
        drawControlRef.current = drawControl;

        const handleCreated = (e: any) => {
          drawnItems.clearLayers();
          drawnItems.addLayer(e.layer);
          const geojson = e.layer.toGeoJSON().geometry as GeoJSONPolygon;
          onPolygonDrawn(geojson);
        };

        map.on((L as any).Draw.Event.CREATED, handleCreated);

        cleanup = () => {
          map.off((L as any).Draw.Event.CREATED, handleCreated);
          if (drawControlRef.current) {
            map.removeControl(drawControlRef.current);
            drawControlRef.current = null;
          }
          if (drawnLayersRef.current) {
            map.removeLayer(drawnLayersRef.current);
            drawnLayersRef.current = null;
          }
        };
      });
    });

    return () => cleanup?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map]);

  return null;
}
