# cython: language_level=3
# cython: boundscheck=False
# cython: wraparound=False
# cython: cdivision=True
# cython: initializedcheck=False

"""
High-performance pixel coverage using polygon clipping approach.

This module implements exact pixel coverage by:
1. Clipping the polygon to each pixel's bounding box (Sutherland-Hodgman algorithm)
2. Calculating the area of the clipped polygon (Shoelace formula)
3. Dividing by pixel area

This is exact (no approximation) and very fast in Cython.
"""

import numpy as np
cimport numpy as cnp
from libc.math cimport fabs
from libc.stdlib cimport malloc, free

ctypedef cnp.float64_t DTYPE_t


cdef inline DTYPE_t shoelace_area(DTYPE_t* x, DTYPE_t* y, int n) nogil:
    """
    Calculate polygon area using shoelace formula.
    
    Parameters
    ----------
    x, y : arrays of vertex coordinates
    n : number of vertices
    
    Returns
    -------
    area : float (always positive)
    """
    cdef DTYPE_t area = 0.0
    cdef int i, j
    
    for i in range(n):
        j = (i + 1) % n
        area += x[i] * y[j]
        area -= x[j] * y[i]
    
    return fabs(area) * 0.5


cdef int clip_polygon_to_edge(
    DTYPE_t* in_x,
    DTYPE_t* in_y,
    int n_in,
    DTYPE_t* out_x,
    DTYPE_t* out_y,
    int edge,
    DTYPE_t bound
) nogil:
    """
    Clip polygon against one edge of a rectangle.
    
    Uses Sutherland-Hodgman algorithm.
    
    Parameters
    ----------
    in_x, in_y : input polygon vertices
    n_in : number of input vertices
    out_x, out_y : output buffer for clipped vertices
    edge : which edge (0=left, 1=right, 2=bottom, 3=top)
    bound : position of the edge
    
    Returns
    -------
    n_out : number of output vertices (0 if completely clipped)
    """
    cdef int n_out = 0
    cdef int i, j
    cdef DTYPE_t x1, y1, x2, y2
    cdef int inside1, inside2
    cdef DTYPE_t t, x_int, y_int
    
    if n_in == 0:
        return 0
    
    for i in range(n_in):
        j = (i + 1) % n_in
        x1 = in_x[i]
        y1 = in_y[i]
        x2 = in_x[j]
        y2 = in_y[j]
        
        # Determine if vertices are inside
        if edge == 0:  # Left edge (x >= bound)
            inside1 = x1 >= bound
            inside2 = x2 >= bound
        elif edge == 1:  # Right edge (x <= bound)
            inside1 = x1 <= bound
            inside2 = x2 <= bound
        elif edge == 2:  # Bottom edge (y >= bound)
            inside1 = y1 >= bound
            inside2 = y2 >= bound
        else:  # Top edge (y <= bound)
            inside1 = y1 <= bound
            inside2 = y2 <= bound
        
        if inside1 and inside2:
            # Both inside: add second vertex
            out_x[n_out] = x2
            out_y[n_out] = y2
            n_out += 1
        elif inside1 and not inside2:
            # Leaving: add intersection point
            if edge == 0 or edge == 1:  # Vertical edge
                if fabs(x2 - x1) > 1e-10:
                    t = (bound - x1) / (x2 - x1)
                    x_int = bound
                    y_int = y1 + t * (y2 - y1)
                    out_x[n_out] = x_int
                    out_y[n_out] = y_int
                    n_out += 1
            else:  # Horizontal edge
                if fabs(y2 - y1) > 1e-10:
                    t = (bound - y1) / (y2 - y1)
                    x_int = x1 + t * (x2 - x1)
                    y_int = bound
                    out_x[n_out] = x_int
                    out_y[n_out] = y_int
                    n_out += 1
        elif not inside1 and inside2:
            # Entering: add intersection point and second vertex
            if edge == 0 or edge == 1:  # Vertical edge
                if fabs(x2 - x1) > 1e-10:
                    t = (bound - x1) / (x2 - x1)
                    x_int = bound
                    y_int = y1 + t * (y2 - y1)
                    out_x[n_out] = x_int
                    out_y[n_out] = y_int
                    n_out += 1
            else:  # Horizontal edge
                if fabs(y2 - y1) > 1e-10:
                    t = (bound - y1) / (y2 - y1)
                    x_int = x1 + t * (x2 - x1)
                    y_int = bound
                    out_x[n_out] = x_int
                    out_y[n_out] = y_int
                    n_out += 1
            out_x[n_out] = x2
            out_y[n_out] = y2
            n_out += 1
        # else: both outside, add nothing
    
    return n_out


