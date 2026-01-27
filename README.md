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
    --values "Hobart" \
    -o results.csv
```

### Filter by multiple regions 
 
```bash 
indicator-summary indicator.tif weights.tif regions.shp \
    --column country_name \
    --values "Australia" "Brazil" "Canada" \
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
    region_values="Australia"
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
- `-v, --values`: One or more values in the specified column to filter. If column is specified without values, all unique values will be processed.
- `--verbose`: Enable verbose logging

**Note:** If `--column` is specified without `--values`, all unique values in that column will be processed.

## Batch Processing Multiple Regions

You can process multiple regions by calling the command multiple times. The CSV output will append results:

```bash
# Process multiple countries in a loop
for country in "Australia" "Brazil" "Canada"
do
    indicator-summary indicator.tif weights.tif world.shp \
        --column country \
        --values "$country" \
        -o world_results.csv
done
```

This will create a CSV with one row per country.  

## Notes   
  
Because biodiversity scales in an inherently non-additive manner, summaries of collections of regions must be calculated independently using the raw gridded indicator results, and not derived by simply averaging individual regional summaries. For example, within the example data region file `example-multiregion.geojson` are two separate polygons for two (approximated) municipalities. To derive summary data for each of the municipalities separately and for the combination, example code could be written as follows:  

```bash  
# Process individual regions
indicator-summary bhi-example.tif bhi-weights-example.tif example-multiregion.geojson \
    --column region --values "Hobart" -o hobart_results.csv

indicator-summary bhi-example.tif bhi-weights-example.tif example-multiregion.geojson \
    --column region --values "Clarence" -o hobart_results.csv

# Process combination of both regions
indicator-summary bhi-example.tif bhi-weights-example.tif example-multiregion.geojson \
    --column region --values "Hobart" "Clarence" -o hobart_results.csv
```

Or using a loop with arrays:

```bash
# Define region sets as arrays
declare -a region_set_1=("Hobart")
declare -a region_set_2=("Clarence")
declare -a region_set_3=("Hobart" "Clarence")

# Process each set
for region_set in "region_set_1" "region_set_2" "region_set_3"; do
    declare -n regions="$region_set"
    indicator-summary bhi-example.tif bhi-weights-example.tif example-multiregion.geojson \
        --column region --values "${regions[@]}" -o hobart_results.csv
done

