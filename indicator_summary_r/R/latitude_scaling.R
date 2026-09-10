# SPDX-License-Identifier: GPL-3.0-only

#' Calculate latitude-based cell area weights
#'
#' Scale the area of raster cells based on latitude using an ellipsoidal Earth model.
#'
#' @param src_raster Character or SpatRaster. Path to raster file or terra SpatRaster object.
#' @param a Numeric. Semi-major axis of the ellipsoid (default: 6378137 for WGS84).
#' @param b Numeric. Semi-minor axis of the ellipsoid (default: 6356752.3142 for WGS84).
#' @param max_cell_area_m2 Numeric. Maximum cell area in square meters for normalization.
#'   If NULL, areas are not normalized (default: 854796.6692281166 for 30 arcsec).
#' @param target_units Character. Target units for weights: "m2" or "km2" (default: "m2").
#'
#' @return A numeric vector of latitude weights with length equal to number of rows.
#'
#' @export
#' @importFrom terra rast res ymin ymax
#'
#' @examples
#' \dontrun{
#' weights <- latitude_rescaler("indicator.tif")
#' }
latitude_rescaler <- function(src_raster,
                              a = 6378137,
                              b = 6356752.3142,
                              max_cell_area_m2 = 854796.6692281166,
                              target_units = "m2") {
  
  # Handle both file path and SpatRaster object
  if (is.character(src_raster)) {
    raster <- terra::rast(src_raster)
  } else {
    raster <- src_raster
  }
  
  # Get raster properties
  pix_width <- abs(terra::res(raster)[1])  # Cell width in degrees
  rows <- nrow(raster)
  
  # Get latitude bounds
  ulY <- terra::ymax(raster)  # Upper latitude
  lrY <- terra::ymin(raster)  # Lower latitude
  
  # Create latitude sequence
  lats <- seq(ulY, lrY, length.out = rows + 1)
  
  # Degrees to radians
  lats_rad <- lats * pi / 180
  
  # Intermediate variables
  e <- sqrt(1 - (b / a)^2)
  sinlats <- sin(lats_rad)
  zm <- 1 - e * sinlats
  zp <- 1 + e * sinlats
  
  # Distance between meridians
  q <- pix_width / 360
  
  # Compute areas to equator for each latitude
  areas_to_equator <- (
    pi * b^2 * (
      2 * atanh(e * sinlats) / (2 * e) + sinlats / (zp * zm)
    )
  )
  
  # Convert to km2 if requested
  if (target_units == "km2") {
    areas_to_equator <- areas_to_equator / 10^6
  }
  
  # Calculate areas between latitudes
  areas_between_lats <- diff(areas_to_equator)
  areas_cells <- abs(areas_between_lats) * q
  
  # Scale by max area if specified
  if (!is.null(max_cell_area_m2)) {
    mx <- max(areas_cells)
    areas_cells <- areas_cells / mx
  }
  
  return(areas_cells)
}


#' Generate latitude weights for regional summary
#'
#' Generate a 2D matrix of latitude-based area weights for a cropped/masked raster region.
#'
#' @param src_raster Character. Path to the source raster file.
#' @param src_region sf object. The region vector data (already filtered).
#' @param a Numeric. Semi-major axis of the ellipsoid (default: 6378137).
#' @param b Numeric. Semi-minor axis of the ellipsoid (default: 6356752.3142).
#' @param max_cell_area_m2 Numeric. Maximum cell area for normalization 
#'   (default: 854796.6692281166).
#' @param target_units Character. Target units: "m2" or "km2" (default: "m2").
#'
#' @return A terra SpatRaster with latitude weights matching the region extent.
#'
#' @export
#' @importFrom terra rast crop mask values
#'
#' @examples
#' \dontrun{
#' library(sf)
#' region <- st_read("region.shp")
#' weights <- generate_latitude_weights("indicator.tif", region)
#' }
generate_latitude_weights <- function(src_raster,
                                      src_region,
                                      a = 6378137,
                                      b = 6356752.3142,
                                      max_cell_area_m2 = 854796.6692281166,
                                      target_units = "m2") {
  
  # Read and crop raster to region
  raster <- terra::rast(src_raster, lyrs = 1)
  raster_cropped <- terra::crop(raster, src_region)
  raster_masked <- terra::mask(raster_cropped, src_region)
  
  # Calculate 1D latitude weights for the cropped region
  weights_1d <- latitude_rescaler(
    src_raster = raster_cropped,
    a = a,
    b = b,
    max_cell_area_m2 = max_cell_area_m2,
    target_units = target_units
  )
  
  # Expand 1D weights to 2D matrix matching raster dimensions
  ncols <- ncol(raster_cropped)
  weights_2d <- matrix(rep(weights_1d, each = ncols), 
                       nrow = length(weights_1d), 
                       ncol = ncols, 
                       byrow = TRUE)
  
  # Create a SpatRaster with the same extent/resolution as cropped raster
  weights_raster <- terra::rast(raster_cropped)
  terra::values(weights_raster) <- as.vector(t(weights_2d))
  
  # Apply the same mask
  weights_raster <- terra::mask(weights_raster, src_region)
  
  return(weights_raster)
}
