"""
Claude API prescription generation service.

Generates agronomic prescriptions in Markdown format based on field data
(NDVI trends, weather, soil, yield prediction).
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any

import anthropic

from app.config import settings

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """\
You are an expert agronomist advisor. Given field data, generate a concise, actionable
prescription in Markdown format. Structure your response as:

## Summary
One-paragraph overview of the field's current condition and outlook.

## Priority Actions
Numbered list of the 3-5 most important actions to take, ordered by urgency.
Each action should include: what to do, when to do it, and why.

## Risk Assessment
Brief assessment of key risks (weather, pests, yield shortfall) with severity (Low/Medium/High).

## Yield Outlook
Expected yield range and factors driving the forecast.

Be specific, practical, and data-driven. Use metric units throughout.
"""


def _format_field_context(
    field_name: str,
    crop_type: str | None,
    planting_date: date | None,
    area_ha: float | None,
    ndvi_observations: list[dict],
    weather_summary: dict,
    soil: dict | None,
    yield_prediction: dict | None,
) -> str:
    """Build the user message with field data for Claude."""
    lines = [f"**Field**: {field_name}"]

    if crop_type:
        lines.append(f"**Crop**: {crop_type.title()}")
    if planting_date:
        days_in = (date.today() - planting_date).days
        lines.append(f"**Planting date**: {planting_date} ({days_in} days ago)")
    if area_ha:
        lines.append(f"**Area**: {area_ha:.1f} ha")

    lines.append("")

    # NDVI summary
    if ndvi_observations:
        latest = ndvi_observations[-1]
        oldest = ndvi_observations[0]
        lines.append(f"**NDVI data** ({len(ndvi_observations)} observations):")
        lines.append(f"  - Latest ({latest['date']}): NDVI={latest.get('ndvi_mean', 'n/a'):.3f}")
        lines.append(f"  - Earliest ({oldest['date']}): NDVI={oldest.get('ndvi_mean', 'n/a'):.3f}")
        ndvi_vals = [o["ndvi_mean"] for o in ndvi_observations if o.get("ndvi_mean") is not None]
        if len(ndvi_vals) >= 2:
            trend = "improving" if ndvi_vals[-1] > ndvi_vals[0] else "declining"
            lines.append(f"  - Trend: {trend} (Δ{ndvi_vals[-1] - ndvi_vals[0]:+.3f})")
        if latest.get("ndwi_mean") is not None:
            lines.append(f"  - Latest NDWI: {latest['ndwi_mean']:.3f} (water stress indicator)")
    else:
        lines.append("**NDVI data**: No satellite observations available yet.")

    lines.append("")

    # Weather summary
    lines.append("**Weather (recent 30 days)**:")
    lines.append(f"  - Cumulative rainfall: {weather_summary.get('rainfall_mm', 0):.0f} mm")
    lines.append(f"  - Cumulative ETo: {weather_summary.get('eto_mm', 0):.0f} mm")
    lines.append(f"  - Water balance: {weather_summary.get('water_balance_mm', 0):.0f} mm "
                 f"(rainfall − ETo)")
    lines.append(f"  - Avg daily GDD: {weather_summary.get('gdd_avg', 0):.1f}°C·day")

    if weather_summary.get("forecast"):
        lines.append(f"  - 7-day forecast rainfall: "
                     f"{weather_summary['forecast'].get('rainfall_7d', 0):.0f} mm")

    lines.append("")

    # Soil
    if soil:
        lines.append("**Soil profile (0–30 cm)**:")
        if soil.get("ph_h2o"):
            lines.append(f"  - pH (H₂O): {soil['ph_h2o']:.1f}")
        if soil.get("organic_carbon_g_kg"):
            lines.append(f"  - Organic carbon: {soil['organic_carbon_g_kg']:.1f} g/kg")
        if soil.get("clay_pct"):
            lines.append(f"  - Clay: {soil['clay_pct']:.0f}%")
        if soil.get("field_capacity_vol_pct"):
            lines.append(f"  - Field capacity: {soil['field_capacity_vol_pct']:.1f}% vol.")
    else:
        lines.append("**Soil profile**: Not yet available.")

    lines.append("")

    # Yield prediction
    if yield_prediction and yield_prediction.get("predicted_yield_t_ha") is not None:
        low = yield_prediction.get("confidence_low", "?")
        high = yield_prediction.get("confidence_high", "?")
        pred = yield_prediction["predicted_yield_t_ha"]
        lines.append(f"**Yield forecast**: {pred:.1f} t/ha (90% CI: {low:.1f}–{high:.1f} t/ha)")
    else:
        lines.append("**Yield forecast**: Not yet available (insufficient data).")

    return "\n".join(lines)


def _compute_weather_summary(weather_snapshots: list[dict]) -> dict:
    """Aggregate weather data for the prescription context."""
    from datetime import date, timedelta
    today = date.today()
    thirty_days_ago = today - timedelta(days=30)
    seven_days_ahead = today + timedelta(days=7)

    historical = [
        s for s in weather_snapshots
        if not s.get("is_forecast", False)
        and date.fromisoformat(s["date"]) >= thirty_days_ago
    ]
    forecast = [
        s for s in weather_snapshots
        if s.get("is_forecast", False)
        and date.fromisoformat(s["date"]) <= seven_days_ahead
    ]

    rainfall_mm = sum(s.get("rainfall_mm") or 0 for s in historical)
    eto_mm = sum(s.get("eto_mm") or 0 for s in historical)
    gdd_vals = [s.get("gdd") or 0 for s in historical if s.get("gdd") is not None]
    gdd_avg = sum(gdd_vals) / len(gdd_vals) if gdd_vals else 0

    forecast_rain = sum(s.get("rainfall_mm") or 0 for s in forecast)

    return {
        "rainfall_mm": rainfall_mm,
        "eto_mm": eto_mm,
        "water_balance_mm": rainfall_mm - eto_mm,
        "gdd_avg": gdd_avg,
        "forecast": {"rainfall_7d": forecast_rain},
    }


def generate_prescription(
    field_name: str,
    crop_type: str | None,
    planting_date: date | None,
    area_ha: float | None,
    ndvi_observations: list[dict],
    weather_snapshots: list[dict],
    soil: dict | None,
    yield_prediction: dict | None,
) -> dict[str, Any]:
    """
    Call Claude API to generate an agronomic prescription.

    Returns:
        {"content_md": str, "model_used": str, "prompt_tokens": int, "completion_tokens": int}
    """
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    weather_summary = _compute_weather_summary(weather_snapshots)

    user_message = _format_field_context(
        field_name=field_name,
        crop_type=crop_type,
        planting_date=planting_date,
        area_ha=area_ha,
        ndvi_observations=ndvi_observations,
        weather_summary=weather_summary,
        soil=soil,
        yield_prediction=yield_prediction,
    )

    logger.info("Generating prescription for field '%s' using %s", field_name, MODEL)

    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    content_md = response.content[0].text
    usage = response.usage

    return {
        "content_md": content_md,
        "model_used": MODEL,
        "prompt_tokens": usage.input_tokens,
        "completion_tokens": usage.output_tokens,
    }
