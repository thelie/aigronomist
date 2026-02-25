import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { CreateFieldModal } from "@/components/map/CreateFieldModal";
import type { Farm, GeoJSONPolygon } from "@/lib/api";

const farms: Farm[] = [
  { id: "farm-1", name: "North Farm", org_id: "org-1", created_at: "2026-01-01T00:00:00Z" },
];

const polygon: GeoJSONPolygon = {
  type: "Polygon",
  coordinates: [[[30.5, 50.5], [30.51, 50.5], [30.51, 50.51], [30.5, 50.5]]],
};

describe("CreateFieldModal", () => {
  it("renders when open=true", () => {
    render(
      <CreateFieldModal
        open={true}
        farms={farms}
        drawnPolygon={polygon}
        onSave={vi.fn()}
        onCancel={vi.fn()}
      />,
    );
    expect(screen.getByText("Save New Field")).toBeInTheDocument();
  });

  it("does not render when open=false", () => {
    render(
      <CreateFieldModal
        open={false}
        farms={farms}
        drawnPolygon={polygon}
        onSave={vi.fn()}
        onCancel={vi.fn()}
      />,
    );
    expect(screen.queryByText("Save New Field")).not.toBeInTheDocument();
  });

  it("shows validation error if name is empty on save", async () => {
    render(
      <CreateFieldModal
        open={true}
        farms={farms}
        drawnPolygon={polygon}
        onSave={vi.fn()}
        onCancel={vi.fn()}
      />,
    );
    await userEvent.click(screen.getByText("Save field"));
    expect(await screen.findByText("Field name is required")).toBeInTheDocument();
  });

  it("calls onSave with correct data", async () => {
    const onSave = vi.fn().mockResolvedValue(undefined);
    render(
      <CreateFieldModal
        open={true}
        farms={farms}
        drawnPolygon={polygon}
        onSave={onSave}
        onCancel={vi.fn()}
      />,
    );
    await userEvent.type(screen.getByLabelText(/field name/i), "East Plot");
    await userEvent.type(screen.getByLabelText(/crop type/i), "corn");
    await userEvent.click(screen.getByText("Save field"));

    await waitFor(() => {
      expect(onSave).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "East Plot",
          cropType: "corn",
          farmId: "farm-1",
          geojson: polygon,
        }),
      );
    });
  });

  it("calls onCancel when Cancel is clicked", async () => {
    const onCancel = vi.fn();
    render(
      <CreateFieldModal
        open={true}
        farms={farms}
        drawnPolygon={null}
        onSave={vi.fn()}
        onCancel={onCancel}
      />,
    );
    await userEvent.click(screen.getByText("Cancel"));
    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("shows error message when onSave rejects", async () => {
    const onSave = vi.fn().mockRejectedValue(new Error("Network error"));
    render(
      <CreateFieldModal
        open={true}
        farms={farms}
        drawnPolygon={null}
        onSave={onSave}
        onCancel={vi.fn()}
      />,
    );
    await userEvent.type(screen.getByLabelText(/field name/i), "My Field");
    await userEvent.click(screen.getByText("Save field"));
    expect(await screen.findByText("Network error")).toBeInTheDocument();
  });
});
