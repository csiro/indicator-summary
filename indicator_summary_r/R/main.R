# SPDX-License-Identifier: GPL-3.0-only

#' Calculate regional biodiversity indicator summary
#'
#' Main function to calculate a regional biodiversity indicator summary from
#' raster data. Supports filtering by specific regions from a vector file.
#'
#' @param indicator_file Character. Path to the indicator raster file (GeoTIFF).
#' @param weights_file Character. Path to the weights raster file (GeoTIFF).
#' @param region_file Character. Path to the region vector file (e.g., shapefile, GeoJSON).
#' @param output_csv Character. Path to save results as CSV. If NULL, returns results only.
#' @param indicator_file_band Integer. Band number to read from indicator file (default: 1).
#' @param region_column Character. Column name in region file to filter by (optional).
#' @param region_values Character vector. Values in region_column to filter specific regions.
#'   If NULL and region_column is specified, processes all unique values in that column.
#' @param arithmetic_mean Logical. If TRUE, calculates arithmetic mean instead of
#'   double weighted geometric mean (default: FALSE).
#' @param calculate_coverage Logical. If TRUE, calculates pixel coverage and applies it
#'   to indicator and weights (default: TRUE).
#'
#' @return A data.frame with results for each region processed, containing:
#'   \itemize{
#'     \item indicator_value: The calculated biodiversity indicator
#'     \item band: Band number used
#'     \item [region_column]: Region identifier (if filtering was used)
#'   }
#'
#' @export
#' @importFrom sf st_read
#' @importFrom terra rast
#' @importFrom methods is
#'
#' @examples
#' \dontrun{
#' # Process entire region file
#' result <- calculate_indicator_summary(
#'   indicator_file = "indicator.tif",
#'   weights_file = "weights.tif",
#'   region_file = "regions.shp",
#'   output_csv = "results.csv"
#' )
#'
#' # Process specific regions
#' result <- calculate_indicator_summary(
#'   indicator_file = "indicator.tif",
#'   weights_file = "weights.tif",
#'   region_file = "regions.shp",
#'   region_column = "country_name",
#'   region_values = c("Australia", "Brazil"),
#'   output_csv = "results.csv"
#' )
#'
#' # Process all regions in a column
#' result <- calculate_indicator_summary(
#'   indicator_file = "indicator.tif",
#'   weights_file = "weights.tif",
#'   region_file = "regions.shp",
#'   region_column = "country_name",
#'   output_csv = "results.csv"
#' )
#' }
calculate_indicator_summary <- function(indicator_file,
                                        region_file,
                                        weights_file = NULL,
                                        output_csv = NULL,
                                        indicator_file_band = 1,
                                        region_column = NULL,
                                        region_values = NULL,
                                        arithmetic_mean = FALSE,
                                        calculate_coverage = TRUE, 
                                        weights_are_percent = FALSE) {
  
  # Read the base region file
  gdf <- sf::st_read(region_file, quiet = TRUE)
  
  # Determine which regions to process
  if (!is.null(region_column) && !is.null(region_values)) {
    # Validate column exists
    if (!(region_column %in% names(gdf))) {
      stop(sprintf("Column '%s' not found in region file. Available columns: %s",
                   region_column, paste(names(gdf), collapse = ", ")))
    }
    
    # Validate all values exist
    available_values <- unique(gdf[[region_column]])
    missing_values <- setdiff(region_values, available_values)
    if (length(missing_values) > 0) {
      stop(sprintf("Region values not found: %s. Available values: %s",
                   paste(missing_values, collapse = ", "),
                   paste(available_values, collapse = ", ")))
    }
  } else if (!is.null(region_column)) {
    # If column specified but no values, process all unique values
    message(sprintf("Processing all %d regions in column '%s'", 
                    dim(gdf)[1], region_column))
  } else {
    # No filtering - process entire file as one region
    message(sprintf("Processing all %d regions in '%s'", 
                    dim(gdf)[1], region_file))
  }
  
  # Generate latitude weights
  weights_lat <- generate_latitude_weights(
      src_raster = indicator_file,
      src_region = gdf
  )

    # Load the indicator data
  indicator_data <- read_raster_window(
    src_raster = indicator_file,
    src_region = gdf,
    band = indicator_file_band
  )
    
  weights_data <- NULL
  if(!is.null(weights_file)) {
    weights_data <- read_raster_window(
      src_raster = weights_file,
      src_region = gdf,
      band = if (isFALSE(arithmetic_mean)) 1 else indicator_file_band
  )}

  if(isTRUE(calculate_coverage)) {
    coverage <- generate_pixel_coverage(
      raster = indicator_data,
      src_region = gdf
    )
  } else {
    coverage <- NULL
  } 
  
  if(isTRUE(weights_are_percent) && !is.null(weights_data)) {
    weights_data <- weights_data / 100
  }

  if(isTRUE(arithmetic_mean)) {
    result <- weighted_arithmetic_mean_2d(
      indicator = indicator_data,
      grid_cell_weights = weights_data,
      latitude_weights = weights_lat,
      coverage_weights = coverage
    )
    
  } else {
    # Calculate the weighted geometric mean
    result <- double_weighted_geometric_mean_2d(
      indicator = indicator_data,
      pristine_habitat_weights = weights_data,
      latitude_weights = weights_lat,
      coverage_weights = coverage
    )
  }
    
  message(sprintf("Calculated indicator value: %.6f", result))
    
  # Prepare result data frame
  result_df <- data.frame(
    indicator_value = result,
    band = indicator_file_band,
    stringsAsFactors = FALSE
  )
    
  # Add region metadata if specified
  if (!is.null(region_column) && !is.null(region_values)) {
    result_df[[region_column]] <- region_values
  }
  
  # Save to CSV if output file specified
  if (!is.null(output_csv)) {
    # Append to existing file or create new one
    if (file.exists(output_csv)) {
      write.table(result_df, output_csv, 
                  sep = ",", 
                  append = TRUE, 
                  col.names = FALSE, 
                  row.names = FALSE,
                  quote = FALSE)
    } else {
      write.csv(result_df, output_csv, row.names = FALSE, quote = FALSE)
    }
    message(sprintf("Results for %d region(s) saved to %s", 
                    nrow(result_df), output_csv))
  }
  
  return(result_df)
}
