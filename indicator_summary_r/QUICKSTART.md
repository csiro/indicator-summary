# Quick Start Guide - indicatorsummary R Package

## Installation

### Option 1: Using the install script (Recommended)

```bash
cd /home/war42q/indicator-summary/indicator_summary_r
Rscript install.R
```

### Option 2: Manual installation in R

```r
# Install dependencies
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

### Option 3: Using devtools

```r
# If devtools is installed
devtools::install("/home/war42q/indicator-summary/indicator_summary_r")
```

## Basic Usage

```r
library(indicatorsummary)

# Simple example
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  output_csv = "results.csv"
)
```

## Common Use Cases

### 1. Process Entire Region File

```r
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = "example-region.geojson"
)
```

### 2. Process Specific Region

```r
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = "example-region.geojson",
  region_column = "region",
  region_values = "Hobart",
  output_csv = "hobart_results.csv"
)
```

### 3. Process Multiple Individual Regions

```r
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "world.shp",
  region_column = "country",
  region_values = c("Australia", "Brazil", "Canada"),
  output_csv = "countries.csv"
)
```

### 4. Process All Regions in a Column

```r
# Automatically processes all unique values in 'country' column
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "world.shp",
  region_column = "country",
  output_csv = "all_countries.csv"
)
```

### 5. Process Multiple Regions as One Collection

Important for non-additive biodiversity metrics!

```r
# Process Hobart and Clarence together as one region
result <- calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = "example-multiregion.geojson",
  region_column = "region",
  region_values = c("Hobart", "Clarence"),
  output_csv = "combined.csv"
)
```

## Batch Processing Example

Process regions individually and as combinations:

```r
output_file <- "batch_results.csv"
if (file.exists(output_file)) file.remove(output_file)

# Individual regions
for (region in c("Hobart", "Clarence")) {
  calculate_indicator_summary(
    indicator_file = "bhi-example.tif",
    weights_file = "bhi-weights-example.tif",
    region_file = "example-multiregion.geojson",
    region_column = "region",
    region_values = region,
    output_csv = output_file
  )
}

# Combined
calculate_indicator_summary(
  indicator_file = "bhi-example.tif",
  weights_file = "bhi-weights-example.tif",
  region_file = "example-multiregion.geojson",
  region_column = "region",
  region_values = c("Hobart", "Clarence"),
  output_csv = output_file
)

results <- read.csv(output_file)
print(results)
```

## Help and Documentation

```r
# Load package
library(indicatorsummary)

# View main function help
?calculate_indicator_summary

# View other function help
?generate_latitude_weights
?double_weighted_geometric_mean_3d
?read_raster_window
```

## Troubleshooting

### Package won't install
- Ensure `terra` and `sf` packages are installed first
- Check that you have the correct path to the package directory

### "Column not found" error
- Check the column name spelling in your region file
- Use `sf::st_read("region.shp")` and `names(data)` to see available columns

### "No valid data points" warning
- Region may not overlap with raster data
- Check that coordinate reference systems (CRS) match
- Verify raster has valid (non-NA) values in the region

## Comparison with Python CLI

| Python CLI | R Equivalent |
|------------|--------------|
| `indicator-summary indicator.tif weights.tif regions.shp -o out.csv` | `calculate_indicator_summary("indicator.tif", "weights.tif", "regions.shp", output_csv="out.csv")` |
| `--column country` | `region_column = "country"` |
| `--values "A" "B"` | `region_values = c("A", "B")` |
| `--band 2` | `indicator_file_band = 2` |

## Package Structure

```
indicator_summary_r/
├── DESCRIPTION          # Package metadata
├── NAMESPACE           # Exported functions
├── LICENSE             # MIT License
├── README.md           # Full documentation
├── install.R           # Installation script
├── .gitignore          # Git ignore patterns
├── .Rbuildignore       # R build ignore patterns
├── R/                  # R source code
│   ├── main.R          # Main calculation function
│   ├── spatial.R       # Raster/vector operations
│   ├── latitude_scaling.R  # Latitude weights
│   └── geometric_mean.R    # Weighted mean calculation
└── examples/           # Example scripts
    └── example_usage.R
```
