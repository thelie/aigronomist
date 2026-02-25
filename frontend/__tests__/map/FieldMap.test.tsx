import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { FieldMap } from "@/components/map/FieldMap";
import type { Farm, Field, GeoJSONPolygon } from "@/lib/api";

// react-leaflet and leaflet are mocked via __mocks__

const farms: Farm[] = [
  { id: "f1", name: "Test Farm", org_id: "o1", created_at: "2026-01-01T00:00:00Z" },
];

const polygon: GeoJSONPolygon = {
  type: "Polygon",
  coordinates: [[[30.5, 50.5], [30.51, 50.5], [30.51, 50.51], [30.5, 50.51], [30.5, 50.5]]],
};

const fields: Field[] = [
  {
    id: "field-1",
    name: "Block A",
    farm_id: "f1",
    area_ha: 5.2,
    crop_type: "wheat",
    planting_date: null,
    created_at: "2026-01-01T00:00:00Z",
    geojson: polygon,
  },
];

describe("FieldMap", () => {
  it("renders map container", () => {
    render(
      <FieldMap
        farms={farms}
        fields={[]}
        onPolygonDrawn={vi.fn()}
      />,
    );
    expect(screen.getByTestId("map-container")).toBeInTheDocument();
  });

  it("renders a GeoJSON layer for each field with geometry", () => {
    render(
      <FieldMap
        farms={farms}
        fields={fields}
        onPolygonDrawn={vi.fn()}
      />,
    );
    expect(screen.getAllByTestId("geojson-layer")).toHaveLength(1);
  });

  it("does not render GeoJSON layer for fields without geometry", () => {
    const noGeoFields: Field[] = [{ ...fields[0], geojson: null }];
    render(
      <FieldMap
        farms={farms}
        fields={noGeoFields}
        onPolygonDrawn={vi.fn()}
      />,
    );
    expect(screen.queryByTestId("geojson-layer")).not.toBeInTheDocument();
  });

  it("shows FieldPopup when field layer is clicked", async () => {
    render(
      <FieldMap
        farms={farms}
        fields={fields}
        onPolygonDrawn={vi.fn()}
      />,
    );
    await userEvent.click(screen.getByTestId("geojson-layer"));
    expect(screen.getByText("Block A")).toBeInTheDocument();
  });
});
