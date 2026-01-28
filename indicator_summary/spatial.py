import logging
from typing import Union

import rasterio
from rasterio import windows
from rasterio import Affine
from rasterio.features import geometry_mask, geometry_window
import geopandas as gpd
import numpy as np
import json

try:
    from exactextract import exact_extract
except ImportError:
    exact_extract = None

logger = logging.getLogger(__name__)

class RasterioDatasetShim:
    """Used in rasterio.features.geometry_window"""

    def __init__(self, profile: dict):
        if isinstance(profile["transform"], list):
            transform = Affine(*profile["transform"])
        else:
            transform = profile["transform"]
        self.transform = transform
        self.width = profile["width"]
        self.height = profile["height"]
        self.crs = profile["crs"]
        self.count = profile["count"]


def to_features(gdf: gpd.GeoDataFrame):
    """Parse features from GeoDataFrame"""
    N = gdf.shape[0]
    as_json = json.loads(gdf.to_json())
    return [as_json["features"][i]["geometry"] for i in range(N)]


def _create_raster_mask_from_features(
    gdf: gpd.GeoDataFrame, 
    profile: dict, 
    all_touched: bool = False
) -> tuple:
    """Matches GDAL crop utils in R and QGIS

    Returns
    -------
    tuple :
        - np.ndarray
        - rasterio.windows.Window
        - Affine

    """

    # Parent raster dataset metadata formed in a way
    # that we can pass it to geometry_window
    dataset = RasterioDatasetShim(profile)

    # geoms as a generator
    shapes = to_features(gdf)
    
    # Calculate the outermost pixel indices that contain the geometry
    # (floor of offsets, ceiling of width and height).
    # See rasterio.features.geometry.window
    window = geometry_window(dataset, shapes)

    # Calulate the transform for features (i.e. the window)
    features_transform = windows.transform(window, dataset.transform)

    # Now create a mask
    h = window.height
    w = window.width
    mask = geometry_mask(
        geometries=shapes,
        out_shape=(h, w),
        transform=features_transform,
        all_touched=all_touched,
        invert=False,
    )

    return mask, window, features_transform

def read_raster_window(
    src_raster: str,
    src_region: gpd.GeoDataFrame,
    band: int = 1,
    all_touched: bool = False,
    use_coverage_weights: bool = True,
) -> np.ndarray:
    """Read a specific window from a raster file.

    Parameters
    ----------
    src_raster : str
        Path to the source raster file.
    src_region : gpd.GeoDataFrame
        The region vector data.
    band : int, optional
        The band number to read, by default 1.
    all_touched : bool, optional
        Whether to consider all pixels touched by geometries, by default False. 
        If False, only pixels whose centre is within the polygon are included.
    use_coverage_weights : bool, optional
        Whether to use coverage weights when reading the raster, by default True.

    Returns
    -------
    np.ndarray
        The masked data read from the specified window.
    """     

    if use_coverage_weights: 
        if exact_extract is None:
            logger.warning(
            "exactextract package is required for generate_coverage_weights function," \
            "but cannot be loaded. Results won't have coverage weights applied.")
        else:
            extracted = exact_extract(
                src_raster,
                src_region,
                ["values", "coverage"]
            )
            values = extracted[0]["properties"]["values"]
            coverage = extracted[0]["properties"]["coverage"]
            values *= coverage
            return values
    
    else:   
        with rasterio.open(src_raster) as src:
            mask, window, features_transform = _create_raster_mask_from_features(
                src_region,
                src.profile,
                all_touched=all_touched,
            )
            data = src.read(band, window=window, masked=True)
            data.mask = np.maximum(data.mask, mask)
        return data
