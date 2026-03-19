# indicatorsummary R package

R package for calculating regional biodiversity indicator summaries from gridded raster data using weighted geometric means. This is the R implementation of the Python `indicator-summary` package.

## Installation

```r
library(devtools)
devtools::install("path/to/indicator_summary_r")
```

## Quick Start

```r
library(indicatorsummary)
setwd("path/to/indicator_summary/data")

# Calculate indicator for entire region file
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  region_file = "example-region.geojson",
  weights_file = "bhi-weights-example.tif",
  output_csv = "results.csv"
)
print(result)
```

## Use 

### Process specific regions

Calculate indicators for specific regions by filtering on a column:

```r
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  region_file = "example-region.geojson",
  weights_file = "bhi-weights-example.tif",
  region_column = "region",
  region_values = c("Hobart"),
  output_csv = "results.csv"
)
```

### Process multiple regions as a collection

To treat multiple regions as a single unit (important for non-additive biodiversity metrics):

```r
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  region_file = "example-region.geojson",
  weights_file = "bhi-weights-example.tif",
  region_column = "region",
  output_csv = "results.csv"
)
```

### Specify Different Band

Out indicator data is published as annual files. However, in case it is desirable to save as a multi-band raster, summaries can be calculated by band:  


```r
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  region_file = "example-region.geojson",
  weights_file = "bhi-weights-example.tif",
  indicator_file_band = 2,
  region_column = "region",
  output_csv = "results.csv"
)

```

### Summary of PARC-con  
 
Summaries of PARC-con use a different approach. This needs to be specified by specifying `arithmetic_mean <- TRUE`. Also, the weights data provided for PARC-con (the proportion of land in each cell that is protected) is encoded as percentages. For the calculations, these need to be converted to proportions which can be done internally by also specifying `weights_are_percent <- TRUE`. Here's an example for PARC-con: 

```r
result <- calculate_indicator_summary(
  indicator_file = "parc-con-2000.tif",
  region_file = "region.shp",
  weights_file = "proportion_protected-2000.tif",
  output_csv = "results.csv"
  calculate_coverage = TRUE,
  arithmetic_mean = TRUE,
  weights_are_percent = TRUE,
)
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

## Note

Because biodiversity scales in an inherently non-additive manner, summaries of collections of regions must be calculated independently using the raw gridded indicator results, and not derived by simply averaging individual regional summaries. For example, within the example data region file example-multiregion.geojson are two separate polygons for two (approximated) municipalities. To derive summary data for each of the municipalities separately and for the combination, example code could be written as follows:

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
  output_csv = output_file
)

# Read results
results <- read.csv(output_file)
print(results)
```

## Comparison with Python package

This R package provides equivalent functionality to the Python `indicator-summary` package but owing to differences in the underlying libraries used we've found results are only comparable to the fourth decimal place (<0.1% difference).

## License

MIT License

## Authors

CSIRO (chris.ware@csiro.au)
