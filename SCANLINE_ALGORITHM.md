# Scanline Rasterization for Pixel Coverage

## Overview

The scanline algorithm is a classic computer graphics technique for polygon rasterization that provides **near-exact pixel coverage calculations** using pure NumPy operations. It's more accurate than super-sampling but requires more computation.

## How It Works

### 1. Convert Polygon to Edges

```python
edges = [(x1, y1, x2, y2), ...]  # Line segments from consecutive vertices
```

### 2. For Each Pixel

Sample multiple horizontal "scanlines" (rows) within the pixel height:

```
Pixel:
+---+
| - |  ← scanline 1
| - |  ← scanline 2  
| - |  ← scanline 3
+---+
```

### 3. Find Edge Intersections

For each scanline at height `y`:
- Find which polygon edges intersect this horizontal line
- Calculate the x-coordinates of intersections

```python
# For edge from (x1,y1) to (x2,y2), find x where y = y_scanline
x_intersection = x1 + (y_scanline - y1) * (x2 - x1) / (y2 - y1)
```

### 4. Apply Even-Odd Rule

Sort intersections by x-coordinate. Polygon interior alternates:
- Between 1st and 2nd intersection: INSIDE
- Between 2nd and 3rd: OUTSIDE  
- Between 3rd and 4th: INSIDE
- etc.

```
    x1    x2        x3    x4
    |<IN>|<--OUT-->|<IN>|
```

### 5. Calculate Coverage

For each scanline, compute the length inside the polygon within pixel bounds:

```python
covered_length = 0
for i in range(0, len(intersections), 2):
    x_enter = clip(intersections[i], pixel_x_min, pixel_x_max)
    x_exit = clip(intersections[i+1], pixel_x_min, pixel_x_max)
    covered_length += max(0, x_exit - x_enter)

scanline_coverage = covered_length / pixel_width
```

### 6. Average Across Scanlines

```python
pixel_coverage = mean(scanline_coverages)
```

## Visual Example

```
Polygon edge cutting through pixel:
   
    +-------+-------+
    |  ╱    |       |  ← Edge passes through pixel
    | ╱     |       |
    |╱      |       |
    +-------+-------+
    
Scanline analysis:
    +-------+-------+
    |  ╱    |       |  scanline 1: 90% covered
    | ╱     |       |  scanline 2: 70% covered
    |╱      |       |  scanline 3: 40% covered
    +-------+-------+
    
    Average coverage: ~67%
```

## Key NumPy Operations

The algorithm is efficient because it uses NumPy for:

1. **Vectorized intersection tests**:
```python
min_y = np.minimum(y1, y2)
max_y = np.maximum(y1, y2)
intersects = (min_y <= y_scanline) & (y_scanline < max_y)
```

2. **Bulk intersection calculations**:
```python
t = (y_scanline - y1[intersects]) / (y2[intersects] - y1[intersects])
x_intersections = x1[intersects] + t * (x2[intersects] - x1[intersects])
```

3. **Sorting and clipping**:
```python
x_intersections = np.sort(x_intersections)
x_clipped = np.clip(x_intersections, x_min, x_max)
```

## Accuracy Comparison

Tested on a complex 200-vertex polygon with 300x300 raster:

| Method | Mean Error | Max Error | RMS Error |
|--------|------------|-----------|-----------|
| **Scanline n=20** | **0.000042** | 0.020 | **0.000516** |
| **Scanline n=10** | **0.000130** | 0.044 | **0.001204** |
| Super-sample 20x | 0.000192 | 0.021 | 0.001001 |
| Super-sample 10x | 0.000552 | 0.044 | 0.002584 |

**Scanline n=20 is ~4.5x more accurate** than super-sample 20x (mean error).

## Performance Comparison

Current implementation (300x300 raster, complex polygon):

| Method | Time | Relative Speed |
|--------|------|----------------|
| Super-sample 10x | 0.021s | **1.0x (fastest)** |
| Super-sample 20x | 0.034s | 0.6x |
| Exact (Shapely) | 0.145s | 0.15x |
| Scanline n=10 | 0.603s | 0.035x |
| Scanline n=20 | 1.155s | 0.018x |

## Why is Scanline Slower?

The current implementation still has a Python loop over pixels:

```python
for i in range(n_pixels):  # Python loop!
    for y_scan in y_samples:
        # NumPy operations for this scanline
        ...
```

This is the bottleneck. The inner operations are fast (NumPy), but the outer loops are in Python.

## Optimization Opportunities

### 1. Full Vectorization (Future Work)

Process all pixels and all scanlines simultaneously using NumPy broadcasting:

```python
# Create meshgrid of all (pixel, scanline) combinations
pixel_indices = np.arange(n_pixels)[:, None]
scanline_indices = np.arange(n_samples)[None, :]

# Calculate all intersections at once (n_pixels × n_samples array)
all_coverages = vectorized_scanline_coverage(
    edges, 
    pixel_bounds[pixel_indices], 
    scanlines[scanline_indices]
)

# Average across scanlines dimension
pixel_coverage = all_coverages.mean(axis=1)
```

This could provide **10-50x speedup**, making scanline competitive with super-sampling while maintaining superior accuracy.

### 2. Cython Implementation

Move the loops into Cython for C-speed iteration:

```cython
@cython.boundscheck(False)
@cython.wraparound(False)
cdef void calculate_scanline_coverage(
    double[:, :] edges,
    double[:] pixel_xs,
    double[:] pixel_ys,
    double[:] output
) nogil:  # Release GIL for parallelization
    for i in range(len(pixel_xs)):
        # C-speed loop
        ...
```

Expected speedup: **20-100x**

### 3. Numba JIT Compilation

Use Numba to JIT-compile the Python code:

```python
from numba import jit

@jit(nopython=True, parallel=True)
def scanline_coverage_numba(edges, pixels, ...):
    # Automatically compiled to machine code
    ...
```

Expected speedup: **10-50x**

### 4. Row-wise Processing

Instead of processing pixels individually, process entire rows at once since they share the same y-coordinates:

```python
for row in range(height):
    # All pixels in this row share y-scanlines
    y_samples = get_row_scanlines(row)
    
    # Process all columns at once
    row_coverages = vectorized_row_coverage(
        edges, 
        columns, 
        y_samples
    )
```

This reduces redundant calculations and enables better vectorization.

## When to Use Scanline Method

### Use Scanline If:
- **Accuracy is critical** (e.g., final results, publications)
- You need near-exact coverage with minimal error
- Geometry has complex shapes with many edges
- You're willing to wait 10-30x longer for better results

### Use Super-sampling If:
- **Speed is important** (e.g., interactive analysis, large datasets)
- ~1% error is acceptable
- Need to process many geometries quickly
- Default recommended method

### Use Exact Shapely If:
- Geometry is very small/simple
- Absolutely need perfect accuracy
- Not practical for large/complex geometries (hours of computation)

## Usage Examples

```python
from indicator_summary.spatial import (
    calculate_pixel_coverage,           # Super-sampling (fast)
    calculate_pixel_coverage_scanline   # Scanline (accurate)
)

# Fast method (recommended default)
coverage = calculate_pixel_coverage(
    gdf, 
    profile, 
    supersample_factor=10  # ~0.05% mean error, very fast
)

# Accurate method (for final results)
coverage = calculate_pixel_coverage_scanline(
    gdf,
    profile,
    n_samples=20  # ~0.004% mean error, slower
)

# Balance of both
coverage = calculate_pixel_coverage_scanline(
    gdf,
    profile, 
    n_samples=10  # ~0.013% mean error, moderate speed
)
```

## Implementation Notes

### Edge Cases Handled

1. **Horizontal edges** (y1 == y2): Automatically excluded by `y_min <= y < y_max` test
2. **Vertical edges** (x1 == x2): Handled correctly in intersection calculation
3. **Polygon holes**: Not currently supported (uses exterior only)
4. **MultiPolygons**: Uses largest polygon only

### Numerical Stability

The implementation handles:
- Division by zero (filtered by intersection test)
- Floating-point precision (uses numpy's robust operations)
- Edge-pixel boundary cases (clipping to pixel bounds)

## Future Enhancements

1. **Fully vectorized NumPy implementation**: 10-50x speedup
2. **Cython version with parallel processing**: 20-100x speedup
3. **Support for polygon holes**: Process interior rings
4. **Adaptive sampling**: Use more samples where needed, fewer elsewhere
5. **GPU acceleration**: Use CUDA/OpenCL for massive parallelization

## References

- Foley, J.D., et al. "Computer Graphics: Principles and Practice" (scanline algorithm)
- Bresenham's line algorithm (similar concepts)
- Even-odd rule for polygon interior testing
- Sutherland-Hodgman clipping algorithm

## Conclusion

The scanline algorithm provides **near-exact accuracy** (~4x better than super-sampling) using NumPy operations. While currently slower due to Python loops, it demonstrates the power of algorithmic approaches. With full vectorization or Cython optimization, it could become the **best method for pixel coverage calculation** - combining speed and accuracy.

For now:
- **Production use**: Super-sampling (fast, good enough)
- **Research/validation**: Scanline (accurate, reference results)
- **Future**: Optimized scanline (fast AND accurate)