cdef DTYPE_t clip_polygon_to_rectangle(
    DTYPE_t[:, :] polygon_coords,
    DTYPE_t x_min,
    DTYPE_t x_max,
    DTYPE_t y_min,
    DTYPE_t y_max,
    DTYPE_t* buffer_x1,
    DTYPE_t* buffer_y1,
    DTYPE_t* buffer_x2,
    DTYPE_t* buffer_y2,
    int max_vertices
) nogil:
    """
    Clip polygon to rectangle and return area.
    
    Uses Sutherland-Hodgman algorithm to clip against all 4 edges,
    then calculates area using shoelace formula.
    
    Parameters
    ----------
    polygon_coords : (N, 2) array of polygon vertices
    x_min, x_max, y_min, y_max : rectangle bounds
    buffer_x1, buffer_y1, buffer_x2, buffer_y2 : work buffers
    max_vertices : size of buffers
    
    Returns
    -------
    area : float, area of clipped polygon (0 if no intersection)
    """
    cdef int n_vertices = polygon_coords.shape[0]
    cdef int n_current, n_next
    cdef int i
    cdef DTYPE_t* current_x
    cdef DTYPE_t* current_y
    cdef DTYPE_t* next_x
    cdef DTYPE_t* next_y
    cdef DTYPE_t* temp
    
    # Start with original polygon in buffer1
    for i in range(n_vertices):
        buffer_x1[i] = polygon_coords[i, 0]
        buffer_y1[i] = polygon_coords[i, 1]
    n_current = n_vertices
    
    # Point to current buffers
    current_x = buffer_x1
    current_y = buffer_y1
    next_x = buffer_x2
    next_y = buffer_y2
    
    # Clip against left edge (x >= x_min)
    n_next = clip_polygon_to_edge(current_x, current_y, n_current, 
                                   next_x, next_y, 0, x_min)
    if n_next == 0:
        return 0.0
    n_current = n_next
    
    # Swap buffers
    temp = current_x
    current_x = next_x
    next_x = temp
    temp = current_y
    current_y = next_y
    next_y = temp
    
    # Clip against right edge (x <= x_max)
    n_next = clip_polygon_to_edge(current_x, current_y, n_current,
                                   next_x, next_y, 1, x_max)
    if n_next == 0:
        return 0.0
    n_current = n_next
    
    # Swap buffers
    temp = current_x
    current_x = next_x
    next_x = temp
    temp = current_y
    current_y = next_y
    next_y = temp
    
    # Clip against bottom edge (y >= y_min)
    n_next = clip_polygon_to_edge(current_x, current_y, n_current,
                                   next_x, next_y, 2, y_min)
    if n_next == 0:
        return 0.0
    n_current = n_next
    
    # Swap buffers
    temp = current_x
    current_x = next_x
    next_x = temp
    temp = current_y
    current_y = next_y
    next_y = temp
    
    # Clip against top edge (y <= y_max)
    n_next = clip_polygon_to_edge(current_x, current_y, n_current,
                                   next_x, next_y, 3, y_max)
    if n_next == 0:
        return 0.0
    
    # Calculate area of clipped polygon
    return shoelace_area(next_x, next_y, n_next)


