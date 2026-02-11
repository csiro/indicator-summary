# Pixel Coverage Calculation Methods

This document describes the different methods available for calculating pixel coverage fractions in the `indicator_summary` package.

## Overview

The package provides three methods for calculating the fraction of each raster pixel covered by a vector geometry:

1. **Super-sampling (Default)** - Fast approximation using rasterization
2. **Cython Grid Sampling** - Balanced performance and accuracy
3. **Original Shapely** - Exact but slow (deprecated for large geometries)

## Method Comparison

| Method | Speed | Accuracy | Use Case |
|--------|-------|----------|----------|
| Super-sampling | ★★★★★ | ★★★★☆ | Default - good for most cases |
| Cython Grid | ★★★★☆ | ★★★★☆ | When Cython is available |
| Original Shapely | ★☆☆☆☆ | ★★★★★ | Small/simple geometries only |

### Performance Benchmarks (Approximate)

For a typical large/complex geometry:
- **Super-sampling (10x)**: ~1-5 seconds
- **Cython grid (20x)**: ~2-10 seconds  
- **Original Shapely**: Hours

## Methods

### 1. Super-sampling (Recommended)

**Function**: `calculate_pixel_coverage(gdf, profile, supersample_factor=10)`

This is now the default method. It works by:
1. Identifying interior pixels (100% covered) using buffered rasterization
2. Identifying edge pixels that need fractional coverage
3. Creating a high-resolution grid for edge pixels only
4. Using fast rasterization on the fine grid
5. Averaging sub-pixels to get coverage fraction

**Advantages:**
- Very fast (uses optimized C++ rasterization from GDAL)
- Scales well to large/complex geometries
- Minimal memory overhead (only edge region is super-sampled)
- No external dependencies

**Parameters:**
- `supersample_factor` (default: 10): Sub-pixel grid size
  - 10 = 100 samples per pixel (10x10 grid)
  - 20 = 400 samples per pixel (20x20 grid)
  - Higher = more accurate but slower

**Usage:**
```python
import geopandas as gpd
import rasterio
from indicator_summary.spatial import calculate_pixel_coverage

region = gpd.read_file("region.shp")
with rasterio.open("raster.tif") as src:
    profile = src.profile

# Fast approximation (default)
coverage = calculate_pixel_coverage(region, profile)

# Higher accuracy
coverage = calculate_pixel_coverage(region, profile, supersample_factor=20)
```

**Accuracy:**
With supersample_factor=10, typical error is <1% per pixel. With supersample_factor=20, error is typically <0.25%.

### 2. Cython Grid Sampling

**Function**: `calculate_pixel_coverage_exact_cython(gdf, profile, grid_size=20)`

This method uses compiled Cython code for performance:
1. Identifies edge pixels (same as super-sampling)
2. For each edge pixel, samples a grid of points
3. Uses fast Cython point-in-polygon test
4. Calculates fraction from sample count

**Advantages:**
- Faster than original Shapely method
- Good accuracy with high grid_size
- Can handle complex polygons efficiently

**Disadvantages:**
- Requires Cython to be installed and compiled
- Slightly slower than super-sampling

**Installation:**
```bash
pip install cython
pip install -e .[performance]
```

**Usage:**
```python
from indicator_summary.spatial import calculate_pixel_coverage_exact_cython

# Requires Cython extensions
coverage = calculate_pixel_coverage_exact_cython(
    region, 
    profile, 
    grid_size=20  # 400 samples per pixel
)
```

### 3. Original Shapely Method (Deprecated)

The original implementation calculated exact polygon intersections using Shapely for each edge pixel. This is very slow for large geometries.

**Not recommended** - kept for reference only. Hours of computation for large geometries.

## Comparison with R terra

The R `terra` package provides similar functionality via the `extract()` function:

```r
# R terra equivalent
extract(raster, vector, weights=TRUE)   # Approximate weights
extract(raster, vector, exact=TRUE)     # Exact coverage
```

Our implementation philosophy:
- `weights=TRUE` equivalent: Super-sampling method (fast approximation)
- `exact=TRUE` equivalent: Cython method or original Shapely (slower but accurate)

## Choosing a Method

### Use Super-sampling if:
- You need fast results (default choice)
- Error <1% is acceptable
- Working with large or complex geometries
- You want minimal dependencies

### Use Cython if:
- Cython is available in your environment
- You want a good balance of speed and accuracy
- You're processing many geometries

### Don't use Original Shapely:
- Unless geometry is very small/simple
- It will take hours for large complex geometries

## Advanced: Terra's Approach

Terra uses a sophisticated approach combining:
1. Rasterization for quick identification
2. Scanline algorithms for polygon intersection
3. C++ implementation for performance

Our super-sampling method provides similar performance characteristics while being simpler to implement and maintain in pure Python + numpy.

## Migration Guide

If you have existing code using the old implementation:

**Old:**
```python
coverage = calculate_pixel_coverage(region, profile)
# This was slow!
```

**New (no changes needed):**
```python
coverage = calculate_pixel_coverage(region, profile)
# Now fast by default!

# For even higher accuracy:
coverage = calculate_pixel_coverage(region, profile, supersample_factor=20)

# For Cython performance:
coverage = calculate_pixel_coverage_exact_cython(region, profile)
```

## Implementation Notes

### Super-sampling Details

The super-sampling approach only super-samples the edge region, not the entire raster. This is key to performance:

1. Find bounding box of edge pixels
2. Create fine grid only for this small region
3. Use numpy reshape and mean to efficiently compute coverage
4. Map back to original pixel positions

Memory usage: `edge_pixels × supersample_factor² × 8 bytes`

For typical geometries with 1000 edge pixels and supersample_factor=10:
- Memory: 1000 × 100 × 1 byte ≈ 100 KB

### Accuracy Analysis

The main source of error is discretization. With a uniform grid:
- Expected error per pixel: ~1/(2×supersample_factor)
- For supersample_factor=10: ~5% worst case, <1% typical
- For supersample_factor=20: ~2.5% worst case, <0.25% typical

Error is highest for pixels with thin or diagonal polygon edges.

### Why Not exactextract?

The `exactextract` Python package provides similar functionality but:
1. Complex dependency chain (requires GEOS, GDAL specifics)
2. Returns different results than rasterio in some cases
3. Installation challenges in some environments

Our approach prioritizes:
- Easy installation (minimal dependencies)
- Consistency with rasterio
- Clear, maintainable code

## References

- [terra extract documentation](https://rspatial.github.io/terra/reference/extract.html)
- [exactextract](https://github.com/isciences/exactextract)
- Sutherland-Hodgman polygon clipping algorithm
- Scanline rasterization algorithms
