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
X_r = \exp\left( 
    \frac{\sum_{i=1}^{R} g_i w_i \ln(X_i)}
         {\sum_{i=1}^{R} g_i w_i}
\right)
$$

  
Where $$X_i$$ is grid cell $$i$$ of the gridded indicator file, $$w_i$$ is the weight of grid cell $$i$$ being the inverse of the summed compositional similarity to that cell, and $$g_i$$ is the latitudinal scaler applied to grid cell $i$.

For PARC-connectedness, we use the following: 

$$
I_r = \frac{\sum_{i=1}^{R} p_i\, l_i}{R}
$$  

where the contribution of each protected cell is weighted by the proportion of land in that cell that is protected ($$pi$$). Again, to acccount for regions that have an extensive latitudinal range, a latitudinal weighting is incorporated into the calculation: 

$$  
I_r = \frac{\sum_{i=1}^{R} g_i\, p_i\, l_i}{\sum_{i=1}^{R} g_i}  
$$

## Installation  

What follows is guidance on installing and using the Python version of `indicator_summary`. If you'd prefer to use R, go [here](indicator_summary_r) for an R implementation 

```bash
cd /home/war42q/indicator-summary
pip install -e .
```

## Command line interface

After installation, you can use the `indicator-summary` command from anywhere.  

```bash  
indicator-summary --help
```

### Basic use

Calculate indicator for a region/regions specified in a vector file:

```bash
indicator-summary indicator.tif regions.shp weights.tif -o results.csv
```
 
### Example use with package data 
```bash
cd indicator_summary/data 
indicator-summary bhi-example.tif example-region.geojson bhi-weights-example.tif -o results.csv  
```

### Filter by a specific region

Calculate indicator for a specific region using column name and row value to specify the focal region:

```bash
indicator-summary bhi-example.tif example-region.geojson bhi-weights-example.tif \
    --column region \
    --values "Hobart" \
    -o results.csv
```

### Filter by multiple regions 
 
```bash 
indicator-summary bhi-example.tif example-region.geojson bhi-weights-example.tif \
    --column region \
    --values "Hobart" "Clarence" \
    -o results.csv
``` 

### Specify band number

Our indicator data is published as annual files. However, in case it is desirable to save as a multi-band raster, summaries can be calculated by band:  

```bash
indicator-summary indicator.tif regions.shp weights.tif \
    --band 2 \
    -o results.csv
```

### Polygon grid cell coverage  

Note that, by default, the method will take into account the fraction of a grid cell covered by the region of interest geometries. This can be a time consuming operation to calculate for large or complex geometries, and so an approximation is used by default. If required (and/or for smaller regions) an exact method is available in the Python API (via the `coverage_method` parameter in the `main` function). Alternatively, calculating coverage can be turned off in the CLI by passing the `--dont-calculate-coverage` flag, or in the Python API by setting the `calculate_coverage` to `False.`

## Python API

You can also use the functionality directly in Python:

```python
from indicator_summary.main import main

# Calculate for entire region file
result = main(
    indicator_file="indicator.tif",
    region_file="regions.shp",
    weights_file="weights.tif",
    output_csv="results.csv"
)

# Calculate for specific region
result = main(
    indicator_file="indicator.tif",
    region_file="regions.shp",
    weights_file="weights.tif",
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
| 0.78          | 1    | Australia    |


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
indicator-summary bhi-example.tif example-multiregion.geojson bhi-weights-example.tif \
    --column region --values "Hobart" -o hobart_results.csv

indicator-summary bhi-example.tif example-multiregion.geojson bhi-weights-example.tif \
    --column region --values "Clarence" -o hobart_results.csv

# Process combination of both regions
indicator-summary bhi-example.tif example-multiregion.geojson bhi-weights-example.tif\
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
 
All of the above examples demonstrate calculating regional summaries for the BHI, BERI, and PARC-representativeness indicators. For PARC-connectedness simply specify to use the `arithmetic_mean`. E.g.  
  
```bash  
indicator-summary parc-con-2000.tif example-multiregion.geojson proportion_protected-2000.tif \
        --column region --values "region name" -o parc-connectedness-output.csv --arithmetic-mean  --weights-are-percent
```  

Note also the `weights-are-percent` flag. The weights data provided for PARC-con (the proportion of land in each cell that is protected) is encoded as percentages. For the calculations, these need to be converted to proportions which can be done internally by passing that flag.

Or,   
 
```python  
result = main(
    indicator_file="indicator.tif",
    region_file="regions.shp",
    output_csv="results.csv",
    region_column="country_name",
    region_values="Australia"
    arithmetic_mean=True,
    weights_are_percent=True
)
```

  
## Licensing

The Python implementation contained in `indicator_summary/` is licensed under the
BSD 3-Clause License (see `indicator_summary/LICENSE`).

The R implementation contained in `indicator_summary/` is licensed under the
GNU General Public License v3.0 (see `indicator_summary/LICENSE`).

Unless otherwise stated, files outside these directories are licensed
under the license described in the repository root `LICENSE` file.