import logging 
from pathlib import Path
from typing import Union

import pandas as pd
import geopandas as gpd
import rasterio
import numpy as np

from indicator_summary.latitude_scaling import generate_latitude_weights
from indicator_summary.geometric_mean import double_weighted_geometric_mean_2D, double_weighted_geometric_mean_3D
from indicator_summary.spatial import read_raster_window
 
try:
    from exactextract import exact_extract
except ImportError:
    exact_extract = None

logging.basicConfig()
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def main(
    indicator_file: str,
    region_file: str,
    weights_file: str = None,
    output_csv: str = None,
    indicator_file_band: int = 1,
    region_column: str = None,
    region_values: Union[str, list] = None,
    arithmetic_mean: bool = False,
    use_coverage_weights: bool = False,
):
    """ Main function to calculate a regional biodiversity indicator summary.

    Parameters
    ----------
    indicator_file : str
        Path to the source indicator raster file.
    region_file : str
        Path to the region vector file (e.g., shapefile).
    weights_file : str
        Path to the weights raster file. Required for weighted calculations (BHI, 
        BERI, PARC-representativeness). Not required for PARC-connectedness indicator.
    output_csv : str, optional
        Path to save the results as CSV. If None, results are printed to stdout.
    indicator_file_band : int, optional
        The band number to read from the indicator file, by default 1.
    region_column : str, optional
        Column name in the region file to filter by. Required if region_values is specified.
    region_values : Union[str, list], optional
        String or list of strings of values in the region_column to filter specific regions.
        If list, multiple regions are considered as a collection. 
        If None, processes all regions in the file.
    arithmetic_mean : bool, optional
        If True, calculates arithmetic mean instead of geometric mean. Default is False. 
        This should only be True for the PARC-connectedness indicator.
    use_coverage_weights : bool, optional
        If True, generates coverage weights based on the proportion of each raster cell
        that overlaps with the region. Default is False.

    Returns
    -------
    list of dict
        List of dictionaries, each containing the result and metadata for one region.

    """
    if (region_values is not None) and (not region_column):
        raise ValueError("region_column must be specified if region_values are provided.")

    if (not arithmetic_mean) and (weights_file is None):
        raise ValueError("weights_file must be provided for weighted geometric mean calculations.") 

    # Determine which regions to process
    gdf = gpd.read_file(region_file)

    if region_values is not None and not isinstance(region_values, list):
        region_values = [region_values]
    
    if region_column and region_values:
        # Validate column exists
        if region_column not in gdf.columns:
            raise ValueError(f"Column '{region_column}' not found in region file. "
                           f"Available columns: {list(gdf.columns)}")
        
        # Validate all values exist
        available_values = set(gdf[region_column].unique())
        requested_values = set(region_values)
        missing_values = requested_values - available_values
        if missing_values:
            raise ValueError(f"Region values not found: {missing_values}. "
                           f"Available values: {available_values}")
        # Filter
        gdf = gdf.loc[gdf[region_column].isin(region_values), :]
        logger.info(f"Processing regions with {region_column} in {region_values}")

    all_touched = True if use_coverage_weights else False

    # Generate weights
    weights = generate_latitude_weights(
        src_raster=indicator_file,
        src_region=gdf,
        all_touched = all_touched,
    )

    print(weights.shape)
    print(weights.compressed().shape)

    # Load the indicator data
    indicator_data = read_raster_window(
        src_raster=indicator_file,
        src_region=gdf,
        band=indicator_file_band,
        all_touched=all_touched,
        use_coverage_weights=use_coverage_weights,
    ) 
    print(indicator_data.shape)
    if isinstance(indicator_data, np.ma.MaskedArray):
        print(indicator_data.compressed().shape)

    # Conditionally load weights data
    if weights_file is not None:
        weights_data = read_raster_window(
            src_raster=weights_file,
            src_region=gdf,
            band=1,
            all_touched=all_touched,
            use_coverage_weights=use_coverage_weights,
        )

    # Calculate the double weighted geometric mean or arithmetic mean
    if arithmetic_mean:
        result = (indicator_data.compressed() * weights.compressed()).mean()
    if (use_coverage_weights) and (exact_extract is not None):
        result = double_weighted_geometric_mean_2D(
            indicator=indicator_data,
            pristine_habitat_weights=weights_data,
            latitude_weights=weights.compressed(),
        )
    else:
        result = double_weighted_geometric_mean_3D(
            indicator=indicator_data,
            pristine_habitat_weights=weights_data,
            latitude_weights=weights,
        )
    
    logger.info(f"Calculated indicator value: {result}")
    
    # Try and scoop out a band name if it exists 
    band_description = None
    with rasterio.open(indicator_file) as src: 
        band_description = src.descriptions[indicator_file_band - 1]

    # Prepare result dictionary with metadata
    result_dict = {
        'indicator_value': result,
        'band': band_description if band_description else f'Band {indicator_file_band}',
    }
    
    # Add region metadata if specified
    if region_column and region_values is not None:
        result_dict[region_column] = region_values
    
    # Save all results to CSV if output file specified
    if output_csv:
        _save_to_csv(result_dict, output_csv)
        logger.info(f"Results saved to {output_csv}")
    else:
        print(f"Result: {result_dict}")
    
    return result_dict


