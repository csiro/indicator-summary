#' Calculate Regional Biodiversity Indicator Summary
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
                                        weights_file,
                                        region_file,
                                        output_csv = NULL,
                                        indicator_file_band = 1,
                                        region_column = NULL,
                                        region_values = NULL) {
  
  # Read the base region file
  base_gdf <- sf::st_read(region_file, quiet = TRUE)
  
  # Determine which regions to process
  if (!is.null(region_column) && !is.null(region_values)) {
    # Validate column exists
    if (!(region_column %in% names(base_gdf))) {
      stop(sprintf("Column '%s' not found in region file. Available columns: %s",
                   region_column, paste(names(base_gdf), collapse = ", ")))
    }
    
    # Validate all values exist
    available_values <- unique(base_gdf[[region_column]])
    missing_values <- setdiff(region_values, available_values)
    if (length(missing_values) > 0) {
      stop(sprintf("Region values not found: %s. Available values: %s",
                   paste(missing_values, collapse = ", "),
                   paste(available_values, collapse = ", ")))
    }
  } else if (!is.null(region_column)) {
    # If column specified but no values, process all unique values
    region_values <- unique(base_gdf[[region_column]])
    message(sprintf("Processing all %d regions in column '%s'", 
                    length(region_values), region_column))
  } else {
    # No filtering - process entire file as one region
    region_values <- list(NULL)
  }
  
  # Process each region
  results_list <- list()
  
  for (i in seq_along(region_values)) {
    region_value <- region_values[[i]]
    
    if (!is.null(region_value)) {
      message(sprintf("Processing region: %s = %s", region_column, region_value))
      region_gdf <- base_gdf[base_gdf[[region_column]] == region_value, ]
    } else {
      message("Processing entire region file")
      region_gdf <- base_gdf
    }
    
    if (nrow(region_gdf) == 0) {
      warning(sprintf("No features found for %s = %s, skipping", 
                      region_column, region_value))
      next
    }
    
    # Generate latitude weights
    weights_lat <- generate_latitude_weights(
      src_raster = indicator_file,
      src_region = region_gdf
    )
    
    # Load the indicator data
    indicator_data <- read_raster_window(
      src_raster = indicator_file,
      src_region = region_gdf,
      band = indicator_file_band
    )
    
    # Load the habitat weights data
    weights_data <- read_raster_window(
      src_raster = weights_file,
      src_region = region_gdf,
      band = 1
    )
    
    # Calculate the weighted geometric mean
    result <- double_weighted_geometric_mean_3d(
      indicator = indicator_data,
      pristine_habitat_weights = weights_data,
      latitude_weights = weights_lat
    )
    
    message(sprintf("Calculated indicator value: %.6f", result))
    
    # Prepare result data frame
    result_df <- data.frame(
      indicator_value = result,
      band = indicator_file_band,
      stringsAsFactors = FALSE
    )
    
    # Add region metadata if specified
    if (!is.null(region_column) && !is.null(region_value)) {
      result_df[[region_column]] <- region_value
    }
    
    results_list[[i]] <- result_df
  }
  
  # Combine all results
  results_df <- do.call(rbind, results_list)
  
  # Save to CSV if output file specified
  if (!is.null(output_csv)) {
    # Append to existing file or create new one
    if (file.exists(output_csv)) {
      write.table(results_df, output_csv, 
                  sep = ",", 
                  append = TRUE, 
                  col.names = FALSE, 
                  row.names = FALSE,
                  quote = FALSE)
    } else {
      write.csv(results_df, output_csv, row.names = FALSE, quote = FALSE)
    }
    message(sprintf("Results for %d region(s) saved to %s", 
                    nrow(results_df), output_csv))
  }
  
  return(results_df)
}
