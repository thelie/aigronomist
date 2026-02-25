// Mock react-leaflet for jsdom tests — renders plain divs instead of real map
import React from "react";

export const MapContainer = ({ children, ...props }: any) => (
  <div data-testid="map-container" {...props}>{children}</div>
);
export const TileLayer = () => null;
export const GeoJSON = ({ children, eventHandlers, ...props }: any) => (
  <div data-testid="geojson-layer" onClick={eventHandlers?.click} {...props}>
    {children}
  </div>
);
export const Popup = ({ children, onClose }: any) => (
  <div data-testid="map-popup">{children}</div>
);
export const useMap = () => ({
  addLayer: vi.fn(),
  removeLayer: vi.fn(),
  addControl: vi.fn(),
  removeControl: vi.fn(),
  on: vi.fn(),
  off: vi.fn(),
});
