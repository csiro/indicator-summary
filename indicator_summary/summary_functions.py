# SPDX-License-Identifier: BSD-3-Clause
import logging

import numpy as np

def double_weighted_geometric_mean_2D(
    indicator: np.ma.core.MaskedArray,
    pristine_habitat_weights: np.ma.core.MaskedArray,
    latitude_weights: np.ma.core.MaskedArray,
    coverage_weights: np.ma.core.MaskedArray = None,
):
    """Calculate weighted geometric BILBI mean.

    Parameters
    ----------
    indicator : np.ma.core.MaskedArray
        Biodiversity indicator value.
    pristine_habitat_weights : np.ma.core.MaskedArray
        Deonominator weights.
    latitude_weights : np.ma.core.MaskedArray
        Cell area weights.
    coverage_weights : np.ma.core.MaskedArray, optional
        Weights for pixel coverage (e.g., proportion of pixel covered by focal region). 
        Default is None, which means no coverage weighting will be applied.

    Notes
    -----
    This formulation is designed for 2D raster-like inputs.
    It's aimed at the proportionator endpoint, and assumes masked arrays as input.
    """

    ndim_latitude_weights = latitude_weights.ndim 
    ndim_indicator = indicator.ndim
    ndim_pristine_habitat_weights = pristine_habitat_weights.ndim
    if ndim_indicator < ndim_latitude_weights:
        indicator = indicator[:, :, np.newaxis]
    if ndim_pristine_habitat_weights < ndim_latitude_weights:
        pristine_habitat_weights = pristine_habitat_weights[:, :, np.newaxis]
    
    if coverage_weights is None:
        coverage_weights = np.ones_like(indicator)
    elif coverage_weights.ndim < ndim_latitude_weights:
        coverage_weights = coverage_weights[:, :, np.newaxis]

    log_indicator = np.ma.log(indicator)
    numerator = np.ma.sum(
        latitude_weights * coverage_weights * (log_indicator / pristine_habitat_weights), axis=(0, 1)
    )
    denominator = np.ma.sum(latitude_weights * coverage_weights * (1 / pristine_habitat_weights))

    return np.exp(np.ma.divide(numerator, denominator))
    
def weighted_arithmetic_mean_2D(
    indicator: np.ma.core.MaskedArray,
    grid_cell_weights: np.ma.core.MaskedArray,
    latitude_weights: np.ma.core.MaskedArray,
    coverage_weights: np.ma.core.MaskedArray = None,
):
    """Calculate weighted arithmetic mean for the PARC-connectedness indicator.

    Parameters
    ----------
    indicator : np.ma.core.MaskedArray
        Biodiversity indicator value.
    grid_cell_weights : np.ma.core.MaskedArray
        Weights for each grid cell (e.g., proportion of land in each cell that is protected).
    latitude_weights : np.ma.core.MaskedArray
        Cell area weights.
    coverage_weights : np.ma.core.MaskedArray, optional
        Weights for pixel coverage (e.g., proportion of pixel covered by focal region). 
        Default is None, which means no coverage weighting will be applied.


    Notes
    -----
    This formulation is designed for 2D raster-like inputs.
    """
    if coverage_weights is None:
        coverage_weights = np.ones_like(indicator)
    elif coverage_weights.ndim < indicator.ndim:
        coverage_weights = coverage_weights[:, :, np.newaxis]

    n_cells = grid_cell_weights.count()
    indicator *= (latitude_weights * grid_cell_weights * coverage_weights)

    return indicator.compressed().sum() / n_cells