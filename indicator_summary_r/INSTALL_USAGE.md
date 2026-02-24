# indicatorsummary R Package - Installation & Usage Summary

## What Has Been Created

A complete R package that replicates the Python `indicator-summary` functionality using R's `terra` and `sf` packages.

## Package Structure

```
indicator_summary_r/
├── DESCRIPTION              # Package metadata and dependencies
├── NAMESPACE               # Exported functions
├── LICENSE                 # MIT License
├── README.md               # Full documentation
├── QUICKSTART.md          # Quick reference guide
├── install.R              # Automated installation script
├── verify_install.R       # Installation verification
├── .gitignore            # Git ignore patterns
├── .Rbuildignore         # R build ignore patterns
│
├── R/                     # R source code
│   ├── main.R             # calculate_indicator_summary()
│   ├── spatial.R          # read_raster_window()
│   ├── latitude_scaling.R # generate_latitude_weights(), latitude_rescaler()
│   └── geometric_mean.R   # double_weighted_geometric_mean_3d()
│
└── examples/
    └── example_usage.R    # Example scripts
```

## Installation

### Quick Install (Recommended)

```bash
cd /home/war42q/indicator-summary/indicator_summary_r
Rscript install.R
```

This will:
1. Check for and install dependencies (terra, sf)
2. Install the indicatorsummary package
3. Verify installation

### Verify Installation

```bash
Rscript verify_install.R
```

### Manual Installation

From R console:
```r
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

This keeps the install step in the familiar `install.packages(...)` style while avoiding direct `R CMD INSTALL` calls.

## Quick Usage

```r
library(indicatorsummary)

# Basic usage
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  output_csv = "results.csv"
)

# Filter specific regions
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  region_column = "country",
  region_values = c("Australia", "Brazil"),
  output_csv = "results.csv"
)
```

## Key Functions

1. **`calculate_indicator_summary()`** - Main function
   - Calculates weighted biodiversity indicators for regions
   - Supports region filtering and batch processing
   - Saves results to CSV

2. **`read_raster_window()`** - Load and mask raster data
   - Crops raster to region extent
   - Masks to exact region boundaries

3. **`generate_latitude_weights()`** - Create latitude weights
   - Accounts for cell area variation by latitude
   - Returns weighted raster

4. **`latitude_rescaler()`** - Calculate cell areas
   - Uses ellipsoidal Earth model
   - Generates 1D latitude weights

5. **`double_weighted_geometric_mean_3d()`** - Calculate weighted mean
   - Implements the biodiversity indicator formula
   - Handles masked/NA values

## Differences from Python Version

### What's the Same
- All core functionality
- Same calculation algorithms
- Same parameter names (mostly)
- Same output format (CSV)

### What's Different
- **No CLI**: R uses function calls instead of command-line interface
- **Data structures**: Uses terra SpatRaster instead of numpy arrays
- **Syntax**: R vectors (`c()`) instead of Python lists (`[]`)
- **Package system**: R package structure vs Python setuptools

## Python to R Translation

| Python | R |
|--------|---|
| `indicator-summary file1 file2 file3 -o out.csv` | `calculate_indicator_summary("file1", "file2", "file3", output_csv="out.csv")` |
| `--column country` | `region_column = "country"` |
| `--values "A" "B"` | `region_values = c("A", "B")` |
| `region_values=["A", "B"]` | `region_values = c("A", "B")` |

## Example Workflow

### Process Multiple Regions Individually and Combined

```r
library(indicatorsummary)

# Set up file paths
indicator <- "indicator_summary/data/bhi-example.tif"
weights <- "indicator_summary/data/bhi-weights-example.tif"  
regions <- "indicator_summary/data/example-multiregion.geojson"
output <- "results.csv"

# Remove old output
if (file.exists(output)) file.remove(output)

# Process Hobart
calculate_indicator_summary(
  indicator_file = indicator,
  weights_file = weights,
  region_file = regions,
  region_column = "region",
  region_values = "Hobart",
  output_csv = output
)

# Process Clarence
calculate_indicator_summary(
  indicator_file = indicator,
  weights_file = weights,
  region_file = regions,
  region_column = "region",
  region_values = "Clarence",
  output_csv = output
)

# Process both together (important for non-additive metrics!)
calculate_indicator_summary(
  indicator_file = indicator,
  weights_file = weights,
  region_file = regions,
  region_column = "region",
  region_values = c("Hobart", "Clarence"),
  output_csv = output
)

# Read and display results
results <- read.csv(output)
print(results)
```

## Getting Help

```r
library(indicatorsummary)

# Main function help
?calculate_indicator_summary

# Other functions
?generate_latitude_weights
?double_weighted_geometric_mean_3d
?read_raster_window
?latitude_rescaler

# List all functions
help(package = "indicatorsummary")
```

## Testing the Package

Run the example script:
```bash
Rscript examples/example_usage.R
```

Or test interactively in R:
```r
source("examples/example_usage.R")
```

## Documentation Files

- **README.md** - Complete package documentation with examples
- **QUICKSTART.md** - Quick reference guide
- **PYTHON_R_COMPARISON.md** - Detailed comparison of Python and R implementations

## Next Steps

1. Install the package: `Rscript install.R`
2. Verify installation: `Rscript verify_install.R`
3. Read the documentation: `README.md` or `QUICKSTART.md`
4. Try examples: `Rscript examples/example_usage.R`
5. Use with your data!

## Troubleshooting

**Package won't install:**
- Ensure terra and sf are installed: `install.packages(c("terra", "sf"))`
- Check you're in the correct directory

**Functions not found:**
- Load the package: `library(indicatorsummary)`
- Verify installation: `Rscript verify_install.R`

**CRS/projection errors:**
- Ensure raster and vector have compatible CRS
- Use `terra::crs()` and `sf::st_crs()` to check

**No valid data warning:**
- Check that region overlaps with raster extent
- Verify raster has non-NA values in region area
- Check for CRS mismatches

## Support

For issues or questions:
- Check the README.md for detailed documentation
- Review examples in examples/example_usage.R
- Compare with Python implementation if needed
