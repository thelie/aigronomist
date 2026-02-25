import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { FieldPopup } from "@/components/map/FieldPopup";
import type { Field } from "@/lib/api";

const baseField: Field = {
  id: "f1",
  name: "West Block",
  farm_id: "farm1",
  area_ha: 12.5,
  crop_type: "wheat",
  planting_date: "2026-03-01",
  created_at: "2026-02-24T00:00:00Z",
  geojson: null,
};

describe("FieldPopup", () => {
  it("renders field name", () => {
    render(<FieldPopup field={baseField} onClose={vi.fn()} />);
    expect(screen.getByText("West Block")).toBeInTheDocument();
  });

  it("renders crop type badge", () => {
    render(<FieldPopup field={baseField} onClose={vi.fn()} />);
    expect(screen.getByText("wheat")).toBeInTheDocument();
  });

  it("renders area in ha", () => {
    render(<FieldPopup field={baseField} onClose={vi.fn()} />);
    expect(screen.getByText("12.50 ha")).toBeInTheDocument();
  });

  it("renders planting date", () => {
    render(<FieldPopup field={baseField} onClose={vi.fn()} />);
    expect(screen.getByText("2026-03-01")).toBeInTheDocument();
  });

  it("calls onClose when close button clicked", async () => {
    const onClose = vi.fn();
    render(<FieldPopup field={baseField} onClose={onClose} />);
    await userEvent.click(screen.getByLabelText("Close"));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("does not render crop badge when crop_type is null", () => {
    const field = { ...baseField, crop_type: null };
    render(<FieldPopup field={field} onClose={vi.fn()} />);
    expect(screen.queryByText("wheat")).not.toBeInTheDocument();
  });

  it("does not render area when area_ha is null", () => {
    const field = { ...baseField, area_ha: null };
    render(<FieldPopup field={field} onClose={vi.fn()} />);
    expect(screen.queryByText(/ha/)).not.toBeInTheDocument();
  });
});
