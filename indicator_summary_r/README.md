# indicatorsummary: Regional Biodiversity Indicator Summaries in R

R package for calculating regional biodiversity indicator summaries from gridded raster data using weighted geometric means. This is the R implementation of the Python `indicator-summary` package.

## Features

- Calculate weighted geometric mean indicators for regions
- Support for filtering specific regions from vector files
- Latitude-based area weighting for global/large-scale analyses
- Process multiple regions individually or as collections
- Export results to CSV

## Installation

### From Source

```r
# Install dependencies first
install.packages(c("terra", "sf"))
install.packages("pkgbuild")

# Works from either repo root or indicator_summary_r
pkg_path <- if (file.exists("DESCRIPTION")) {
  "."
} else if (file.exists("indicator_summary_r/DESCRIPTION")) {
  "indicator_summary_r"
} else {
  stop("Could not find package directory. Set working directory to repo root or indicator_summary_r.")
}

tarball <- pkgbuild::build(path = pkg_path, dest_path = tempdir())
install.packages(tarball, repos = NULL, type = "source")
```

### Using devtools

```r
# If you have devtools installed
devtools::install("path/to/indicator_summary_r")
```

## Quick Start

```r
library(indicatorsummary)

# Calculate indicator for entire region file
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  output_csv = "results.csv"
)

print(result)
```

## Usage Examples

### Process Specific Regions

Calculate indicators for specific regions by filtering on a column:

```r
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = "example-region.geojson",
  region_column = "country_name",
  region_values = c("Australia", "Brazil", "Canada"),
  output_csv = "results.csv"
)
```

### Process All Regions in a Column

Automatically process all unique values in a column:

```r
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "world.shp",
  region_column = "country_name",
  output_csv = "all_countries.csv"
)
```

### Specify Different Band

Use a specific band from a multi-band raster:

```r
result <- calculate_indicator_summary(
  indicator_file = "multiband_indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  indicator_file_band = 2,
  output_csv = "results.csv"
)
```

### Process Multiple Regions as a Collection

To treat multiple regions as a single unit (important for non-additive biodiversity metrics):

```r
library(sf)

# Read and filter regions
regions <- st_read("example-multiregion.geojson")
combined_region <- regions[regions$region %in% c("Hobart", "Clarence"), ]

# Calculate for the combined region
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = combined_region,  # Pass filtered sf object directly
  output_csv = "combined_result.csv"
)
```

Alternatively, save the combined region to a temporary file:

```r
temp_file <- tempfile(fileext = ".geojson")
st_write(combined_region, temp_file)

result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = temp_file,
  output_csv = "combined_result.csv"
)
```

## Batch Processing Example

Process multiple individual regions and their combination:

```r
library(indicatorsummary)

indicator_file <- "bhi-example.tif"
weights_file <- "bhi-weights-example.tif"
region_file <- "example-multiregion.geojson"
output_file <- "batch_results.csv"

# Remove output file if it exists (to start fresh)
if (file.exists(output_file)) file.remove(output_file)

# Process individual regions
regions <- c("Hobart", "Clarence")
for (region in regions) {
  calculate_indicator_summary(
    indicator_file = indicator_file,
    weights_file = weights_file,
    region_file = region_file,
    region_column = "region",
    region_values = region,
    output_csv = output_file
  )
}

# Process combination
calculate_indicator_summary(
  indicator_file = indicator_file,
  weights_file = weights_file,
  region_file = region_file,
  region_column = "region",
  region_values = regions,  # Pass both regions
  output_csv = output_file
)

# Read results
results <- read.csv(output_file)
print(results)
```

## Function Reference

### Main Functions

- `calculate_indicator_summary()`: Main function for calculating regional summaries
- `read_raster_window()`: Read and crop/mask raster to region
- `generate_latitude_weights()`: Generate latitude-based area weights
- `latitude_rescaler()`: Calculate latitude-dependent cell areas
- `double_weighted_geometric_mean_3d()`: Calculate weighted geometric mean

## Output Format

The output CSV contains:

| Column | Description |
|--------|-------------|
| `indicator_value` | Calculated biodiversity indicator |
| `band` | Band number used from indicator file |
| `[region_column]` | Region identifier (if filtering was used) |

## Important Notes

### Non-Additive Metrics

Biodiversity indicators scale in a non-additive manner. To get summaries for collections of regions, you **must** calculate them from the raw gridded data, not by averaging individual regional summaries.

**Correct approach:**
```r
# Calculate for combined regions using the raw data
result_combined <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  region_column = "region",
  region_values = c("Region1", "Region2")  # Treats as one collection
)
```

**Incorrect approach:**
```r
# DON'T average individual results
result1 <- calculate_indicator_summary(..., region_values = "Region1")
result2 <- calculate_indicator_summary(..., region_values = "Region2")
wrong_result <- mean(c(result1$indicator_value, result2$indicator_value))  # WRONG!
```

## Dependencies

- **terra**: Raster data handling
- **sf**: Vector data handling
- **methods**: R object methods

## Comparison with Python Package

This R package provides equivalent functionality to the Python `indicator-summary` package:

| Python | R |
|--------|---|
| `rasterio`, `geopandas` | `terra`, `sf` |
| `region_values` parameter accepts list | `region_values` parameter accepts character vector |
| CLI via `indicator-summary` command | R function `calculate_indicator_summary()` |
| `numpy` masked arrays | `terra` SpatRaster with NA handling |

## License

MIT License

## Authors

CSIRO (chris.ware@csiro.au)
