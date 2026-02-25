"""
Sentinel-2 NDVI/NDWI computation service.

Structure:
  - Pure computation functions (no I/O, fully testable)
  - I/O functions that open rasterio datasets and clip to field polygons
  - Search function using pystac-client against Element84 STAC
"""
from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

import numpy as np
import pystac_client
from shapely import wkt as shapely_wkt
from shapely.geometry import mapping, shape
from shapely.ops import transform as shapely_transform

logger = logging.getLogger(__name__)

ELEMENT84_STAC_URL = "https://earth-search.aws.element84.com/v1"
SENTINEL2_COLLECTION = "sentinel-2-l2a"

# Band asset keys used by Element84 sentinel-2-l2a
BAND_RED = "red"      # B04
BAND_NIR = "nir08"   # B08
BAND_GREEN = "green"  # B03


# ---------------------------------------------------------------------------
# Pure computation functions
# ---------------------------------------------------------------------------

def compute_ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """NDVI = (NIR - Red) / (NIR + Red). Returns float32 array, NaN where invalid."""
    red = red.astype(np.float32)
    nir = nir.astype(np.float32)
    denom = nir + red
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = np.where(denom == 0, np.nan, (nir - red) / denom)
    return ndvi.astype(np.float32)


def compute_ndwi(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """NDWI = (Green - NIR) / (Green + NIR). Returns float32 array, NaN where invalid."""
    green = green.astype(np.float32)
    nir = nir.astype(np.float32)
    denom = green + nir
    with np.errstate(invalid="ignore", divide="ignore"):
        ndwi = np.where(denom == 0, np.nan, (green - nir) / denom)
    return ndwi.astype(np.float32)


def array_stats(arr: np.ndarray) -> tuple[float, float]:
    """Return (mean, std) ignoring NaN values. Returns (nan, nan) if all masked."""
    valid = arr[~np.isnan(arr)]
    if len(valid) == 0:
        return float("nan"), float("nan")
    return float(np.mean(valid)), float(np.std(valid))


# ---------------------------------------------------------------------------
# I/O: read and clip a single band from a COG URL to a field polygon
# ---------------------------------------------------------------------------

def _reproject_geom_to_raster_crs(geom_wgs84, raster_crs):
    """Reproject a shapely geometry from WGS84 to the raster's CRS."""
    import pyproj
    from shapely.ops import transform as shapely_transform

    project = pyproj.Transformer.from_crs(
        "EPSG:4326", raster_crs, always_xy=True
    ).transform
    return shapely_transform(project, geom_wgs84)


def read_band_clipped(band_url: str, field_geom_wkt: str) -> np.ndarray | None:
    """
    Open a COG band URL with rasterio, reproject the field polygon to the
    raster CRS, clip to the polygon, and return the first band as a float32
    array (with masked values set to NaN). Returns None on failure.
    """
    import rasterio
    from rasterio.mask import mask as rasterio_mask

    geom_wgs84 = shapely_wkt.loads(field_geom_wkt)

    try:
        with rasterio.open(band_url) as src:
            raster_crs = src.crs.to_string()
            geom_proj = _reproject_geom_to_raster_crs(geom_wgs84, raster_crs)
            geom_json = [mapping(geom_proj)]

            out_image, _ = rasterio_mask(src, geom_json, crop=True, nodata=0)
            band = out_image[0].astype(np.float32)
            # Treat 0 as nodata (Sentinel-2 convention for masked pixels)
            band[band == 0] = np.nan
            return band
    except Exception as exc:
        logger.warning("Failed to read band %s: %s", band_url, exc)
        return None


# ---------------------------------------------------------------------------
# NDVI / NDWI for a field from a STAC item
# ---------------------------------------------------------------------------

def compute_ndvi_for_field(field_geom_wkt: str, item: Any) -> dict[str, float | None]:
    """
    Compute NDVI stats for a field polygon from a Sentinel-2 STAC item.
    Returns {"ndvi_mean": float, "ndvi_std": float} or None values on failure.
    """
    red_url = item.assets[BAND_RED].href
    nir_url = item.assets[BAND_NIR].href

    red = read_band_clipped(red_url, field_geom_wkt)
    nir = read_band_clipped(nir_url, field_geom_wkt)

    if red is None or nir is None:
        return {"ndvi_mean": None, "ndvi_std": None}

    ndvi = compute_ndvi(red, nir)
    mean, std = array_stats(ndvi)
    return {"ndvi_mean": mean, "ndvi_std": std}


def compute_ndwi_for_field(field_geom_wkt: str, item: Any) -> dict[str, float | None]:
    """
    Compute NDWI mean for a field polygon from a Sentinel-2 STAC item.
    Returns {"ndwi_mean": float} or None on failure.
    """
    green_url = item.assets[BAND_GREEN].href
    nir_url = item.assets[BAND_NIR].href

    green = read_band_clipped(green_url, field_geom_wkt)
    nir = read_band_clipped(nir_url, field_geom_wkt)

    if green is None or nir is None:
        return {"ndwi_mean": None}

    ndwi = compute_ndwi(green, nir)
    mean, _ = array_stats(ndwi)
    return {"ndwi_mean": mean}


# ---------------------------------------------------------------------------
# STAC search
# ---------------------------------------------------------------------------

def search_sentinel2(
    bbox: tuple[float, float, float, float],
    date_from: date,
    date_to: date,
    max_cloud_pct: float = 20.0,
) -> list[Any]:
    """
    Search Element84 STAC for Sentinel-2 L2A items in the given bbox and
    date range with cloud cover below max_cloud_pct.

    bbox: (min_lon, min_lat, max_lon, max_lat)
    Returns list of pystac.Item objects sorted by date ascending.
    """
    catalog = pystac_client.Client.open(ELEMENT84_STAC_URL)
    date_str = f"{date_from.isoformat()}/{date_to.isoformat()}"

    search = catalog.search(
        collections=[SENTINEL2_COLLECTION],
        bbox=bbox,
        datetime=date_str,
        query={"eo:cloud_cover": {"lt": max_cloud_pct}},
        max_items=50,
    )
    items = list(search.items())
    # Sort oldest → newest so observations are stored in chronological order
    items.sort(key=lambda i: i.datetime or datetime.min)
    return items


def bbox_from_wkt(wkt_str: str, buffer_deg: float = 0.01) -> tuple[float, float, float, float]:
    """Derive a bbox from a WKT polygon with a small buffer (degrees)."""
    geom = shapely_wkt.loads(wkt_str)
    minx, miny, maxx, maxy = geom.bounds
    return (minx - buffer_deg, miny - buffer_deg, maxx + buffer_deg, maxy + buffer_deg)
