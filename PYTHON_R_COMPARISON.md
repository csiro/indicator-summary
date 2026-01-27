# Python vs R Implementation Comparison

This document compares the Python and R implementations of the indicator-summary package.

## Package Overview

| Aspect | Python | R |
|--------|--------|---|
| Package Name | `indicator-summary` | `indicatorsummary` |
| Installation | `pip install -e .` | `Rscript install.R` or `install.packages()` |
| Main Interface | CLI + Python API | R function API |
| Raster Library | rasterio | terra |
| Vector Library | geopandas | sf |
| Array Operations | numpy (masked arrays) | base R + terra (NA handling) |

## Function Mapping

### Main Functions

| Python | R | Notes |
|--------|---|-------|
| `main()` | `calculate_indicator_summary()` | Main calculation function |
| `read_raster_window()` | `read_raster_window()` | Reads and masks raster data |
| `generate_latitude_weights()` | `generate_latitude_weights()` | Creates latitude-based weights |
| `latitude_rescaler()` | `latitude_rescaler()` | Calculates cell areas by latitude |
| `double_weighted_geometric_mean_3D()` | `double_weighted_geometric_mean_3d()` | Calculates weighted mean |
| `_save_to_csv()` | Built into main function | CSV output handling |
| `cli()` | N/A | Command-line interface (Python only) |

### Parameters

| Python Parameter | R Parameter | Type Difference |
|-----------------|-------------|-----------------|
| `region_values` (list) | `region_values` (character vector) | Python list vs R vector |
| `srcfile_band` / `indicator_file_band` | `indicator_file_band` | Same concept |
| `region_column` | `region_column` | Same |
| `output_csv` | `output_csv` | Same |

## Usage Comparison

### Installation

**Python:**
```bash
cd indicator-summary
pip install -e .
```

**R:**
```bash
cd indicator_summary_r
Rscript install.R
```

### Basic Usage

**Python CLI:**
```bash
indicator-summary indicator.tif weights.tif regions.shp -o results.csv
```

**Python API:**
```python
from indicator_summary.main import main

result = main(
    indicator_file="indicator.tif",
    weights_file="weights.tif",
    region_file="regions.shp",
    output_csv="results.csv"
)
```

**R:**
```r
library(indicatorsummary)

result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  output_csv = "results.csv"
)
```

### Filter by Specific Region(s)

**Python CLI:**
```bash
indicator-summary indicator.tif weights.tif regions.shp \
    --column country \
    --values "Australia" "Brazil" \
    -o results.csv
```

**Python API:**
```python
result = main(
    indicator_file="indicator.tif",
    weights_file="weights.tif",
    region_file="regions.shp",
    region_column="country",
    region_values=["Australia", "Brazil"],
    output_csv="results.csv"
)
```

**R:**
```r
result <- calculate_indicator_summary(
  indicator_file = "indicator.tif",
  weights_file = "weights.tif",
  region_file = "regions.shp",
  region_column = "country",
  region_values = c("Australia", "Brazil"),
  output_csv = "results.csv"
)
```

### Batch Processing

**Python (Bash):**
```bash
for country in "Australia" "Brazil" "Canada"; do
    indicator-summary indicator.tif weights.tif world.shp \
        --column country --values "$country" -o results.csv
done
```

**R:**
```r
for (country in c("Australia", "Brazil", "Canada")) {
  calculate_indicator_summary(
    indicator_file = "indicator.tif",
    weights_file = "weights.tif",
    region_file = "world.shp",
    region_column = "country",
    region_values = country,
    output_csv = "results.csv"
  )
}
```

## Implementation Details

### Raster/Vector Operations

**Python (rasterio + geopandas):**
- Uses `geometry_window()` to get bounding box
- Creates mask with `geometry_mask()`
- Reads windowed data with masked arrays
- Manual mask combination with `np.maximum()`

**R (terra + sf):**
- Uses `crop()` to subset to extent
- Uses `mask()` to apply polygon mask
- Terra handles NA values automatically
- Simpler workflow, fewer manual steps

### Latitude Weights

**Python:**
- Returns 2D masked array
- Uses numpy array broadcasting
- Mask propagation through calculations

**R:**
- Returns SpatRaster object
- Uses terra's built-in raster operations
- NA handling through terra functions

### Geometric Mean Calculation

**Python:**
```python
log_indicator = np.ma.log(indicator)
numerator = np.ma.sum(
    latitude_weights * (log_indicator / pristine_habitat_weights), 
    axis=(0, 1)
)
denominator = np.ma.sum(
    latitude_weights * (1 / pristine_habitat_weights)
)
return np.exp(np.ma.divide(numerator, denominator))
```

**R:**
```r
indicator_vals <- terra::values(indicator, mat = FALSE)
# ... extract and filter valid values ...
log_indicator <- log(indicator_vals)
numerator <- sum(latitude_vals * (log_indicator / habitat_vals))
denominator <- sum(latitude_vals * (1 / habitat_vals))
return(exp(numerator / denominator))
```

## Key Differences

### 1. Data Structures

- **Python**: Uses numpy masked arrays throughout
- **R**: Uses terra SpatRaster objects with NA values

### 2. Interface

- **Python**: Provides both CLI and Python API
- **R**: Function-based API only (typical for R packages)

### 3. Error Handling

- **Python**: Explicit validation in spatial.py
- **R**: Validation in main function, relies on terra/sf error messages

### 4. Output

Both append to CSV files for batch processing, using the same column structure.

### 5. Region Filtering

**Python**: 
- Filtering happens in `read_raster_window()` and `main()`
- GeoDataFrame filtering before passing to spatial functions

**R**:
- Filtering happens entirely in `calculate_indicator_summary()`
- sf object filtered before passing to worker functions

## Performance Considerations

- **Python**: numpy operations are highly optimized for large arrays
- **R**: terra is based on C++ and optimized for large rasters
- Both should have similar performance for typical use cases
- R may be slightly faster for very large rasters (terra's C++ backend)
- Python may be faster for complex numpy operations

## When to Use Each

### Use Python if:
- You need command-line interface
- Working in Python ecosystem already
- Need integration with other Python geospatial tools
- Prefer numpy-style array operations

### Use R if:
- Working in R ecosystem already
- Need integration with other R spatial packages
- Prefer R's data frame approach
- Want simpler terra/sf workflow

## Dependencies

### Python
- rasterio
- geopandas  
- numpy
- pandas

### R
- terra
- sf
- methods (base R)

## File Organization

Both packages use similar organization:

```
Python:                          R:
indicator_summary/               indicator_summary_r/
├── main.py                      ├── R/
├── spatial.py                   │   ├── main.R
├── latitude_scaling.py          │   ├── spatial.R
├── geometric_mean.py            │   ├── latitude_scaling.R
├── __init__.py                  │   └── geometric_mean.R
setup.py                         ├── DESCRIPTION
README.md                        ├── NAMESPACE
                                 └── README.md
```

## Testing

Both implementations should produce identical results given the same inputs (within floating-point precision).

## Future Enhancements

Potential improvements for both:

1. Add unit tests
2. Add example data to packages
3. Support for more complex region queries
4. Parallel processing for multiple regions
5. Progress bars for batch operations
6. Memory-efficient streaming for very large rasters
