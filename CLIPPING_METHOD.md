# Polygon Clipping Method for Exact Pixel Coverage

## Overview

The polygon clipping method provides **truly exact** pixel coverage calculations with **no approximation error**. Surprisingly, it's also faster than other "exact" methods like scanline rasterization.

## Algorithm

The method uses a classic computational geometry approach:

1. **Edge Detection**: Identify pixels that are partially covered (edge pixels)
2. **Polygon Clipping**: For each edge pixel, clip the polygon to the pixel's bounding box using the Sutherland-Hodgman algorithm
3. **Area Calculation**: Calculate the area of the clipped polygon using the shoelace formula
4. **Coverage Fraction**: Divide by pixel area to get exact coverage fraction

## Implementation

### Sutherland-Hodgman Clipping

The Sutherland-Hodgman algorithm clips a polygon against a convex region (in our case, a rectangular pixel) by iteratively clipping against each edge of the region:

```
For each edge of the rectangle:
    For each polygon edge:
        If both vertices inside: keep second vertex
        If leaving (first in, second out): add intersection point
        If entering (first out, second in): add intersection + second vertex
        If both outside: skip
```

### Shoelace Formula

Area calculation uses the shoelace formula (also called the surveyor's formula):

```
Area = |Σ(x[i] * y[i+1] - x[i+1] * y[i])| / 2
```

This is O(n) for n vertices and provides exact area for any simple polygon.

## Performance Characteristics

### Time Complexity
- Per pixel: O(E) where E = number of polygon edges
- Only processes edge pixels (typically <5% of touched pixels)
- No sampling overhead (unlike scanline method)

### Space Complexity
- O(E) for clipping buffers
- Reuses buffers across all pixels

### Accuracy
- **Exact** - no approximation error
- Limited only by floating-point precision
- No sampling parameter needed

## Benchmark Results

Tested on a 10-vertex polygon with various resolutions:

### 100x100 Resolution (532 edge pixels)
- **Clipping**: 0.0090s (EXACT)
- Scanline (n=10): 0.0101s (error: 0.000094)
- Super-sampling (10x): 0.0185s (error: 0.000224)

### 200x200 Resolution (1051 edge pixels)
- **Clipping**: 0.0122s (EXACT)
- Scanline (n=10): 0.0131s (error: 0.000067)
- Super-sampling (10x): 0.0259s (error: 0.000132)

### 500x500 Resolution (2663 edge pixels)
- **Clipping**: 0.0241s (EXACT)
- Scanline (n=10): 0.0253s (error: 0.000029)
- Super-sampling (10x): 0.0972s (error: 0.000055)

## Key Findings

1. **Clipping is faster than scanline** despite being exact
   - 1.05-1.13x faster across all resolutions
   - No sampling overhead
   - Simpler per-pixel operations

2. **Clipping scales better than super-sampling**
   - At 500x500: 4.0x faster than super-sampling
   - Gap widens at higher resolutions

3. **No accuracy trade-off**
   - Scanline and super-sampling have approximation errors
   - Clipping is exact (within floating-point precision)

## Why Clipping is Faster Than Scanline

1. **No Sampling**: Scanline method requires n_samples horizontal lines per pixel, each requiring polygon intersection tests. Clipping computes the exact answer directly.

2. **Simpler Operations**: Clipping uses only line-segment clipping (simple comparisons and linear interpolation). Scanline requires sorting intersections and computing coverage integrals.

3. **Better Cache Behavior**: Clipping processes one polygon edge at a time against all pixel boundaries. Scanline processes many sample lines, each touching many edges.

4. **No Redundant Work**: Each polygon edge is clipped once per pixel. Scanline tests each edge against multiple sample lines.

## Usage

```python
from indicator_summary.spatial import calculate_pixel_coverage_clip

# Exact coverage - no parameters needed!
coverage = calculate_pixel_coverage_clip(gdf, profile)
```

Compare with other methods:

```python
# Super-sampling - fast but approximate
coverage_approx = calculate_pixel_coverage(gdf, profile, supersample_factor=10)

# Scanline - accurate with sampling but slower than clipping
coverage_scanline = calculate_pixel_coverage_scanline(gdf, profile, n_samples=10)

# Clipping - exact and fastest
coverage_exact = calculate_pixel_coverage_clip(gdf, profile)
```

## When to Use

**Use Clipping when:**
- You need exact results
- You want the best performance for exact calculations
- Polygons are not extremely complex (< 10,000 edges)

**Use Super-sampling when:**
- Speed is critical and small errors are acceptable
- Processing very simple polygons where approximation error is negligible

**Use Scanline when:**
- You need historical code compatibility
- (Generally, prefer clipping instead)

## Cython Implementation

The implementation is in `indicator_summary/clip_coverage_cython.pyx` and uses:

- `nogil` blocks for parallel processing potential
- Memory views for zero-copy NumPy array access
- Stack-allocated buffers with reuse
- C-level loops with no Python overhead

## Compilation

```bash
python3 setup.py build_ext --inplace
```

The extension is automatically imported if available. If not compiled, a helpful error message guides compilation.

## Conclusion

The polygon clipping method is the **recommended approach** for pixel coverage calculations:
- ✅ Exact results
- ✅ Fastest for exact calculations
- ✅ No parameters to tune
- ✅ Simple, well-understood algorithm
- ✅ Scales well with resolution

This addresses the original problem of "taking hours to compute" for large/complex geometries by providing an exact method that's actually faster than the approximate alternatives.
