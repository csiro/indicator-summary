# SPDX-License-Identifier: BSD-3-Clause
from typing import Tuple, Optional, Literal, Union
import warnings
import logging

import math
import rasterio
from rasterio import windows
from rasterio import Affine
from rasterio.features import geometry_mask, geometry_window
import geopandas as gpd
from shapely.errors import GEOSException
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


def _match_mask_ndim(reference: np.ndarray, data_mask: np.ndarray) -> np.ndarray:
    """Reconcile data_mask's dimensionality with a 2D reference mask/array.

    data_mask can arrive with a leading band axis (e.g. shape (1, H, W))
    when it originates from a multiband read, so squeeze that down. If it
    ever arrives with too few dimensions, expand it instead.
    """
    if data_mask.ndim > reference.ndim:
        data_mask = np.squeeze(data_mask, axis=tuple(range(data_mask.ndim - reference.ndim)))
        logger.info(f"Squeezed data_mask from {data_mask.shape} to {reference.shape}")
    elif data_mask.ndim < reference.ndim:
        data_mask = data_mask[(np.newaxis,) * (reference.ndim - data_mask.ndim)]
        logger.info(f"Expanded data_mask from {data_mask.shape} to {reference.shape}")
    return data_mask


def _create_raster_mask_from_features(
    gdf: gpd.GeoDataFrame, 
    profile: dict, 
    all_touched: bool = False,
    invert: bool = False,
    use_geometry_window: bool = False
) -> tuple:
    """Mimics GDAL crop utils in R and QGIS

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
    
    if use_geometry_window:
        # Calculate the outermost pixel indices that contain the geometry
        # (floor of offsets, ceiling of width and height).
        # See rasterio.features.geometry.window
        window = geometry_window(dataset, shapes)
    else:
        # Consistent with geoarray: from_bounds (no origin-sensitivity) with ceil
        # instead of round so sub-pixel polygons get at least a 1×1 window.
        w_raw = windows.from_bounds(*gdf.total_bounds, transform=dataset.transform)
        window = windows.Window(
            round(w_raw.col_off), round(w_raw.row_off),
            max(1, math.ceil(w_raw.width)),
            max(1, math.ceil(w_raw.height)),
        )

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
    simplify : bool, optional
        Whether to simplify the geometry based on pixel size (default: True).
    tolerance : float, optional
        Simplification tolerance in map units. If None, auto-computed as
        0.1 * pixel_width (simplifies to 1/10 pixel precision).
    tolerance_fraction : float, optional
        Fraction of pixel size to use for automatic simplification (default: 0.1).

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
    if geom_clipped.is_empty:
        mask_interior = np.zeros(mask_touched.shape, dtype=bool)
    else:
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
        data_mask = _match_mask_ndim(mask, data_mask)
        mask = np.maximum(mask, data_mask)
    coverage=np.ma.array(coverage, mask = mask)
    logger.info(f"Coverage min/max: {coverage.min()}/{coverage.max()}")
    return coverage


def calculate_approx_pixel_coverage(
    gdf: gpd.GeoDataFrame,
    profile: dict,
    data_mask: Optional[np.ndarray] = None,
    supersample_factor: int = 10,
) -> np.ndarray:
    """
    Calculate pixel coverage fractions using a three-zone approach.
    
    This method identifies pixels as:
    - Interior (100% covered): Use rasterization
    - Edge (partial coverage): Use super-sampling for fast approximation
    - Exterior (0% covered): Use inverted mask
    
    Parameters
    ----------
    gdf : gpd.GeoDataFrame
        Vector data containing polygon(s).
    profile : dict
        Profile of the source raster.
    data_mask : Optional[np.ndarray], optional
        Additional mask to apply to the output.
    supersample_factor : int, optional
        Factor for super-sampling edge pixels (default: 10).
        Higher values = more accurate but slower. 
        Use 10-20 for good balance of speed and accuracy.
           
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
    >>> coverage = calculate_pixel_coverage(region, profile)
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
    # Check if buffered geometry is valid (not empty)
    if geom_clipped.is_empty:
        mask_interior = np.zeros(mask_touched.shape, dtype=bool)
    else:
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
    
    # Calculate coverage for edge pixels using super-sampling
    edge_indices = np.argwhere(mask_edge)
    
    if len(edge_indices) > 0:
        n_edge = len(edge_indices)
        logger.info(f"Calculating coverage for {n_edge} edge pixels "
                   f"({n_edge/mask_touched.sum()*100:.1f}% of touched pixels) "
                   f"using {supersample_factor}x super-sampling")
        
        # Find bounding box of edge pixels to minimize super-sampling area
        rows = edge_indices[:, 0]
        cols = edge_indices[:, 1]
        row_min, row_max = rows.min(), rows.max() + 1
        col_min, col_max = cols.min(), cols.max() + 1
        
        # Create super-sampled transform for the edge region
        edge_height = row_max - row_min
        edge_width = col_max - col_min
        super_height = edge_height * supersample_factor
        super_width = edge_width * supersample_factor
        
        # Adjust transform for super-sampling
        # Scale pixels down by supersample_factor
        edge_transform = feature_transform * Affine.translation(col_min, row_min)
        super_transform = edge_transform * Affine.scale(1.0 / supersample_factor)
        
        # Create super-sampled mask for edge region only
        shapes = to_features(gdf)
        super_mask = geometry_mask(
            geometries=shapes,
            out_shape=(super_height, super_width),
            transform=super_transform,
            all_touched=False,  # Use center point method for sub-pixels
            invert=True
        )
        
        # Calculate coverage by averaging super-pixels
        # Reshape to (edge_height, supersample_factor, edge_width, supersample_factor)
        super_mask_reshaped = super_mask.reshape(
            edge_height, supersample_factor,
            edge_width, supersample_factor
        )
        
        # Average over super-pixels to get coverage fraction
        # Mean over axes 1 and 3 (the super-sample dimensions)
        edge_coverage = super_mask_reshaped.mean(axis=(1, 3)).astype(np.float32)
        
        # Map back to original coverage array
        for idx, (row, col) in enumerate(edge_indices):
            local_row = row - row_min
            local_col = col - col_min
            coverage[row, col] = edge_coverage[local_row, local_col]
    
    mask = ~mask_touched
    if data_mask is not None:
        data_mask = _match_mask_ndim(mask, data_mask)
        if data_mask.shape != mask.shape:
            # ±1 pixel shape difference from window rounding against different transform origins
            min_h = min(mask.shape[0], data_mask.shape[0])
            min_w = min(mask.shape[1], data_mask.shape[1])
            mask = mask[:min_h, :min_w]
            coverage = coverage[:min_h, :min_w]
        mask = np.maximum(mask, data_mask)

    coverage=np.ma.array(coverage, mask = mask)
    logger.info(f"Coverage min/max: {coverage.min()}/{coverage.max()}")
    return coverage


