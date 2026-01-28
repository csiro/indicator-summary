from typing import Tuple, Optional
import warnings
import logging

import rasterio
from rasterio import windows
from rasterio import Affine
from rasterio.features import geometry_mask, geometry_window
import geopandas as gpd
import numpy as np
import json
from shapely.geometry import box
from shapely import prepared

logging.basicConfig()
logger = logging.getLogger(__name__)
logging.getLogger('indicator_summary').setLevel(logging.INFO)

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
    all_touched: bool = False,
    invert: bool = False,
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
        invert=invert,
    )

    return mask, window, features_transform

def read_raster_window(
    src_raster: str,
    src_region: gpd.GeoDataFrame,
    band: int = 1,
    all_touched: bool = False,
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

    Returns
    -------
    np.ndarray
        The masked data read from the specified window.
    """     
    with rasterio.open(src_raster) as src:
        mask, window, features_transform = _create_raster_mask_from_features(
            src_region,
            src.profile,
            all_touched = all_touched,
        )
    
        indicator_data = src.read(band, window=window, masked=True)
        indicator_data.mask = np.maximum(indicator_data.mask, mask)
    
    return indicator_data


def calculate_pixel_coverage(
    gdf: gpd.GeoDataFrame,
    profile: dict,
    data_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """
    Calculate pixel coverage fractions using a three-zone approach.
    
    This method identifies pixels as:
    - Interior (100% covered): Use rasterization
    - Edge (partial coverage): Calculate exact intersection
    - Exterior (0% covered): Use inverted mask
    
    Parameters
    ----------
    gdf : gpd.GeoDataFrame
        Vector data containing polygon(s).
    profile : dict
        Profile of the source raster.
           
    Returns
    -------
    np.ndarray
        2D array of coverage fractions (0.0 to 1.0).
            
    Examples
    --------
    >>> import geopandas as gpd
    >>> import rasterio
    >>> from rasterio import Affine
    >>> 
    >>> region = gpd.read_file("region.shp")
    >>> with rasterio.open("map.tif") as src:
    >>>     profile = src.profile
    >>> 
    >>> coverage = calculate_pixel_coverage_efficient(region, profile)
    """
    
    # Union all geometries
    geom_union = gdf.geometry.unary_union
    
    # Create a prepared geometry for faster intersection tests
    prep_geom = prepared.prep(geom_union)
                
    # Outer mask
    mask_touched, _, feature_transform = _create_raster_mask_from_features(
        gdf,
        profile,
        all_touched = True,
        invert = True
    )

    # Inner mask gets clipped by a pixel
    transform = profile["transform"]
    pix_width = transform.a

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        geom_clipped = geom_union.buffer(-pix_width)
    
    # Inner mask: only pixels completely inside
    mask_interior = geometry_mask(
        [geom_clipped],
        out_shape=mask_touched.shape,
        transform=feature_transform, # Place inside mask_touched
        all_touched=False,
        invert=True
    )
    
    # Identify edge pixels (touched but not completely interior)
    mask_edge = mask_touched & ~mask_interior
    
    # Output array
    shape = mask_touched.shape
    coverage = np.zeros(shape, dtype=np.float32)
    
    # Set interior pixels to 1.0 (fully covered)
    coverage[mask_interior] = 1.0
    
    # Calculate exact coverage for edge pixels only
    edge_indices = np.argwhere(mask_edge)
    
    if len(edge_indices) > 0:
        logger.info(f"Calculating exact coverage for {len(edge_indices)} edge pixels "
                   f"({len(edge_indices)/mask_touched.sum()*100:.1f}% of touched pixels)")
        
        # Calculate pixel geometries and intersections. Likely doesn't scale well.
        for row, col in edge_indices:
            pixel_window = windows.Window(col_off=col, row_off=row, width=1, height=1)
            geographic_bounds = windows.bounds(pixel_window, feature_transform)
            x_min, y_min, x_max, y_max = geographic_bounds
            
            # Create pixel polygon
            pixel_geom = box(x_min, y_min, x_max, y_max)
            
            # Calculate intersection
            if prep_geom.intersects(pixel_geom):
                intersection = geom_union.intersection(pixel_geom)
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore") # geographic crs area warnnigs
                    pixel_area = pixel_geom.area
                    coverage[row, col] = intersection.area / pixel_area
    
    mask = ~mask_touched
    if data_mask is not None:
        mask = np.maximum(mask, data_mask)
    coverage=np.ma.array(coverage, mask = mask)
    logger.info(f"Coverage min/max: {coverage.min()}/{coverage.max()}")
    return coverage


def generate_pixel_coverage(
    src_raster: str,
    src_region: gpd.GeoDataFrame,
    data_mask: Optional[np.ndarray] = None,
):
    with rasterio.open(src_raster) as src:
        profile = src.profile
        coverage = calculate_pixel_coverage(
            gdf=src_region,
            profile=profile,
            data_mask=data_mask,
        )
    return coverage