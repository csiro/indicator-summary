# Indicator summary guide

## Background  
 
This code provides methods to derive regional summaries for four gridded biodiversity indicators:  
  
  * The Biodiversity Habitat Index (BHI) 
  * The Bioclimatic Ecosystem Resiliance Index (BERI) 
  * The Protected Area Representativeness and Connectedness Index for representativeness (PARC-representativeness)
  * The Protected Area Representativeness and Connectedness Index for connectedness (PARC-connectedness)  

Whereas regional summaries of gridded-like data are often computed by simply calculating the arithmetic mean of the set of gridded values which intersect with a region, the biodiversity indicator data considered here require two separate considerations: 

1. Latitudinal scaling 
2. Accomodating compositional overlap between grid cells   

First, data are computed on a grid defined by the EPSG:4326 spatial coordinate reference system which uses latitude and longitude as coordinates. As such, grid cell sizes towards the poles are considerable smaller than at the equator. To account for this latitude weights are computed and used to scale grid cell values according to their latitude.  
  
Second, for the BHI, BERI, and PARC-representativeness, to consider the compositional overlap between grid cells, we use a weighted mean, and specifically, a weighted geometric mean:   

$$
X_r = e^{\frac{\sum_{i=1}^{n}\left( W_i \cdot \frac{\log(X_i)}{A_i} \right)}
               {\sum_{i=1}^{n}\left( W_i \cdot \frac{1}{A_i} \right)}}
$$  
  
Where $$X_i$$ is grid cell $$i$$ of the gridded indicator file, $$A_i$$ is grid cell $$i$$ of the weights file, and $$W_i$$ is the latitudinal scaler applied to grid cell $i$.

For PARC-connectedness, we simply use an arithmetic mean (but still with scaling to account for the latitude effects on grid cells sizes).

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
```  
 
All of the above examples demonstrate calculating regional summaries for the BHI, BERI, and PARC-connectedness indicators. For PARC-connectedness simply specify to use the `arithmetic_mean`. A weights file is not used, and so the `weights_file` argument can be left as `None`. E.g.  
  
```bash  
indicator-summary parc-connect.tif example-multiregion.geojson \
        --column region --values "region name" -o parc-connectedness-output.csv --arithmetic-mean  
```  

Or,   
 
```python  
result = main(
    indicator_file="indicator.tif",
    region_file="regions.shp",
    output_csv="results.csv",
    region_column="country_name",
    region_values="Australia"
    arithmetic_mean=True
)
```


## Performance Optimizations

### Pixel Coverage Calculation Methods

The package provides three methods for calculating exact pixel coverage fractions when regions don't align perfectly with raster grids:

#### 1. Polygon Clipping (RECOMMENDED ⭐)
```python
from indicator_summary.spatial import calculate_pixel_coverage_clip

coverage = calculate_pixel_coverage_clip(gdf, profile)
```

**Characteristics:**
- ✅ **EXACT** results (no approximation)
- ✅ **FASTEST** exact method available
- ✅ **NO PARAMETERS** to tune
- ⚡ Typical speed: 0.02-0.03s for 100×100 grids

Uses Sutherland-Hodgman clipping algorithm + shoelace formula for direct area calculation.

#### 2. Super-sampling (DEFAULT)
```python
from indicator_summary.spatial import calculate_pixel_coverage

coverage = calculate_pixel_coverage(gdf, profile, supersample_factor=10)
```

**Characteristics:**
- ⚡ **FAST** approximation
- 📊 Small error (~0.0001 mean)
- 🎛️ Tunable via `supersample_factor` (higher = more accurate but slower)
- ⚡ Typical speed: 0.02-0.10s for 100×100 grids

Uses rasterization at higher resolution for fast approximate coverage.

#### 3. Scanline Rasterization
```python
from indicator_summary.spatial import calculate_pixel_coverage_scanline

coverage = calculate_pixel_coverage_scanline(gdf, profile, n_samples=10)
```

**Characteristics:**
- 📊 **ACCURATE** with sampling
- 🎛️ Tunable via `n_samples` parameter
- ⏱️ Slower than clipping despite being approximate
- ⚡ Typical speed: 0.02-0.05s for 100×100 grids

Uses horizontal scanline sampling for coverage estimation.

### Performance Comparison

Benchmark on 300×300 grid (1606 edge pixels, 10-vertex polygon):

| Method | Time | Accuracy | Speedup |
|--------|------|----------|---------|
| **Clipping** | **0.020s** | **EXACT** | **5.2x** |
| Scanline | 0.020s | error: 0.000042 | 5.2x |
| Super-sampling | 0.104s | error: 0.000087 | 1.0x |

### When to Use Each Method

- **Production/Research**: Use `calculate_pixel_coverage_clip()` for exact results
- **Quick visualization**: Use `calculate_pixel_coverage()` with low supersample_factor
- **Legacy code**: `calculate_pixel_coverage_scanline()` maintained for compatibility

### Compilation

The fast methods require Cython compilation:

```bash
python3 setup.py build_ext --inplace
```

If extensions aren't compiled, the functions will raise informative errors with compilation instructions.

### Technical Documentation

For detailed algorithm descriptions and performance analysis:
- [CLIPPING_METHOD.md](CLIPPING_METHOD.md) - Polygon clipping implementation
- [SCANLINE_ALGORITHM.md](SCANLINE_ALGORITHM.md) - Scanline rasterization
- [SOLUTION_SUMMARY.md](SOLUTION_SUMMARY.md) - Complete performance analysis

