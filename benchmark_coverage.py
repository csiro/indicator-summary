#!/usr/bin/env python3
"""
Benchmark script to compare pixel coverage calculation methods.

Usage:
    python benchmark_coverage.py <region_file> <raster_file>
"""

import sys
import time
import geopandas as gpd
import rasterio
from indicator_summary.spatial import (
    calculate_pixel_coverage,
    HAS_CYTHON
)

if HAS_CYTHON:
    from indicator_summary.spatial import calculate_pixel_coverage_exact_cython

print(f"HAS CYTHON: {HAS_CYTHON}")


def benchmark_method(name, func, *args, **kwargs):
    """Benchmark a coverage calculation method."""
    print(f"\n{'='*60}")
    print(f"Testing: {name}")
    print(f"{'='*60}")
    
    start = time.time()
    try:
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        
        print(f"✓ Success")
        print(f"  Time: {elapsed:.2f} seconds")
        print(f"  Coverage range: [{result.min():.4f}, {result.max():.4f}]")
        print(f"  Mean coverage: {result.mean():.4f}")
        print(f"  Edge pixels: {((result > 0) & (result < 1)).sum()}")
        
        return result, elapsed
    except Exception as e:
        print(f"✗ Failed: {e}")
        return None, None


def main():
    if len(sys.argv) != 3:
        print("Usage: python benchmark_coverage.py <region_file> <raster_file>")
        sys.exit(1)
    
    region_file = sys.argv[1]
    raster_file = sys.argv[2]
    
    print(f"Loading region: {region_file}")
    region = gpd.read_file(region_file)
    
    print(f"Loading raster: {raster_file}")
    with rasterio.open(raster_file) as src:
        profile = src.profile
    
    print(f"\nRegion info:")
    print(f"  Geometries: {len(region)}")
    print(f"  CRS: {region.crs}")
    
    print(f"\nRaster info:")
    print(f"  Shape: {profile['height']} x {profile['width']}")
    print(f"  CRS: {profile['crs']}")
    
    results = {}
    
    # Method 1: Super-sampling (default)
    result, elapsed = benchmark_method(
        "Super-sampling (10x) - Default",
        calculate_pixel_coverage,
        region, profile,
        supersample_factor=10
    )
    if result is not None:
        results['supersample_10x'] = (result, elapsed)
    
    # Method 2: Super-sampling (higher accuracy)
    result, elapsed = benchmark_method(
        "Super-sampling (20x) - High Accuracy",
        calculate_pixel_coverage,
        region, profile,
        supersample_factor=20
    )
    if result is not None:
        results['supersample_20x'] = (result, elapsed)
    
    # Method 3: Cython (if available)
    if HAS_CYTHON:
        result, elapsed = benchmark_method(
            "Cython Grid Sampling (20x)",
            calculate_pixel_coverage_exact_cython,
            region, profile,
            grid_size=20
        )
        if result is not None:
            results['cython_20x'] = (result, elapsed)
    else:
        print(f"\n{'='*60}")
        print("Cython method not available")
        print("Install with: pip install cython && pip install -e .[performance]")
        print(f"{'='*60}")
    
    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    
    if 'supersample_10x' in results:
        _, time_10x = results['supersample_10x']
        print(f"Super-sampling (10x): {time_10x:.2f}s - RECOMMENDED")
    
    if 'supersample_20x' in results:
        _, time_20x = results['supersample_20x']
        speedup = time_10x / time_20x if 'supersample_10x' in results else 0
        print(f"Super-sampling (20x): {time_20x:.2f}s ({1/speedup:.2f}x slower, higher accuracy)")
    
    if 'cython_20x' in results:
        _, time_cython = results['cython_20x']
        speedup = time_10x / time_cython if 'supersample_10x' in results else 0
        print(f"Cython (20x): {time_cython:.2f}s ({1/speedup:.2f}x slower than 10x super-sampling)")
    
    # Compare results
    if len(results) >= 2:
        print(f"\n{'='*60}")
        print("ACCURACY COMPARISON")
        print(f"{'='*60}")
        
        ref_result = results['supersample_20x'][0] if 'supersample_20x' in results else results['supersample_10x'][0]
        
        for name, (result, _) in results.items():
            if result is not ref_result:
                diff = abs(result - ref_result)
                print(f"{name} vs reference:")
                print(f"  Mean absolute difference: {diff.mean():.6f}")
                print(f"  Max absolute difference: {diff.max():.6f}")
                print(f"  RMS difference: {(diff**2).mean()**0.5:.6f}")


if __name__ == "__main__":
    main()
