"""
SoilGrids v2 REST API service.

Fetches soil properties (pH, OC, texture) for a lat/lon point at 0–30 cm depth.
"""
from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)

SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"

# Properties to request (at 0-30 cm depth)
SOIL_PROPERTIES = ["phh2o", "ocd", "clay", "sand", "silt"]
DEPTH_LABEL = "0-30cm"


def _mean_value(layers: list[dict], property_name: str) -> float | None:
    """Extract mean value for the given property at 0-30cm from SoilGrids response."""
    for layer in layers:
        if layer.get("name") != property_name:
            continue
        for depth in layer.get("depths", []):
            if depth.get("label") == DEPTH_LABEL:
                values = depth.get("values", {})
                mean = values.get("mean")
                if mean is not None:
                    return float(mean)
    return None


def _estimate_field_capacity(clay_pct: float | None, sand_pct: float | None) -> float | None:
    """
    Approximate volumetric field capacity (%) using a simple pedotransfer function.
    Based on Saxton & Rawls (2006) simplified form.
    """
    if clay_pct is None or sand_pct is None:
        return None
    # Simple linear approximation: FC ≈ 0.299 - 0.251*sand + 0.195*clay (fraction form, then *100)
    sand_frac = sand_pct / 100.0
    clay_frac = clay_pct / 100.0
    fc = 0.299 - 0.251 * sand_frac + 0.195 * clay_frac
    return round(max(0.0, min(1.0, fc)) * 100.0, 2)


def fetch_soil_profile(lat: float, lon: float) -> dict:
    """
    Fetch soil properties from SoilGrids v2 for a given lat/lon.

    Returns a dict with keys:
        ph_h2o, organic_carbon_g_kg, clay_pct, sand_pct, silt_pct, field_capacity_vol_pct
    Values may be None if the API returns no data for the location.
    """
    params = {
        "lon": lon,
        "lat": lat,
        "property": SOIL_PROPERTIES,
        "depth": [DEPTH_LABEL],
        "value": ["mean"],
    }

    try:
        response = httpx.get(SOILGRIDS_URL, params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        logger.warning("SoilGrids request failed for (%.4f, %.4f): %s", lat, lon, exc)
        return {
            "ph_h2o": None,
            "organic_carbon_g_kg": None,
            "clay_pct": None,
            "sand_pct": None,
            "silt_pct": None,
            "field_capacity_vol_pct": None,
        }

    layers = data.get("properties", {}).get("layers", [])

    # SoilGrids units: phh2o * 10 (e.g. 65 = pH 6.5), ocd in dg/kg (= g/kg / 10 → multiply by 0.1 for g/kg)
    # clay, sand, silt in g/kg → divide by 10 for %
    ph_raw = _mean_value(layers, "phh2o")
    ocd_raw = _mean_value(layers, "ocd")
    clay_raw = _mean_value(layers, "clay")
    sand_raw = _mean_value(layers, "sand")
    silt_raw = _mean_value(layers, "silt")

    ph_h2o = round(ph_raw / 10.0, 2) if ph_raw is not None else None
    organic_carbon_g_kg = round(ocd_raw / 10.0, 2) if ocd_raw is not None else None
    clay_pct = round(clay_raw / 10.0, 1) if clay_raw is not None else None
    sand_pct = round(sand_raw / 10.0, 1) if sand_raw is not None else None
    silt_pct = round(silt_raw / 10.0, 1) if silt_raw is not None else None

    return {
        "ph_h2o": ph_h2o,
        "organic_carbon_g_kg": organic_carbon_g_kg,
        "clay_pct": clay_pct,
        "sand_pct": sand_pct,
        "silt_pct": silt_pct,
        "field_capacity_vol_pct": _estimate_field_capacity(clay_pct, sand_pct),
    }