def calculate_pixel_coverage_clip(
    cnp.ndarray[DTYPE_t, ndim=2] polygon_coords,
    cnp.ndarray[DTYPE_t, ndim=1] pixel_x_centers,
    cnp.ndarray[DTYPE_t, ndim=1] pixel_y_centers,
    DTYPE_t pixel_width,
    DTYPE_t pixel_height
):
    """
    Calculate exact pixel coverage using polygon clipping.
    
    This is the main entry point for the clipping-based algorithm.
    It provides exact results (no approximation) and is very fast.
    
    Algorithm:
    1. For each pixel, clip the polygon to the pixel's bounding box
    2. Calculate the area of the clipped polygon
    3. Divide by pixel area to get coverage fraction
    
    Parameters
    ----------
    polygon_coords : np.ndarray (N, 2)
        Polygon coordinates as (x, y) pairs.
    pixel_x_centers : np.ndarray (M,)
        X coordinates of pixel centers.
    pixel_y_centers : np.ndarray (M,)
        Y coordinates of pixel centers.
    pixel_width : float
        Width of each pixel.
    pixel_height : float
        Height of each pixel.
        
    Returns
    -------
    np.ndarray (M,)
        Exact coverage fraction for each pixel (0.0 to 1.0).
    """
    cdef int n_pixels = pixel_x_centers.shape[0]
    cdef int n_coords = polygon_coords.shape[0]
    cdef cnp.ndarray[DTYPE_t, ndim=1] coverages = np.zeros(n_pixels, dtype=np.float64)
    cdef DTYPE_t[:] coverages_view = coverages
    cdef DTYPE_t[:, :] coords_view = polygon_coords
    cdef DTYPE_t[:] pixel_x_view = pixel_x_centers
    cdef DTYPE_t[:] pixel_y_view = pixel_y_centers
    
    # Allocate work buffers
    # Maximum vertices after clipping a convex polygon against a rectangle is original + 4
    # For safety, allocate more for non-convex polygons
    cdef int max_vertices = max(n_coords * 2, 100)
    cdef DTYPE_t* buffer_x1 = <DTYPE_t*>malloc(max_vertices * sizeof(DTYPE_t))
    cdef DTYPE_t* buffer_y1 = <DTYPE_t*>malloc(max_vertices * sizeof(DTYPE_t))
    cdef DTYPE_t* buffer_x2 = <DTYPE_t*>malloc(max_vertices * sizeof(DTYPE_t))
    cdef DTYPE_t* buffer_y2 = <DTYPE_t*>malloc(max_vertices * sizeof(DTYPE_t))
    
    if buffer_x1 == NULL or buffer_y1 == NULL or buffer_x2 == NULL or buffer_y2 == NULL:
        if buffer_x1 != NULL: free(buffer_x1)
        if buffer_y1 != NULL: free(buffer_y1)
        if buffer_x2 != NULL: free(buffer_x2)
        if buffer_y2 != NULL: free(buffer_y2)
        raise MemoryError("Failed to allocate clipping buffers")
    
    cdef DTYPE_t pixel_area = pixel_width * pixel_height
    cdef DTYPE_t half_width = pixel_width / 2.0
    cdef DTYPE_t half_height = pixel_height / 2.0
    
    try:
        _process_pixels_clip(
            coords_view,
            pixel_x_view,
            pixel_y_view,
            pixel_width,
            pixel_height,
            pixel_area,
            half_width,
            half_height,
            coverages_view,
            buffer_x1,
            buffer_y1,
            buffer_x2,
            buffer_y2,
            max_vertices
        )
    finally:
        free(buffer_x1)
        free(buffer_y1)
        free(buffer_x2)
        free(buffer_y2)
    
    return coverages


cdef void _process_pixels_clip(
    DTYPE_t[:, :] polygon_coords,
    DTYPE_t[:] pixel_x_centers,
    DTYPE_t[:] pixel_y_centers,
    DTYPE_t pixel_width,
    DTYPE_t pixel_height,
    DTYPE_t pixel_area,
    DTYPE_t half_width,
    DTYPE_t half_height,
    DTYPE_t[:] coverages,
    DTYPE_t* buffer_x1,
    DTYPE_t* buffer_y1,
    DTYPE_t* buffer_x2,
    DTYPE_t* buffer_y2,
    int max_vertices
) nogil:
    """Process all pixels with clipping. Released GIL for performance."""
    cdef int n_pixels = pixel_x_centers.shape[0]
    cdef int i
    cdef DTYPE_t x_min, x_max, y_min, y_max
    cdef DTYPE_t clipped_area
    
    for i in range(n_pixels):
        x_min = pixel_x_centers[i] - half_width
        x_max = pixel_x_centers[i] + half_width
        y_min = pixel_y_centers[i] - half_height
        y_max = pixel_y_centers[i] + half_height
        
        clipped_area = clip_polygon_to_rectangle(
            polygon_coords,
            x_min, x_max, y_min, y_max,
            buffer_x1, buffer_y1,
            buffer_x2, buffer_y2,
            max_vertices
        )
        
        coverages[i] = clipped_area / pixel_area if pixel_area > 0 else 0.0
