# SPDX-License-Identifier: GPL-3.0-only

#' Read raster window for specific region
#'
#' Reads a raster file and crops/masks it to a specific region from a vector file.
#'
#' @param src_raster Character. Path to the source raster file.
#' @param src_region sf object or GeoDataFrame. The region vector data.
#' @param band Integer. The band number to read (default: 1).
#'
#' @return A terra SpatRaster object, cropped and masked to the region.
#'
#' @export
#' @importFrom terra rast crop mask values
#' @importFrom sf st_bbox
#'
#' @examples
#' \dontrun{
#' library(sf)
#' region <- st_read("region.shp")
#' raster_data <- read_raster_window("indicator.tif", region, band = 1)
#' }
read_raster_window <- function(src_raster, src_region, band = 1) {
  
  # Read the raster
  raster <- terra::rast(src_raster)
  
  # Select the specific band if multiple bands exist
  if (terra::nlyr(raster) >= band) {
    raster <- raster[[band]]
  } else {
    stop(sprintf("Band %d does not exist in raster (has %d bands)", 
                 band, terra::nlyr(raster)))
  }
  
  # Crop to the extent of the region (faster than masking entire raster)
  raster_cropped <- terra::crop(raster, src_region)
  
  # Mask to the exact region boundaries
  raster_masked <- terra::mask(raster_cropped, src_region)
  
  return(raster_masked)
}

generate_pixel_coverage <- function(raster, src_region) {
  
  # Extract with cell numbers to know where to put values back
  extracted <- terra::extract(raster, src_region, weights = TRUE, cells = TRUE)
  
  # Create a new raster with same structure, initialized to NA
  coverage_raster <- terra::rast(raster)
  terra::values(coverage_raster) <- NA
  coverage_raster[!is.na(raster)] <- 0  
  coverage_raster[extracted$cell] <- extracted$weight

  return(coverage_raster)
}