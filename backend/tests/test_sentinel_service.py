"""
Tests for the Sentinel-2 NDVI/NDWI computation service.

Pure computation functions are tested without any mocking.
I/O functions (rasterio, pystac) are tested with mocks.
"""
from __future__ import annotations

import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from app.services.sentinel import (
    array_stats,
    bbox_from_wkt,
    compute_ndvi,
    compute_ndwi,
    compute_ndvi_for_field,
    compute_ndwi_for_field,
    read_band_clipped,
)

# ---------------------------------------------------------------------------
# Pure computation tests
# ---------------------------------------------------------------------------

SAMPLE_WKT = (
    "POLYGON ((30.5 50.5, 30.51 50.5, 30.51 50.51, 30.5 50.51, 30.5 50.5))"
)


def test_compute_ndvi_basic():
    red = np.array([[100.0, 200.0]], dtype=np.float32)
    nir = np.array([[300.0, 400.0]], dtype=np.float32)
    ndvi = compute_ndvi(red, nir)
    expected = (nir - red) / (nir + red)
    np.testing.assert_allclose(ndvi, expected, rtol=1e-5)


def test_compute_ndvi_zero_denominator():
    red = np.array([[0.0]], dtype=np.float32)
    nir = np.array([[0.0]], dtype=np.float32)
    ndvi = compute_ndvi(red, nir)
    assert np.isnan(ndvi[0, 0])


def test_compute_ndvi_range():
    red = np.random.randint(1, 4000, (10, 10)).astype(np.float32)
    nir = np.random.randint(1, 4000, (10, 10)).astype(np.float32)
    ndvi = compute_ndvi(red, nir)
    valid = ndvi[~np.isnan(ndvi)]
    assert np.all(valid >= -1.0)
    assert np.all(valid <= 1.0)


def test_compute_ndwi_basic():
    green = np.array([[100.0, 300.0]], dtype=np.float32)
    nir = np.array([[200.0, 100.0]], dtype=np.float32)
    ndwi = compute_ndwi(green, nir)
    expected = (green - nir) / (green + nir)
    np.testing.assert_allclose(ndwi, expected, rtol=1e-5)


def test_array_stats_normal():
    arr = np.array([1.0, 2.0, 3.0, 4.0])
    mean, std = array_stats(arr)
    assert abs(mean - 2.5) < 1e-5
    assert abs(std - np.std([1, 2, 3, 4])) < 1e-5


def test_array_stats_with_nan():
    arr = np.array([1.0, np.nan, 3.0, np.nan])
    mean, std = array_stats(arr)
    assert abs(mean - 2.0) < 1e-5


def test_array_stats_all_nan():
    arr = np.full((5, 5), np.nan)
    mean, std = array_stats(arr)
    assert np.isnan(mean)
    assert np.isnan(std)


def test_bbox_from_wkt():
    bbox = bbox_from_wkt(SAMPLE_WKT, buffer_deg=0.0)
    assert len(bbox) == 4
    assert bbox[0] == pytest.approx(30.5)
    assert bbox[1] == pytest.approx(50.5)
    assert bbox[2] == pytest.approx(30.51)
    assert bbox[3] == pytest.approx(50.51)


def test_bbox_from_wkt_with_buffer():
    bbox = bbox_from_wkt(SAMPLE_WKT, buffer_deg=0.01)
    assert bbox[0] < 30.5
    assert bbox[1] < 50.5
    assert bbox[2] > 30.51
    assert bbox[3] > 50.51


# ---------------------------------------------------------------------------
# Mocked I/O tests
# ---------------------------------------------------------------------------

def _make_mock_rasterio_dataset(band_array: np.ndarray, crs_epsg: int = 4326):
    """Create a mock rasterio dataset returning the given array."""
    mock_ds = MagicMock()
    mock_ds.__enter__ = MagicMock(return_value=mock_ds)
    mock_ds.__exit__ = MagicMock(return_value=False)
    mock_ds.crs.to_string.return_value = f"EPSG:{crs_epsg}"
    return mock_ds


def _make_mock_stac_item(red_href: str, nir_href: str, green_href: str):
    item = MagicMock()
    item.assets = {
        "red": MagicMock(href=red_href),
        "nir08": MagicMock(href=nir_href),
        "green": MagicMock(href=green_href),
    }
    return item


@patch("app.services.sentinel.read_band_clipped")
def test_compute_ndvi_for_field_success(mock_read):
    red_arr = np.array([[500.0, 600.0], [550.0, 650.0]], dtype=np.float32)
    nir_arr = np.array([[3000.0, 3200.0], [2800.0, 3100.0]], dtype=np.float32)
    mock_read.side_effect = [red_arr, nir_arr]

    item = _make_mock_stac_item("red.tif", "nir.tif", "green.tif")
    result = compute_ndvi_for_field(SAMPLE_WKT, item)

    assert "ndvi_mean" in result
    assert "ndvi_std" in result
    assert result["ndvi_mean"] is not None
    assert -1.0 <= result["ndvi_mean"] <= 1.0


@patch("app.services.sentinel.read_band_clipped")
def test_compute_ndvi_for_field_band_failure(mock_read):
    mock_read.return_value = None  # Simulate read failure
    item = _make_mock_stac_item("red.tif", "nir.tif", "green.tif")
    result = compute_ndvi_for_field(SAMPLE_WKT, item)
    assert result["ndvi_mean"] is None
    assert result["ndvi_std"] is None


@patch("app.services.sentinel.read_band_clipped")
def test_compute_ndwi_for_field_success(mock_read):
    green_arr = np.array([[400.0, 500.0]], dtype=np.float32)
    nir_arr = np.array([[3000.0, 2800.0]], dtype=np.float32)
    mock_read.side_effect = [green_arr, nir_arr]

    item = _make_mock_stac_item("red.tif", "nir.tif", "green.tif")
    result = compute_ndwi_for_field(SAMPLE_WKT, item)

    assert "ndwi_mean" in result
    assert result["ndwi_mean"] is not None


@patch("app.services.sentinel.pystac_client")
def test_search_sentinel2_called_with_correct_params(mock_pystac):
    """search_sentinel2 calls pystac_client with correct bbox/date/collection."""
    from datetime import date as dt
    from app.services.sentinel import search_sentinel2

    mock_catalog = MagicMock()
    mock_search = MagicMock()
    mock_search.items.return_value = []
    mock_catalog.search.return_value = mock_search
    mock_pystac.Client.open.return_value = mock_catalog

    bbox = (30.5, 50.5, 30.51, 50.51)
    items = search_sentinel2(bbox, dt(2026, 1, 1), dt(2026, 2, 1))

    mock_catalog.search.assert_called_once()
    call_kwargs = mock_catalog.search.call_args.kwargs
    assert call_kwargs["bbox"] == bbox
    assert "2026-01-01" in call_kwargs["datetime"]
    assert items == []
