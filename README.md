# Indicator Summary Usage Guide

## Installation

```bash
cd /home/war42q/indicator-summary
pip install -e .
```

## Command Line Interface

After installation, you can use the `indicator-summary` command from anywhere.  

```bash  
indicator-summary --help
```


### Basic usage

Calculate indicator for a region/regions specified in a vector file:

```bash
indicator-summary indicator.tif weights.tif regions.shp -o results.csv
```
 
### Example use with package data 
```bash
cd indicator_data/data 
indicator-summary bhi-example.tif bhi-weights-example.tif example-region.geojson -o results.csv  
```

### Filter by a specific region

Calculate indicator for a specific region using column name and row value to specify the focal region:

```bash
indicator-summary bhi-example.tif bhi-weights-example.tif example-region.geojson \
    --column region \
    --value "Hobart" \
    -o results.csv
```

### Specify band number

Use a specific band from the indicator file:

```bash
indicator-summary indicator.tif weights.tif regions.shp \
    --band 2 \
    -o results.csv
```

## Python API

You can also use the functionality directly in Python:

```python
from indicator_summary.main import main

# Calculate for entire region file
result = main(
    indicator_file="indicator.tif",
    weights_file="weights.tif",
    region_file="regions.shp",
    output_csv="results.csv"
)

# Calculate for specific region
result = main(
    indicator_file="indicator.tif",
    weights_file="weights.tif",
    region_file="regions.shp",
    output_csv="results.csv",
    region_column="country_name",
    region_value="Australia"
)

print(f"Indicator value: {result['indicator_value']}")
```

## Output CSV Format

The output CSV will contain:

- `indicator_value`: The calculated biodiversity indicator
- `band`: Band number used from the indicator file
- **[region_column]**: If region filtering was used, a column with the specified column name and row value

Example output:

| indicator_value | band | country |
|-----------------|------|--------------|
| 0.8234          | 1    | Australia    |

## CLI Options

- `indicator_file`: (required) Path to the indicator raster file
- `weights_file`: (required) Path to the weights raster file
- `region_file`: (required) Path to the region vector file
- `-o, --output`: Path to save results as CSV (appends if file exists)
- `-b, --band`: Band number to read from indicator file (default: 1)
- `-c, --column`: Column name in region file to filter by
- `-v, --value`: Value in the specified column to filter
- `--verbose`: Enable verbose logging

**Note:** The `--column` and `--value` options must be used together.

## Batch Processing Multiple Regions

You can process multiple regions by calling the command multiple times. The CSV output will append results:

```bash
# Process multiple countries
for country in "Australia" "Brazil" "Canada"; do
    indicator-summary indicator.tif weights.tif world.shp \
        --column country \
        --value "$country" \
        -o world_results.csv
done
```

This will create a CSV with one row per country.
