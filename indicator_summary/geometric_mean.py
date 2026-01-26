import logging

import numpy as np

def double_weighted_geometric_mean_2D(
    indicator: np.array,
    pristine_habitat_weights: np.array,
    latitude_weights: np.array = None
):  
    if pristine_habitat_weights.ndim == 1:
        pristine_habitat_weights = pristine_habitat_weights[:, np.newaxis]

    pristine_habitat_weights_divided_by_one = 1/pristine_habitat_weights
    
    if latitude_weights is not None:
        if latitude_weights.ndim == 1:
            latitude_weights = latitude_weights[:, np.newaxis]
        
    log_indicator = np.log(indicator)
    if latitude_weights is not None:
        numerator = np.sum(
            latitude_weights * (log_indicator / pristine_habitat_weights),
            axis = 0
        )
    else:
        numerator = np.sum(
            (log_indicator / pristine_habitat_weights), 
            axis = 0
        )

    if latitude_weights is not None:
        denominator = np.sum(
            latitude_weights * pristine_habitat_weights_divided_by_one
        )
    else:
        denominator = np.sum(pristine_habitat_weights_divided_by_one)
        
    return np.exp(np.divide(numerator, denominator))


def double_weighted_geometric_mean_3D(
    indicator: np.ma.core.MaskedArray,
    pristine_habitat_weights: np.ma.core.MaskedArray,
    latitude_weights: np.ma.core.MaskedArray,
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

    Notes
    -----
    This formulation is designed for 3D (or 2D) raster-like inputs.
    It's aimed at the proportionator endpoint, and assumes masked arrays as input.
    """

    ndim_latitude_weights = latitude_weights.ndim 
    ndim_indicator = indicator.ndim
    ndim_pristine_habitat_weights = pristine_habitat_weights.ndim
    if ndim_indicator < ndim_latitude_weights:
        indicator = indicator[:, :, np.newaxis]
    if ndim_pristine_habitat_weights < ndim_latitude_weights:
        pristine_habitat_weights = pristine_habitat_weights[:, :, np.newaxis]
        
    log_indicator = np.ma.log(indicator)
    numerator = np.ma.sum(
        latitude_weights * (log_indicator / pristine_habitat_weights), axis=(0, 1)
    )
    denominator = np.ma.sum(latitude_weights * (1 / pristine_habitat_weights))

    return np.exp(np.ma.divide(numerator, denominator))
    