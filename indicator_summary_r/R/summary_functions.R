# SPDX-License-Identifier: GPL-3.0-only

#' Double Weighted Geometric Mean for 2D Rasters
#'
#' Calculate weighted geometric mean for biodiversity indicators using masked raster data.
#' This function handles 2D single-layer raster inputs.
#'
#' @param indicator SpatRaster. Biodiversity indicator values (masked).
#' @param pristine_habitat_weights SpatRaster. Denominator weights (masked).
#' @param latitude_weights SpatRaster. Cell area weights based on latitude (masked).
#'
#' @return Numeric. The calculated weighted geometric mean indicator value.
#'
#' @export
#' @importFrom terra values nlyr
#'
#' @details
#' The calculation follows the formula:
#' \deqn{exp(\frac{\sum{w_{lat} \cdot \frac{log(indicator)}{w_{habitat}}}}{\sum{w_{lat} \cdot \frac{1}{w_{habitat}}}})}
#'
#' @examples
#' \dontrun{
#' library(terra)
#' indicator <- rast("indicator.tif")
#' weights <- rast("weights.tif")
#' lat_weights <- generate_latitude_weights("indicator.tif", region)
#' result <- double_weighted_geometric_mean_2d(indicator, weights, lat_weights)
#' }
double_weighted_geometric_mean_2d <- function(indicator,
                                              pristine_habitat_weights,
                                              latitude_weights, 
                                              coverage_weights = NULL) {
  
  # Extract values as vectors, removing NA values
  indicator_vals <- terra::values(indicator, mat = FALSE)
  habitat_vals <- terra::values(pristine_habitat_weights, mat = FALSE)
  latitude_vals <- terra::values(latitude_weights, mat = FALSE)
  if (!is.null(coverage_weights)) {
    coverage_vals <- terra::values(coverage_weights, mat = FALSE)
  } else {
    coverage_vals <- rep(1, length(indicator_vals))
  }
  
  # Create a mask for valid (non-NA) values across all four inputs
  valid_mask <- !is.na(indicator_vals) & 
                !is.na(habitat_vals) & 
                !is.na(latitude_vals) &
                !is.na(coverage_vals) &
                habitat_vals != 0 &
                indicator_vals > 0  # Log requires positive values
  
  # Subset to valid values only
  indicator_vals <- indicator_vals[valid_mask]
  habitat_vals <- habitat_vals[valid_mask]
  latitude_vals <- latitude_vals[valid_mask]
  coverage_vals <- coverage_vals[valid_mask]
  
  # Check if we have valid data
  if (length(indicator_vals) == 0) {
    warning("No valid data points found after masking")
    return(NA_real_)
  }
  
  # Calculate log of indicator
  log_indicator <- log(indicator_vals)
  
  # Calculate numerator: sum(latitude_weights * coverage_weights * (log(indicator) / habitat_weights))
  numerator <- sum(latitude_vals * coverage_vals * (log_indicator / habitat_vals), na.rm = TRUE)
  
  # Calculate denominator: sum(latitude_weights * coverage_weights * (1 / habitat_weights))
  denominator <- sum(latitude_vals * coverage_vals * (1 / habitat_vals), na.rm = TRUE)
  
  # Return exponential of the ratio
  result <- exp(numerator / denominator)
  
  return(result)
}


#' Weighted Arithmetic Mean for 2D Rasters
#'
#' Calculate weighted arithmetic mean for biodiversity indicators using masked raster data.
#' This function is intended for the PARC-connectedness indicator. 
#'
#' @param indicator SpatRaster. Biodiversity indicator values (masked).
#' @param grid_cell_weights SpatRaster. Weights for each grid cell.
#' @param latitude_weights SpatRaster. Cell area weights based on latitude (masked).
#'
#' @return Numeric. The calculated weighted arithmetic mean indicator value.
#'
#' @export
#'
#' @examples
#' \dontrun{
#' library(terra)
#' indicator <- rast("indicator.tif")
#' grid_weights <- rast("weights.tif")
#' lat_weights <- generate_latitude_weights("indicator.tif", region)
#' result <- weighted_arithmetic_mean_2d(indicator, grid_weights, lat_weights)
#' }
weighted_arithmetic_mean_2d <- function(indicator,
                                        grid_cell_weights,
                                        latitude_weights,
                                        coverage_weights = NULL) {

  indicator_vals <- terra::values(indicator, mat = FALSE)
  grid_vals <- terra::values(grid_cell_weights, mat = FALSE)
  latitude_vals <- terra::values(latitude_weights, mat = FALSE)
  if (!is.null(coverage_weights)) {
    coverage_vals <- terra::values(coverage_weights, mat = FALSE)
  } else {
    coverage_vals <- rep(1, length(indicator_vals))
  }

  n_cells <- sum(!is.na(grid_vals))
  if (n_cells == 0) {
    warning("No valid indicator cells found after masking")
    return(NA_real_)
  }

  weighted_indicator <- indicator_vals * (latitude_vals * grid_vals * coverage_vals)

  return(sum(weighted_indicator, na.rm = TRUE) / n_cells)
}


