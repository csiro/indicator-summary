"""
Benchmark pixel coverage calculation methods.
"""

import time
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon
from rasterio import Affine
from indicator_summary.spatial import (
    calculate_pixel_coverage, 
    calculate_pixel_coverage_exact,
    calculate_pixel_coverage_scanline
)


def create_complex_polygon(n_points=100):
    """Create a complex polygon with many vertices."""
    angles = np.linspace(0, 2*np.pi, n_points, endpoint=False)
    # Add some noise to make it more complex
    radii = 50 + 20 * np.sin(5 * angles) + 10 * np.random.random(n_points)
    x = 150 + radii * np.cos(angles)
    y = 150 + radii * np.sin(angles)
    coords = list(zip(x, y))
    return Polygon(coords)


def benchmark_methods():
    """Compare performance of different methods."""
    print("Pixel Coverage Benchmarks")
    print("=" * 60)
    
    # Create test data
    polygon = create_complex_polygon(n_points=200)
    gdf = gpd.GeoDataFrame([{'geometry': polygon}], crs='EPSG:4326')
    
    # Create profile for a high-resolution raster
    profile = {
        'width': 300,
        'height': 300,
        'transform': Affine(1.0, 0.0, 0.0, 0.0, -1.0, 300.0),
        'crs': 'EPSG:4326',
        'count': 1,
    }
    
    print(f"\nTest geometry: Complex polygon with 200 vertices")
    print(f"Raster: 300x300 pixels")
    
    # Test super-sampling methods
    methods = [
        ("Super-sample 5x", 5),
        ("Super-sample 10x", 10),
        ("Super-sample 20x", 20),
    ]
    
    results = {}
    
    for method_name, factor in methods:
        print(f"\n{method_name}:")
        start = time.time()
        coverage = calculate_pixel_coverage(gdf, profile, supersample_factor=factor)
        elapsed = time.time() - start
        
        n_edge = (coverage > 0) & (coverage < 1)
        n_edge_count = n_edge.sum()
        
        print(f"  Time: {elapsed:.3f} seconds")
        print(f"  Edge pixels: {n_edge_count}")
        print(f"  Coverage range: [{coverage.min():.3f}, {coverage.max():.3f}]")
        
        results[method_name] = {
            'time': elapsed,
            'coverage': coverage
        }
    
    # Test scanline method
    scanline_methods = [
        ("Scanline n=5", 5),
        ("Scanline n=10", 10),
        ("Scanline n=20", 20),
    ]
    
    for method_name, n_samples in scanline_methods:
        print(f"\n{method_name}:")
        start = time.time()
        coverage = calculate_pixel_coverage_scanline(gdf, profile, n_samples=n_samples)
        elapsed = time.time() - start
        
        n_edge = (coverage > 0) & (coverage < 1)
        n_edge_count = n_edge.sum()
        
        print(f"  Time: {elapsed:.3f} seconds")
        print(f"  Edge pixels: {n_edge_count}")
        print(f"  Coverage range: [{coverage.min():.3f}, {coverage.max():.3f}]")
        
        results[method_name] = {
            'time': elapsed,
            'coverage': coverage
        }
    
    # Test exact method if we have time
    print(f"\nExact method (Shapely intersections):")
    print("  Warning: This may take several minutes for complex geometries...")
    start = time.time()
    try:
        # Only run for 10 seconds max
        import signal
        
        def timeout_handler(signum, frame):
            raise TimeoutError("Timeout")
        
        signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(10)  # 10 second timeout
        
        try:
            coverage_exact = calculate_pixel_coverage_exact(gdf, profile)
            elapsed = time.time() - start
            signal.alarm(0)  # Cancel alarm
            
            print(f"  Time: {elapsed:.3f} seconds")
            print(f"  Coverage range: [{coverage_exact.min():.3f}, {coverage_exact.max():.3f}]")
            
            # Compare accuracy
            print(f"\n  Accuracy comparison vs exact method:")
            for method_name, factor in methods:
                coverage = results[method_name]['coverage']
                # Compare only where both have data
                diff = np.abs(coverage - coverage_exact)
                print(f"    {method_name}: Mean error = {diff.mean():.4f}, Max error = {diff.max():.4f}")
        
        except TimeoutError:
            signal.alarm(0)
            print(f"  Timed out after 10 seconds (too slow for practical use)")
    
    except Exception as e:
        print(f"  Error: {e}")
    
    # Summary
    print(f"\nSummary:")
    print(f"-" * 60)
    base_time = results["Super-sample 10x"]['time']
    
    print("Super-sampling methods:")
    for method_name in ["Super-sample 5x", "Super-sample 10x", "Super-sample 20x"]:
        t = results[method_name]['time']
        speedup = base_time / t if method_name != "Super-sample 10x" else 1.0
        print(f"  {method_name:20s}: {t:6.3f}s  (speedup: {speedup:5.2f}x)")
    
    print("\nScanline methods:")
    for method_name in ["Scanline n=5", "Scanline n=10", "Scanline n=20"]:
        if method_name in results:
            t = results[method_name]['time']
            speedup = base_time / t
            print(f"  {method_name:20s}: {t:6.3f}s  (speedup: {speedup:5.2f}x)")
    
    print(f"\nRecommendation:")
    print(f"  - For speed: Use super-sampling with factor=5-10")
    print(f"  - For accuracy: Use scanline method with n_samples=10-20")
    print(f"  - For balance: Use scanline with n_samples=10 (best accuracy/speed)")
    print(f"  - For exact: Use exact method (slow, only for small geometries)")


if __name__ == "__main__":
    benchmark_methods()
