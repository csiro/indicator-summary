"""
Test pixel coverage calculation methods.
"""

import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon, box
from rasterio import Affine
from indicator_summary.spatial import calculate_pixel_coverage


def test_simple_square():
    """Test with a simple square that covers pixels perfectly."""
    # Create a simple square polygon
    # Covers exactly 2x2 pixels
    square = Polygon([(0, 0), (2, 0), (2, 2), (0, 2)])
    gdf = gpd.GeoDataFrame([{'geometry': square}], crs='EPSG:4326')
    
    # Create a profile for a 4x4 raster with 1-unit pixels
    profile = {
        'width': 4,
        'height': 4,
        'transform': Affine(1.0, 0.0, 0.0, 0.0, -1.0, 4.0),
        'crs': 'EPSG:4326',
        'count': 1,
    }
    
    # Calculate coverage
    coverage = calculate_pixel_coverage(gdf, profile, supersample_factor=10)
    
    # The function returns just the window containing the geometry
    # The 2x2 square should cover exactly 4 pixels completely
    expected = np.array([
        [1.0, 1.0],
        [1.0, 1.0],
    ])
    
    # Allow small numerical error
    assert coverage.shape == (2, 2), f"Expected shape (2,2), got {coverage.shape}"
    assert np.allclose(coverage.filled(0), expected, atol=0.05), \
        f"Coverage doesn't match expected:\n{coverage.filled(0)}\nvs\n{expected}"
    
    print("✓ Simple square test passed")


def test_partial_coverage():
    """Test with a polygon that partially covers pixels."""
    # Create a small square in the center of a pixel
    # Should give partial coverage
    small_square = Polygon([(0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75)])
    gdf = gpd.GeoDataFrame([{'geometry': small_square}], crs='EPSG:4326')
    
    profile = {
        'width': 2,
        'height': 2,
        'transform': Affine(1.0, 0.0, 0.0, 0.0, -1.0, 2.0),
        'crs': 'EPSG:4326',
        'count': 1,
    }
    
    coverage = calculate_pixel_coverage(gdf, profile, supersample_factor=20)
    
    # The small square covers 0.5 x 0.5 = 0.25 of the pixel
    # Only the top-left pixel should have coverage
    assert coverage[0, 0] > 0.2 and coverage[0, 0] < 0.3, \
        f"Expected ~0.25 coverage, got {coverage[0, 0]}"
    
    print("✓ Partial coverage test passed")


def test_diagonal():
    """Test with a diagonal polygon crossing multiple pixels."""
    # Triangle covering part of the raster
    triangle = Polygon([(0, 0), (3, 0), (0, 3)])
    gdf = gpd.GeoDataFrame([{'geometry': triangle}], crs='EPSG:4326')
    
    profile = {
        'width': 4,
        'height': 4,
        'transform': Affine(1.0, 0.0, 0.0, 0.0, -1.0, 4.0),
        'crs': 'EPSG:4326',
        'count': 1,
    }
    
    coverage = calculate_pixel_coverage(gdf, profile, supersample_factor=10)
    
    # Check that we have interior, edge, and exterior pixels
    # Use filled array to handle masked values
    coverage_filled = coverage.filled(0)
    full_coverage = coverage_filled >= 0.95
    no_coverage = coverage_filled <= 0.05
    partial_coverage = (coverage_filled > 0.05) & (coverage_filled < 0.95)
    
    # Since this returns only the window, all pixels should be either full or partial coverage
    assert full_coverage.sum() > 0, "Should have some fully covered pixels"
    assert partial_coverage.sum() > 0, "Should have some partially covered pixels"
    
    print("✓ Diagonal test passed")
    print(f"  Full coverage pixels: {full_coverage.sum()}")
    print(f"  Partial coverage pixels: {partial_coverage.sum()}")
    print(f"  No coverage pixels: {no_coverage.sum()}")


def test_supersample_factors():
    """Test different super-sampling factors."""
    # Simple square
    square = Polygon([(0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)])
    gdf = gpd.GeoDataFrame([{'geometry': square}], crs='EPSG:4326')
    
    profile = {
        'width': 3,
        'height': 3,
        'transform': Affine(1.0, 0.0, 0.0, 0.0, -1.0, 3.0),
        'crs': 'EPSG:4326',
        'count': 1,
    }
    
    # Test with different factors
    results = {}
    for factor in [5, 10, 20]:
        coverage = calculate_pixel_coverage(gdf, profile, supersample_factor=factor)
        results[factor] = coverage
        print(f"  Factor {factor}: center pixel = {coverage[1, 1]:.4f}")
    
    # Higher factors should be similar (converge)
    diff_10_20 = abs(results[10][1, 1] - results[20][1, 1])
    assert diff_10_20 < 0.02, f"Factors 10 and 20 should converge (diff={diff_10_20})"
    
    print("✓ Super-sample factor test passed")


if __name__ == "__main__":
    print("Running pixel coverage tests...\n")
    
    test_simple_square()
    test_partial_coverage()
    test_diagonal()
    test_supersample_factors()
    
    print("\n✓ All tests passed!")
