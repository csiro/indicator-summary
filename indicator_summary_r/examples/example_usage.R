#!/usr/bin/env Rscript

# Example script demonstrating the use of indicatorsummary package

suppressPackageStartupMessages({
  library(indicatorsummary)
})

cat("=== Indicator Summary R Package Example ===\n\n")

# Define file paths - adjust these to your data location
indicator_file <- "indicator_summary/data/bhi-example.tif"
weights_file <- "indicator_summary/data/bhi-weights-example.tif"
region_file <- "indicator_summary/data/example-region.geojson"

# Check if example files exist
if (!file.exists(indicator_file)) {
  cat("Example data files not found.\n")
  cat("Please adjust the file paths in this script to point to your data.\n\n")
  cat("Expected files:\n")
  cat("  -", indicator_file, "\n")
  cat("  -", weights_file, "\n")
  cat("  -", region_file, "\n")
  quit(save = "no", status = 1)
}

# Example 1: Process entire region file
cat("Example 1: Processing entire region file\n")
cat("-------------------------------------------\n")
result1 <- calculate_indicator_summary(
  indicator_file = indicator_file,
  weights_file = weights_file,
  region_file = region_file
)
print(result1)
cat("\n")

# Example 2: Process specific region(s)
cat("Example 2: Processing specific region(s)\n")
cat("-------------------------------------------\n")
result2 <- calculate_indicator_summary(
  indicator_file = indicator_file,
  weights_file = weights_file,
  region_file = region_file,
  region_column = "region",
  region_values = c("Hobart")
)
print(result2)
cat("\n")

# Example 3: Save results to CSV
cat("Example 3: Saving results to CSV\n")
cat("-------------------------------------------\n")
output_csv <- tempfile(fileext = ".csv")
result3 <- calculate_indicator_summary(
  indicator_file = indicator_file,
  weights_file = weights_file,
  region_file = region_file,
  region_column = "region",
  region_values = c("Hobart"),
  output_csv = output_csv
)
cat("Results saved to:", output_csv, "\n")
cat("Contents:\n")
print(read.csv(output_csv))
cat("\n")

# Clean up
if (file.exists(output_csv)) file.remove(output_csv)

cat("=== Examples Complete ===\n")
