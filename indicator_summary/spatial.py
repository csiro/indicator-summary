from typing import Tuple, Optional, Literal
import warnings
import logging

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


def compare_raster_nodata(
    raster_a: str,
    raster_b: str,
    band_a: int = 1,
    band_b: int = 1,
    check_alignment: bool = True,
    value_rtol: float = 0.0,
    value_atol: float = 0.0,
    max_mismatch_samples: int = 10,
) -> dict:
    """Compare nodata cells between two rasters using block/window reads.

    The function checks:
    1) that nodata masks are aligned (same nodata locations), and
    2) that the underlying values at nodata pixels are equal (or close for floats).

    Parameters
    ----------
    raster_a : str
        Path to first raster.
    raster_b : str
        Path to second raster.
    band_a : int, optional
        Band index for first raster, by default 1.
    band_b : int, optional
        Band index for second raster, by default 1.
    check_alignment : bool, optional
        If True, validate that rasters share shape/transform/CRS, by default True.
    value_rtol : float, optional
        Relative tolerance for nodata underlying value comparison, by default 0.0.
    value_atol : float, optional
        Absolute tolerance for nodata underlying value comparison, by default 0.0.
    max_mismatch_samples : int, optional
        Maximum number of mismatch pixel coordinates to collect, by default 10.

    Returns
    -------
    dict
        Summary diagnostics with booleans, mismatch counts, and sample coordinates.

    Notes
    -----
    - Reads by blocks (`block_windows`) from ``raster_a`` to keep RAM use low.
    - Coordinates are returned as raster indices in the full image (`row`, `col`).
    """
    result = {
        "nodata_mask_aligned": True,
        "nodata_values_equal": True,
        "all_equal": True,
        "nodata_count_a": 0,
        "nodata_count_b": 0,
        "nodata_location_mismatch_count": 0,
        "nodata_value_mismatch_count": 0,
        "location_mismatch_samples": [],
        "value_mismatch_samples": [],
    }

    with rasterio.open(raster_a) as src_a, rasterio.open(raster_b) as src_b:
        if check_alignment:
            if src_a.width != src_b.width or src_a.height != src_b.height:
                raise ValueError(
                    "Raster dimensions differ: "
                    f"A=({src_a.height}, {src_a.width}), "
                    f"B=({src_b.height}, {src_b.width})"
                )
            if src_a.transform != src_b.transform:
                raise ValueError(
                    "Raster transforms differ; nodata cells are not directly comparable by index."
                )
            if src_a.crs != src_b.crs:
                raise ValueError(
                    "Raster CRS differ; nodata cells are not directly comparable by index."
                )

        for _, window in src_a.block_windows(band_a):
            block_a = src_a.read(band_a, window=window, masked=True)
            block_b = src_b.read(band_b, window=window, masked=True)

            mask_a = np.asarray(block_a.mask, dtype=bool)
            mask_b = np.asarray(block_b.mask, dtype=bool)

            result["nodata_count_a"] += int(mask_a.sum())
            result["nodata_count_b"] += int(mask_b.sum())

            location_mismatch = mask_a ^ mask_b
            location_mismatch_n = int(location_mismatch.sum())
            if location_mismatch_n > 0:
                result["nodata_mask_aligned"] = False
                result["all_equal"] = False
                result["nodata_location_mismatch_count"] += location_mismatch_n

                if len(result["location_mismatch_samples"]) < max_mismatch_samples:
                    rows, cols = np.where(location_mismatch)
                    room = max_mismatch_samples - len(result["location_mismatch_samples"])
                    for row, col in zip(rows[:room], cols[:room]):
                        result["location_mismatch_samples"].append(
                            {
                                "row": int(window.row_off + row),
                                "col": int(window.col_off + col),
                                "a_is_nodata": bool(mask_a[row, col]),
                                "b_is_nodata": bool(mask_b[row, col]),
                            }
                        )

            both_nodata = mask_a & mask_b
            if np.any(both_nodata):
                values_a = np.asarray(block_a.data[both_nodata])
                values_b = np.asarray(block_b.data[both_nodata])

                if np.issubdtype(values_a.dtype, np.floating) or np.issubdtype(values_b.dtype, np.floating):
                    equal_mask = np.isclose(
                        values_a,
                        values_b,
                        rtol=value_rtol,
                        atol=value_atol,
                        equal_nan=True,
                    )
                else:
                    equal_mask = values_a == values_b

                value_mismatch_n = int((~equal_mask).sum())
                if value_mismatch_n > 0:
                    result["nodata_values_equal"] = False
                    result["all_equal"] = False
                    result["nodata_value_mismatch_count"] += value_mismatch_n

                    if len(result["value_mismatch_samples"]) < max_mismatch_samples:
                        rows, cols = np.where(both_nodata)
                        mismatch_positions = np.where(~equal_mask)[0]
                        room = max_mismatch_samples - len(result["value_mismatch_samples"])

                        for i in mismatch_positions[:room]:
                            row = rows[i]
                            col = cols[i]
                            result["value_mismatch_samples"].append(
                                {
                                    "row": int(window.row_off + row),
                                    "col": int(window.col_off + col),
                                    "a_value": values_a[i].item() if hasattr(values_a[i], "item") else values_a[i],
                                    "b_value": values_b[i].item() if hasattr(values_b[i], "item") else values_b[i],
                                }
                            )

    return result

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
    src_raster: str,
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
    
    with rasterio.open(src_raster) as src:
        profile = src.profile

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