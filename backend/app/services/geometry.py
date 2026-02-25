"""Utilities for converting between GeoJSON and WKT using Shapely."""
from typing import Any

from shapely.geometry import shape, mapping
from shapely import wkt


def geojson_to_wkt(geojson: dict[str, Any]) -> str:
    """Convert a GeoJSON geometry dict to WKT string."""
    return shape(geojson).wkt


def wkt_to_geojson(wkt_str: str) -> dict[str, Any]:
    """Convert a WKT string to a GeoJSON geometry dict."""
    return mapping(wkt.loads(wkt_str))


def compute_area_ha(geojson: dict[str, Any]) -> float:
    """Approximate area in hectares using a simple degree-to-metres conversion.

    For production use a proper projection; this is accurate within ~1% for
    fields smaller than ~100 km².
    """
    from shapely.geometry import shape as _shape
    import math

    geom = _shape(geojson)
    centroid_lat = geom.centroid.y
    # Degrees to metres: 1° lat ≈ 111_320 m; 1° lon ≈ cos(lat) * 111_320 m
    lat_m = 111_320.0
    lon_m = math.cos(math.radians(centroid_lat)) * 111_320.0

    # Scale coordinates to approximate metres for area calculation
    from shapely.affinity import scale
    geom_m = scale(geom, xfact=lon_m, yfact=lat_m, origin=(0, 0))
    return geom_m.area / 10_000  # m² → ha
