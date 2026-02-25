"""
Open-Meteo weather service.

Provides:
  - fetch_weather(): retrieves historical and forecast weather for a lat/lon
  - compute_gdd(): Growing Degree Days from daily max/min temperatures
  - centroid_from_wkt(): utility to get lat/lon centroid of a field polygon
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any

import httpx
from shapely import wkt as shapely_wkt

logger = logging.getLogger(__name__)

# Open-Meteo base URLs
OPENMETEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPENMETEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Variables to request from Open-Meteo
DAILY_VARS = "temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration"


def centroid_from_wkt(wkt_str: str) -> tuple[float, float]:
    """Return (latitude, longitude) centroid of a WKT polygon."""
    geom = shapely_wkt.loads(wkt_str)
    centroid = geom.centroid
    return centroid.y, centroid.x  # (lat, lon)


def compute_gdd(temp_max: float, temp_min: float, base_temp: float = 10.0) -> float:
    """
    Growing Degree Days for a single day.
    GDD = max(((T_max + T_min) / 2) - base_temp, 0)
    """
    avg = (temp_max + temp_min) / 2.0
    return max(avg - base_temp, 0.0)


def fetch_weather(
    lat: float,
    lon: float,
    date_from: date,
    date_to: date,
) -> list[dict[str, Any]]:
    """
    Fetch daily weather from Open-Meteo for the given location and date range.

    Returns a list of dicts, one per day:
        {"date": "YYYY-MM-DD", "temp_max": float, "temp_min": float,
         "rainfall_mm": float, "eto_mm": float, "gdd": float, "is_forecast": bool}

    Uses the archive API for past dates and the forecast API for future dates.
    Both APIs can be queried simultaneously by providing the full range to each
    and merging — but Open-Meteo's archive only returns up to yesterday, and
    forecast from today forward. We use the forecast API with past_days for
    simplicity (it covers both recent history and 16-day forecast).
    """
    today = date.today()
    days_back = (today - date_from).days

    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": DAILY_VARS,
        "timezone": "UTC",
        "start_date": date_from.isoformat(),
        "end_date": date_to.isoformat(),
    }

    # Choose API: archive for historical-only requests, forecast (with past_days) otherwise
    if date_to < today:
        url = OPENMETEO_ARCHIVE_URL
    else:
        url = OPENMETEO_FORECAST_URL
        # Include historical context by extending past_days (max 92 for free tier)
        params["past_days"] = min(days_back, 92)

    try:
        response = httpx.get(url, params=params, timeout=20.0)
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        logger.warning("Open-Meteo request failed: %s", exc)
        return []

    daily = data.get("daily", {})
    dates = daily.get("time", [])
    temp_maxes = daily.get("temperature_2m_max", [])
    temp_mins = daily.get("temperature_2m_min", [])
    precipitations = daily.get("precipitation_sum", [])
    eto_vals = daily.get("et0_fao_evapotranspiration", [])

    results = []
    for i, d in enumerate(dates):
        t_max = temp_maxes[i] if i < len(temp_maxes) else None
        t_min = temp_mins[i] if i < len(temp_mins) else None
        precip = precipitations[i] if i < len(precipitations) else None
        eto = eto_vals[i] if i < len(eto_vals) else None

        gdd = None
        if t_max is not None and t_min is not None:
            gdd = compute_gdd(t_max, t_min)

        day_date = date.fromisoformat(d)
        results.append(
            {
                "date": d,
                "temp_max": t_max,
                "temp_min": t_min,
                "rainfall_mm": precip,
                "eto_mm": eto,
                "gdd": gdd,
                "is_forecast": day_date > today,
            }
        )

    return results
