// Minimal Leaflet mock for jsdom tests
// Uses real classes so `new L.FeatureGroup()` and `new L.Control.Draw()` work

class FeatureGroupMock {
  addLayer = vi.fn();
  clearLayers = vi.fn();
  getLayers = vi.fn(() => []);
}

class DrawControlMock {
  addTo = vi.fn();
}

const L: any = {
  map: vi.fn(() => ({
    setView: vi.fn().mockReturnThis(),
    addLayer: vi.fn(),
    removeLayer: vi.fn(),
    on: vi.fn(),
    off: vi.fn(),
    addControl: vi.fn(),
    removeControl: vi.fn(),
  })),
  tileLayer: vi.fn(() => ({ addTo: vi.fn() })),
  geoJSON: vi.fn(() => ({ addTo: vi.fn(), on: vi.fn() })),
  Icon: {
    Default: {
      prototype: {},
      mergeOptions: vi.fn(),
    },
  },
  FeatureGroup: FeatureGroupMock,
  Control: {
    Draw: DrawControlMock,
  },
  Draw: {
    Event: { CREATED: "draw:created" },
  },
};

export default L;
export const map = L.map;
export const tileLayer = L.tileLayer;
export const geoJSON = L.geoJSON;
export const Icon = L.Icon;
export const FeatureGroup = FeatureGroupMock;
export const Control = L.Control;
// Named exports needed when DrawControl does import("leaflet").then((L) => L.Draw...)
export const Draw = { Event: { CREATED: "draw:created" } };
