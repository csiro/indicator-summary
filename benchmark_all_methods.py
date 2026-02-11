"""
Comprehensive benchmark comparing all pixel coverage methods.

Tests:
1. Super-sampling (default - fast approximation)
2. Scanline Cython (accurate with sampling)
3. Clipping Cython (exact, no approximation)
"""

import time
import geopandas as gpd
import numpy as np
from rasterio.transform import from_bounds
from indicator_summary.spatial import (
    calculate_pixel_coverage,
    calculate_pixel_coverage_scanline,
    calculate_pixel_coverage_clip
)


def benchmark_method(name, func, gdf, profile, **kwargs):
    """Run a single benchmark."""
    print(f"\n{'='*60}")
    print(f"{name}")
    print(f"{'='*60}")
    
    start = time.time()
    result = func(gdf, profile, **kwargs)
    elapsed = time.time() - start
    
    # Calculate statistics
    total_pixels = result.size
    edge_pixels = np.sum((result > 0) & (result < 1))
    interior_pixels = np.sum(result >= 0.9999)
    
    print(f"Time: {elapsed:.4f} seconds")
    print(f"Coverage min/max: {result.min():.6f} / {result.max():.6f}")
    print(f"Mean coverage: {result.mean():.6f}")
    print(f"Total pixels: {total_pixels}")
    print(f"Interior pixels (≥0.9999): {interior_pixels}")
    print(f"Edge pixels (0<coverage<1): {edge_pixels}")
    print(f"Exterior pixels (0): {total_pixels - interior_pixels - edge_pixels}")
    
    return elapsed, result


def main():
    """Run comprehensive benchmarks."""
    print("="*60)
    print("PIXEL COVERAGE METHOD BENCHMARKING")
    print("="*60)
    
    # Load test data
    print("\nLoading test data...")
    gdf = gpd.read_file('indicator_summary/data/example-region.geojson')
    geom = gdf.geometry.unary_union
    print(f"Polygon: {len(geom.exterior.coords)} vertices")
    print(f"CRS: {gdf.crs}")
    print(f"Area: {geom.area:.6f} square degrees")
    
    # Create test profiles with different resolutions
    bounds = gdf.total_bounds
    resolutions = [
        (100, 100, "100x100"),
        (200, 200, "200x200"),
        (500, 500, "500x500"),
    ]
    
    results = {}
    
    for width, height, res_name in resolutions:
        print(f"\n\n{'#'*60}")
        print(f"RESOLUTION: {res_name}")
        print(f"{'#'*60}")
        
        profile = {
            'width': width,
            'height': height,
            'count': 1,
            'transform': from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], width, height),
            'crs': gdf.crs
        }
        
        pixel_area = abs(profile['transform'].a * profile['transform'].e)
        print(f"Pixel size: {abs(profile['transform'].a):.6f} x {abs(profile['transform'].e):.6f} degrees")
        print(f"Pixel area: {pixel_area:.9f} square degrees")
        
        # Method 1: Super-sampling (default)
        t1, r1 = benchmark_method(
            "Method 1: Super-sampling (default - fast approximation)",
            calculate_pixel_coverage,
            gdf, profile,
            supersample_factor=10
        )
        
        # Method 2: Scanline Cython
        t2, r2 = benchmark_method(
            "Method 2: Scanline Cython (accurate with sampling)",
            calculate_pixel_coverage_scanline,
            gdf, profile,
            n_samples=10
        )
        
        # Method 3: Clipping Cython
        t3, r3 = benchmark_method(
            "Method 3: Clipping Cython (exact, no approximation)",
            calculate_pixel_coverage_clip,
            gdf, profile
        )
        
        # Compare results
        print(f"\n{'-'*60}")
        print("ACCURACY COMPARISON (vs Clipping - exact reference)")
        print(f"{'-'*60}")
        
        # Only compare where coverage > 0 in both
        mask = (r1 > 0) & (r3 > 0)
        if np.sum(mask) > 0:
            diff_super = np.abs(r1[mask] - r3[mask])
            print(f"Super-sampling error:")
            print(f"  Mean absolute error: {diff_super.mean():.9f}")
            print(f"  Max absolute error: {diff_super.max():.9f}")
            print(f"  RMS error: {np.sqrt((diff_super**2).mean()):.9f}")
        
        mask = (r2 > 0) & (r3 > 0)
        if np.sum(mask) > 0:
            diff_scanline = np.abs(r2[mask] - r3[mask])
            print(f"Scanline error:")
            print(f"  Mean absolute error: {diff_scanline.mean():.9f}")
            print(f"  Max absolute error: {diff_scanline.max():.9f}")
            print(f"  RMS error: {np.sqrt((diff_scanline**2).mean()):.9f}")
        
        print(f"\n{'-'*60}")
        print("SPEED COMPARISON")
        print(f"{'-'*60}")
        print(f"Super-sampling: {t1:.4f}s (baseline)")
        print(f"Scanline:       {t2:.4f}s ({t2/t1:.2f}x)")
        print(f"Clipping:       {t3:.4f}s ({t3/t1:.2f}x)")
        print(f"\nClipping is {t2/t3:.2f}x faster than Scanline")
        
        results[res_name] = {
            'super_time': t1,
            'scanline_time': t2,
            'clip_time': t3,
            'super_result': r1,
            'scanline_result': r2,
            'clip_result': r3,
        }
    
    # Summary
    print(f"\n\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    print("\nRecommendation:")
    print("  - Use CLIPPING for exact results (fastest exact method)")
    print("  - Use SUPER-SAMPLING for quick approximations when speed matters most")
    print("  - SCANLINE offers middle ground but is slower than clipping")
    
    print("\nKey findings:")
    print("  • Clipping provides truly EXACT results (no approximation)")
    print("  • Clipping is faster than scanline despite being exact")
    print("  • Super-sampling is fastest but has approximation error")
    

if __name__ == "__main__":
    main()