def _save_to_csv(result_dict: dict, output_path: str):
    """Save results to CSV file.
    
    Parameters
    ----------
    result_dict : dict
        Dictionary containing results and metadata.
    output_path : str
        Path to the output CSV file.
    """
    output_file = Path(output_path)
    file_exists = output_file.exists()
    
    pd.DataFrame([result_dict]).to_csv(output_path, mode='a', header=not file_exists)




def cli():
    """Command-line interface for the indicator summary tool."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Calculate regional biodiversity indicator summaries from raster data.'
    )
    
    parser.add_argument(
        'indicator_file',
        type=str,
        help='Path to the indicator raster file (GeoTIFF)'
    )
    
    parser.add_argument(
        'region_file',
        type=str,
        help='Path to the region vector file (e.g., shapefile)'
    )
    
    parser.add_argument(
        'weights_file',
        type=str,
        help='Path to the weights raster file (GeoTIFF)'
    )

    parser.add_argument(
        '-o', '--output',
        type=str,
        dest='output_csv',
        help='Path to save results as CSV. If not specified, prints to stdout.'
    )
    
    parser.add_argument(
        '-b', '--band',
        type=int,
        default=1,
        dest='indicator_file_band',
        help='Band number to read from indicator file (default: 1)'
    )
    
    parser.add_argument(
        '-c', '--column',
        type=str,
        dest='region_column',
        help='Column name in region file to filter by (use with --value)'
    )
    
    parser.add_argument(
        '-v', '--values',
        type=str,
        nargs='+',
        dest='region_values',
        help='One or more values in the specified column to filter specific regions. '
             'If column is specified without values, all unique values will be processed.'
    )

    parser.add_argument(
        '--arithmetic-mean',
        action='store_true',
        help='Calculate arithmetic mean instead of geometric mean. '
             'Use only for PARC-connectedness indicator.'
    )
    
    parser.add_argument(
        '--use-coverage-weights',
        action='store_true',
        help='Generate coverage weights based on raster cell overlap with region.'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )
    
    args = parser.parse_args()
    
    # Set logging level
    if args.verbose:
        logger.setLevel(logging.DEBUG)
    
    # Validate that values are only specified with column
    if args.region_values and not args.region_column:
        parser.error('--values requires --column to be specified')
    
    # Run the main function
    try:
        main(
            indicator_file=args.indicator_file,
            region_file=args.region_file,
            weights_file=args.weights_file,
            output_csv=args.output_csv,
            indicator_file_band=args.indicator_file_band,
            region_column=args.region_column,
            region_values=args.region_values,
            arithmetic_mean=args.arithmetic_mean,
            use_coverage_weights=args.use_coverage_weights,
        )
    except Exception as e:
        logger.error(f"Error processing data: {e}")
        raise


if __name__ == '__main__':
    cli()
