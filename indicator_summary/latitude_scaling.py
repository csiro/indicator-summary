# SPDX-License-Identifier: BSD-3-Clause
import logging

from typing import Literal

import numpy as np
import rasterio
from rasterio import Affine
import geopandas as gpd 

from indicator_summary.spatial import _create_raster_mask_from_features, _match_mask_ndim

def latitude_rescaler(
    srcfile: str = None,
    transform: Affine = None,
    shape: tuple = None,
    a: float = 6378137,
    b: float = 6356752.3142,
    max_cell_area_m2: float = None,
    target_units: Literal["m2", "km2"] = "m2",
) -> np.ndarray:
    """ Scale the area of raster cells based on latitude.
    
    Parameters
    ----------
    srcfile : str, optional
        Path to the source file. If provided, will read the raster to get the transform and shape.
    transform (Affine, optional): 
        Affine transformation for the raster.
    shape (tuple, optional): 
        Shape of the raster.
    a (float): 
        Semi-major axis of the ellipsoid.
    b (float): 
        Semi-minor axis of the ellipsoid.
    max_cell_area_m2 (float, optional): 
        Maximum cell area in square meters.
    target_units (str): 
        Target units for the weights, either 'm2' or 'km2'.

    Notes 
    -----
    Based on: 
    https://gis.stackexchange.com/questions/317392/determine-area-of-cell-in-raster-qgis
    """

    if srcfile is not None:
        with rasterio.open(srcfile) as src:
            transform = src.transform
            rows, cols = src.shape
    else:
        rows, cols = shape

    pix_width = transform[0]
    ulY = transform[5]
    lrY = ulY + transform[4] * rows
    lats = np.linspace(ulY, lrY, rows + 1)

    # Degrees to radians
    lats = lats * np.pi / 180

    # Intermediate vars
    e = np.sqrt(1 - (b / a) ** 2)
    sinlats = np.sin(lats)
    zm = 1 - e * sinlats
    zp = 1 + e * sinlats

    # Distance between meridians
    q = pix_width / 360

    # Compute areas for each latitude
    areas_to_equator = (
        np.pi * b**2 * (2 * np.arctanh(e * sinlats) / (2 * e) + sinlats / (zp * zm))
    )

    if target_units == "km2":
        areas_to_equator /= 10**6

    areas_between_lats = np.diff(areas_to_equator)
    areas_cells = np.abs(areas_between_lats) * q

    # Scale cells by max area
    if max_cell_area_m2 is not None:
        mx = areas_cells.max()
        areas_cells = areas_cells / mx

    return areas_cells


def generate_latitude_weights(
    src_raster: str,
    src_region: gpd.GeoDataFrame,
    data_mask: np.ndarray = None,
    a: float = 6378137,
    b: float = 6356752.3142,
    max_cell_area_m2: float = 854796.6692281166, # 30 arcsec
    target_units: str = "m2",
    all_touched: bool = False,
) -> np.ndarray:
    """
    Generate latitude weights for global clusters.
    
    Parameters
    ----------
    src_raster : str
        Path to the source raster file.
    src_region : gpd.GeoDataFrame
        The region vector data.
    a (float): 
        Semi-major axis of the ellipsoid.
    b (float): 
        Semi-minor axis of the ellipsoid.
    max_cell_area_m2 (float, optional): 
        Maximum cell area in square meters.
    target_units (str): 
        Target units for the weights, either 'm2' or 'km2'.
    """

    with rasterio.open(src_raster) as src:
        mask, window, transform = _create_raster_mask_from_features(
            src_region,
            src.profile,
            all_touched = all_touched,
        )
        shape = mask.shape
                    
    weights_1D = latitude_rescaler(
        transform = transform,
        shape = shape,
        max_cell_area_m2 = max_cell_area_m2,
        target_units = target_units,
    )
    weights_2D = np.tile(weights_1D[:, np.newaxis], (1, shape[1]))
    if data_mask is not None:
        data_mask = _match_mask_ndim(mask, data_mask)
        mask = np.maximum(mask, data_mask)
    weights_2D = np.ma.array(weights_2D, mask = mask)

    return weights_2D

