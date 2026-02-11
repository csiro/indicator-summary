# cython: language_level=3
# cython: boundscheck=False
# cython: wraparound=False
# cython: cdivision=True

"""
Cython-optimized spatial operations for high-performance pixel coverage calculations.

This module provides Cython implementations of computationally intensive operations
for calculating exact pixel coverage fractions. Use this when super-sampling 
approximation is insufficient.

To compile:
    python setup.py build_ext --inplace
"""

import numpy as np
cimport numpy as np
from libc.math cimport fmin, fmax

ctypedef np.float64_t DTYPE_t
ctypedef np.int64_t INT_t


cdef inline DTYPE_t polygon_area(DTYPE_t[:, :] coords) nogil:
    """
    Calculate polygon area using shoelace formula.
    Assumes coords is Nx2 array of (x, y) coordinates.
    """
    cdef int n = coords.shape[0]
    cdef DTYPE_t area = 0.0
    cdef int i, j
    
    for i in range(n):
        j = (i + 1) % n
        area += coords[i, 0] * coords[j, 1]
        area -= coords[j, 0] * coords[i, 1]
    
    return abs(area) * 0.5


cdef inline bint point_in_polygon(DTYPE_t x, DTYPE_t y, DTYPE_t[:, :] poly) nogil:
    """
    Ray casting algorithm to determine if point is inside polygon.
    """
    cdef int n = poly.shape[0]
    cdef bint inside = False
    cdef DTYPE_t x1, y1, x2, y2
    cdef int i, j = n - 1
    
    for i in range(n):
        x1 = poly[j, 0]
        y1 = poly[j, 1]
        x2 = poly[i, 0]
        y2 = poly[i, 1]
        
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
            inside = not inside
        
        j = i
    
    return inside


def calculate_pixel_coverage_cython(
    double[:, :] polygon_coords,
    double[:] pixel_xs,
    double[:] pixel_ys,
    double pixel_width,
    double pixel_height,
    int grid_size=20
):
    """
    Calculate pixel coverage fractions using Cython for maximum performance.
    
    This function uses a fine grid sampling approach within each pixel to estimate
    the fraction covered by a polygon. It's much faster than Shapely-based 
    intersection calculations.
    
    Parameters
    ----------
    polygon_coords : np.ndarray (N, 2)
        Polygon coordinates as (x, y) pairs. Should form a closed ring.
    pixel_xs : np.ndarray (M,)
        X-coordinates of pixel centers.
    pixel_ys : np.ndarray (M,)
        Y-coordinates of pixel centers.
    pixel_width : float
        Width of each pixel in coordinate units.
    pixel_height : float
        Height of each pixel in coordinate units.
    grid_size : int, optional
        Number of sample points per dimension within each pixel (default: 20).
        Total samples per pixel = grid_size^2.
    
    Returns
    -------
    np.ndarray (M,)
        Coverage fraction for each pixel (0.0 to 1.0).
    """
    cdef int n_pixels = pixel_xs.shape[0]
    cdef np.ndarray[DTYPE_t, ndim=1] coverage = np.zeros(n_pixels, dtype=np.float64)
    cdef double[:] coverage_view = coverage
    
    cdef double x_min, x_max, y_min, y_max
    cdef double dx, dy, sample_x, sample_y
    cdef int i, ix, iy, count
    cdef double total_samples = <double>(grid_size * grid_size)
    
    dx = pixel_width / grid_size
    dy = pixel_height / grid_size
    
    # Process each pixel
    with nogil:
        for i in range(n_pixels):
            # Pixel bounds
            x_min = pixel_xs[i] - pixel_width * 0.5
            x_max = pixel_xs[i] + pixel_width * 0.5
            y_min = pixel_ys[i] - pixel_height * 0.5
            y_max = pixel_ys[i] + pixel_height * 0.5
            
            count = 0
            
            # Sample grid within pixel
            for ix in range(grid_size):
                sample_x = x_min + (ix + 0.5) * dx
                for iy in range(grid_size):
                    sample_y = y_min + (iy + 0.5) * dy
                    
                    if point_in_polygon(sample_x, sample_y, polygon_coords):
                        count += 1
            
            coverage_view[i] = count / total_samples
    
    return coverage


def sutherland_hodgman_clip(
    double[:, :] subject_polygon,
    double clip_x_min,
    double clip_x_max,
    double clip_y_min,
    double clip_y_max
):
    """
    Clip a polygon against a rectangular window using Sutherland-Hodgman algorithm.
    
    This can be used for exact pixel-polygon intersection area calculation.
    
    Parameters
    ----------
    subject_polygon : np.ndarray (N, 2)
        Polygon to clip, as (x, y) coordinate pairs.
    clip_x_min, clip_x_max, clip_y_min, clip_y_max : float
        Bounds of the clipping rectangle.
    
    Returns
    -------
    np.ndarray (M, 2)
        Clipped polygon coordinates. Empty if no intersection.
    """
    cdef list output_list = []
    cdef int i
    
    # Convert to list for easier manipulation
    for i in range(subject_polygon.shape[0]):
        output_list.append((subject_polygon[i, 0], subject_polygon[i, 1]))
    
    # Clip against each edge
    output_list = _clip_polygon_edge(output_list, 0, clip_x_min)  # Left
    output_list = _clip_polygon_edge(output_list, 1, clip_x_max)  # Right
    output_list = _clip_polygon_edge(output_list, 2, clip_y_min)  # Bottom
    output_list = _clip_polygon_edge(output_list, 3, clip_y_max)  # Top
    
    if len(output_list) == 0:
        return np.array([], dtype=np.float64).reshape(0, 2)
    
    return np.array(output_list, dtype=np.float64)


cdef list _clip_polygon_edge(list polygon, int edge, double bound):
    """Helper function to clip polygon against one edge."""
    cdef list output = []
    cdef int n = len(polygon)
    cdef double x1, y1, x2, y2, t, x_int, y_int
    cdef bint inside1, inside2
    cdef int i
    
    if n == 0:
        return []
    
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        
        if edge == 0:  # Left
            inside1 = x1 >= bound
            inside2 = x2 >= bound
        elif edge == 1:  # Right
            inside1 = x1 <= bound
            inside2 = x2 <= bound
        elif edge == 2:  # Bottom
            inside1 = y1 >= bound
            inside2 = y2 >= bound
        else:  # Top
            inside1 = y1 <= bound
            inside2 = y2 <= bound
        
        if inside1 and inside2:
            output.append((x2, y2))
        elif inside1 and not inside2:
            # Compute intersection
            if edge == 0 or edge == 1:  # Vertical edge
                t = (bound - x1) / (x2 - x1)
                y_int = y1 + t * (y2 - y1)
                output.append((bound, y_int))
            else:  # Horizontal edge
                t = (bound - y1) / (y2 - y1)
                x_int = x1 + t * (x2 - x1)
                output.append((x_int, bound))
        elif not inside1 and inside2:
            # Compute intersection
            if edge == 0 or edge == 1:  # Vertical edge
                t = (bound - x1) / (x2 - x1)
                y_int = y1 + t * (y2 - y1)
                output.append((bound, y_int))
            else:  # Horizontal edge
                t = (bound - y1) / (y2 - y1)
                x_int = x1 + t * (x2 - x1)
                output.append((x_int, bound))
            output.append((x2, y2))
    
    return output
