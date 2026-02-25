import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import NdviChart from "@/components/dashboard/NdviChart";
import YieldForecastCard from "@/components/dashboard/YieldForecastCard";
import WeatherWidget from "@/components/dashboard/WeatherWidget";
import PrescriptionCard from "@/components/dashboard/PrescriptionCard";
import FieldSelector from "@/components/dashboard/FieldSelector";

// ---- NdviChart ----

describe("NdviChart", () => {
  it("shows empty state when no observations", () => {
    render(<NdviChart observations={[]} />);
    expect(screen.getByTestId("ndvi-chart-empty")).toBeInTheDocument();
  });

  it("renders chart container when observations provided", () => {
    const obs = [
      { date: "2026-04-01", ndvi_mean: 0.45, ndvi_std: 0.02, ndwi_mean: -0.1, cloud_cover_pct: 5 },
      { date: "2026-04-15", ndvi_mean: 0.65, ndvi_std: 0.03, ndwi_mean: 0.0, cloud_cover_pct: 8 },
    ];
    render(<NdviChart observations={obs} />);
    expect(screen.getByTestId("ndvi-chart")).toBeInTheDocument();
  });
});

// ---- YieldForecastCard ----

describe("YieldForecastCard", () => {
  it("shows empty state when no prediction", () => {
    render(<YieldForecastCard prediction={null} />);
    expect(screen.getByTestId("yield-card-empty")).toBeInTheDocument();
  });

  it("shows prediction values when provided", () => {
    const prediction = {
      id: "p1",
      field_id: "f1",
      predicted_at: "2026-05-01T12:00:00",
      predicted_yield_t_ha: 6.3,
      confidence_low: 5.6,
      confidence_high: 7.0,
      features_json: null,
    };
    render(<YieldForecastCard prediction={prediction} />);
    expect(screen.getByTestId("yield-card")).toBeInTheDocument();
    expect(screen.getByText(/6\.3/)).toBeInTheDocument();
    expect(screen.getByText(/5\.6.*7\.0/)).toBeInTheDocument();
  });

  it("shows empty state when predicted_yield is null", () => {
    const prediction = {
      id: "p1",
      field_id: "f1",
      predicted_at: "2026-05-01T12:00:00",
      predicted_yield_t_ha: null,
      confidence_low: null,
      confidence_high: null,
      features_json: null,
    };
    render(<YieldForecastCard prediction={prediction} />);
    expect(screen.getByTestId("yield-card-empty")).toBeInTheDocument();
  });
});

// ---- WeatherWidget ----

describe("WeatherWidget", () => {
  it("shows empty state when no entries", () => {
    render(<WeatherWidget entries={[]} />);
    expect(screen.getByTestId("weather-widget-empty")).toBeInTheDocument();
  });

  it("renders weather entries", () => {
    const entries = [
      { date: "2026-04-10", temp_max: 22.0, temp_min: 10.0, rainfall_mm: 3.5, eto_mm: 2.5, gdd: 6.0, is_forecast: false },
      { date: "2026-04-11", temp_max: 25.0, temp_min: 12.0, rainfall_mm: 0.0, eto_mm: 3.0, gdd: 8.5, is_forecast: false },
    ];
    render(<WeatherWidget entries={entries} />);
    expect(screen.getByTestId("weather-widget")).toBeInTheDocument();
    // Shows MM-DD format
    expect(screen.getByText("04-10")).toBeInTheDocument();
    expect(screen.getByText("04-11")).toBeInTheDocument();
  });

  it("marks forecast entries distinctly", () => {
    const entries = [
      { date: "2026-04-20", temp_max: 20.0, temp_min: 8.0, rainfall_mm: 5.0, eto_mm: 2.0, gdd: 4.0, is_forecast: true },
    ];
    render(<WeatherWidget entries={entries} />);
    expect(screen.getByText("fcst")).toBeInTheDocument();
  });
});

// ---- PrescriptionCard ----

describe("PrescriptionCard", () => {
  it("shows generate button when no prescription", () => {
    render(<PrescriptionCard prescription={null} />);
    expect(screen.getByTestId("prescription-card-empty")).toBeInTheDocument();
    expect(screen.getByTestId("generate-prescription-btn")).toBeInTheDocument();
  });

  it("calls onGenerate when generate button clicked", async () => {
    const user = userEvent.setup();
    const onGenerate = vi.fn();
    render(<PrescriptionCard prescription={null} onGenerate={onGenerate} />);
    await user.click(screen.getByTestId("generate-prescription-btn"));
    expect(onGenerate).toHaveBeenCalledOnce();
  });

  it("shows prescription content when provided", () => {
    const prescription = {
      id: "rx1",
      field_id: "f1",
      created_at: "2026-05-01T12:00:00",
      content_md: "## Summary\nThe field looks healthy.",
      model_used: "claude-sonnet-4-6",
      prompt_tokens: 400,
      completion_tokens: 100,
    };
    render(<PrescriptionCard prescription={prescription} />);
    expect(screen.getByTestId("prescription-card")).toBeInTheDocument();
    expect(screen.getByTestId("prescription-content")).toBeInTheDocument();
    expect(screen.getByText(/healthy/)).toBeInTheDocument();
  });

  it("disables generate button while generating", () => {
    render(<PrescriptionCard prescription={null} generating={true} />);
    const btn = screen.getByTestId("generate-prescription-btn");
    expect(btn).toBeDisabled();
    expect(btn).toHaveTextContent("Generating…");
  });
});

// ---- FieldSelector ----

describe("FieldSelector", () => {
  const farms = [{ id: "farm1", name: "Test Farm", org_id: "org1", created_at: "2026-01-01" }];
  const fields = [
    { id: "field1", name: "North Block", farm_id: "farm1", area_ha: 10, crop_type: "wheat", planting_date: null, created_at: "2026-01-01", geojson: null },
    { id: "field2", name: "South Block", farm_id: "farm1", area_ha: 8, crop_type: "corn", planting_date: null, created_at: "2026-01-01", geojson: null },
  ];

  it("shows empty state when no fields", () => {
    render(<FieldSelector farms={[]} fields={[]} selectedFieldId={null} onSelect={vi.fn()} />);
    expect(screen.getByTestId("field-selector-empty")).toBeInTheDocument();
  });

  it("renders field buttons", () => {
    render(
      <FieldSelector farms={farms} fields={fields} selectedFieldId={null} onSelect={vi.fn()} />,
    );
    expect(screen.getByTestId("field-selector")).toBeInTheDocument();
    expect(screen.getByText(/North Block/)).toBeInTheDocument();
    expect(screen.getByText(/South Block/)).toBeInTheDocument();
  });

  it("calls onSelect with field id on click", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(
      <FieldSelector farms={farms} fields={fields} selectedFieldId={null} onSelect={onSelect} />,
    );
    await user.click(screen.getByTestId("field-btn-field1"));
    expect(onSelect).toHaveBeenCalledWith("field1");
  });

  it("highlights selected field", () => {
    render(
      <FieldSelector farms={farms} fields={fields} selectedFieldId="field1" onSelect={vi.fn()} />,
    );
    const btn = screen.getByTestId("field-btn-field1");
    expect(btn.className).toContain("bg-green-600");
  });
});