def approximate_area_km2(geom):
    """
    Quick approximation of area in km² for geometries in geographic coordinates.
    
    Uses the polygon's area in square degrees with a latitude correction.
    Fast and good enough for deciding which calculation method to use.
    
    Parameters
    ----------
    geom : shapely.geometry
        Geometry in geographic coordinates (EPSG:4326 or similar)
    
    Returns
    -------
    float
        Approximate area in square kilometers
    """
    # Get area in square degrees (very fast)
    area_deg2 = geom.area
    
    # Get middle latitude for cosine correction
    bounds = geom.total_bounds  # (minx, miny, maxx, maxy)
    mid_lat = (bounds[1] + bounds[3]) / 2
    
    # Convert square degrees to square km
    # 1 degree latitude ≈ 111 km always
    # 1 degree longitude ≈ 111 km × cos(latitude)
    # So 1 deg² ≈ (111 km)² × cos(latitude)
    deg2_to_km2 = (111.0 ** 2) * np.cos(np.radians(mid_lat))
    
    return area_deg2 * deg2_to_km2

def define_tolerance(
    profile: dict,
    tolerance_fraction: float = 0.1,
) -> float:
    """Define simplification tolerance based on pixel size and fraction."""
    transform = profile["transform"]
    pix_width = transform.a
    pix_height = -transform.e
    return min(pix_width, pix_height) * tolerance_fraction


def generate_pixel_coverage(
    src_raster: Union[str, dict],
    src_region: gpd.GeoDataFrame,
    data_mask: Optional[np.ndarray] = None,
    method: Literal["exact", "approximate", "auto"] = "approximate",
    simplify: bool = True,
    tolerance: Optional[float] = None,
    tolerance_fraction: float = 0.1,
    area_threshold_km2: float = 500000,
    vertices_threshold: int = 200000,
    supersample_factor: int = 10,

):

    if method not in ["exact", "approximate", "auto"]:
        raise ValueError(f"Invalid method: {method}. Must be one of 'exact', 'approximate', or 'auto'.")   
    
    if isinstance(src_raster, str):
        with rasterio.open(src_raster) as src:
            profile = src.profile
    else:
        profile = src_raster

    simplified = False
    if simplify:
        if tolerance is None:
            tolerance = define_tolerance(profile, tolerance_fraction)
        src_region.geometry = src_region.geometry.simplify(tolerance, preserve_topology=True)
        simplified = True

    if method == "auto":
        n_vertices = src_region.geometry.get_coordinates().shape[0] 
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            area = approximate_area_km2(src_region).item()
        
        if area > area_threshold_km2 or n_vertices > vertices_threshold:
            if(area > area_threshold_km2) and (n_vertices > vertices_threshold):
                logger.info(f"Simplifying the region (area={area:.1f} km², vertices={n_vertices})")
                if tolerance is None:
                    tolerance = define_tolerance(profile, tolerance_fraction)
                # Force this:
                if not simplified:
                    src_region.geometry = src_region.geometry.simplify(tolerance, preserve_topology=True)
            logger.info(f"Using approximate coverage method (area={area:.1f} km², vertices={n_vertices})")
            method = "approximate"
        else:
            method = "exact"
            logger.info(f"Using exact coverage method (area={area:.1f} km², vertices={n_vertices})")

    if method == "exact":
        try:
            coverage = calculate_pixel_coverage(
                gdf=src_region,
                profile=profile,
                data_mask=data_mask,
            )
        except GEOSException as e:
            logger.info(f"Hit error: {e}. Will try simplifying geometry.")
            if tolerance is None:
                tolerance = define_tolerance(profile, tolerance_fraction)
            tolerance *= 2
            src_region["geometry"] = src_region.simplify(tolerance=tolerance, preserve_topology=False)
            coverage = calculate_pixel_coverage(
                gdf=src_region,
                profile=profile,
                data_mask=data_mask,
            )
    else:
        try:
            coverage = calculate_approx_pixel_coverage(
                gdf=src_region,
                profile=profile,
                data_mask=data_mask,
                supersample_factor=supersample_factor,
            )
        except GEOSException as e:
            logger.info(f"Hit error: {e}. Will try simplifying geometry.")
            if tolerance is None:
                tolerance = define_tolerance(profile, tolerance_fraction)
            tolerance *= 2
            src_region["geometry"] = src_region.simplify(tolerance=tolerance, preserve_topology=False)
            coverage = calculate_approx_pixel_coverage(
                gdf=src_region,
                profile=profile,
                data_mask=data_mask,
                supersample_factor=supersample_factor,
            )
    
    return coverage