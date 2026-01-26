import logging 
import csv
from pathlib import Path

import rasterio
import pandas as pd
import geopandas as gpd

from indicator_summary.latitude_scaling import generate_latitude_weights
from indicator_summary.geometric_mean import double_weighted_geometric_mean_2D, double_weighted_geometric_mean_3D
from indicator_summary.spatial import read_raster_window
 
logging.basicConfig()
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def main(
    indicator_file: str,
    weights_file: str,
    region_file: str,
    output_csv: str = None,
    indicator_file_band: int = 1,
    region_column: str = None,
    region_value: str = None,
):
    """ Main function to calculate a regional biodiversity indicator summary.

    Parameters
    ----------
    indicator_file : str
        Path to the source indicator raster file.
    weights_file : str
        Path to the weights raster file.
    region_file : str
        Path to the region vector file (e.g., shapefile).
    output_csv : str, optional
        Path to save the results as CSV. If None, results are printed to stdout.
    srcfile_band : int, optional
        The band number to read from the indicator file, by default 1.
    region_column : str, optional
        Column name in the region file to filter by. Required if region_value is specified.
    region_value : str, optional
        Value in the region_column to filter a specific region.

    Returns
    -------
    dict
        Dictionary containing the result and metadata.

    """

    region_gdf = gpd.read_file(region_file)
    if region_column and region_value:
        region_gdf = region_gdf[region_gdf[region_column] == region_value]
        if region_gdf.empty:
            raise ValueError(f"No region found with {region_column} = {region_value}")

    weights = generate_latitude_weights(
        src_raster=indicator_file,
        src_region=region_gdf,
    )
    
    # Load the indicator data
    indicator_data = read_raster_window(
        src_raster=indicator_file,
        src_region=region_gdf,
    )
    
    # Load the indicator data
    indicator_data = read_raster_window(
        src_raster=indicator_file,
        src_region=region_gdf,
        band=indicator_file_band,
    )
    weights_data = read_raster_window(
        src_raster=weights_file,
        src_region=region_gdf,
        band=1,
    )
    
    # Calculate the double weighted geometric mean
    result = double_weighted_geometric_mean_3D(
        indicator=indicator_data,
        pristine_habitat_weights=weights_data,
        latitude_weights=weights,
    )
    
    logger.info(f"Calculated indicator value: {result}")
    
    # Prepare result dictionary with metadata
    result_dict = {
        'indicator_value': result,
        'band': indicator_file_band,
    }
    
    # Add region metadata if specified
    if region_column and region_value:
        result_dict[region_column] = region_value
    
    # Save to CSV if output file specified
    if output_csv:
        _save_to_csv(result_dict, output_csv)
        logger.info(f"Results saved to {output_csv}")
    else:
        print(f"Result: {result}")
    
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
        'weights_file',
        type=str,
        help='Path to the weights raster file (GeoTIFF)'
    )
    
    parser.add_argument(
        'region_file',
        type=str,
        help='Path to the region vector file (e.g., shapefile)'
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
        '-v', '--value',
        type=str,
        dest='region_value',
        help='Value in the specified column to filter a specific region'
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
    
    # Validate column/value pairing
    if (args.region_column and not args.region_value) or (args.region_value and not args.region_column):
        parser.error('--column and --value must be specified together')
    
    # Run the main function
    try:
        main(
            indicator_file=args.indicator_file,
            weights_file=args.weights_file,
            region_file=args.region_file,
            output_csv=args.output_csv,
            indicator_file_band=args.indicator_file_band,
            region_column=args.region_column,
            region_value=args.region_value,
        )
    except Exception as e:
        logger.error(f"Error processing data: {e}")
        raise


if __name__ == '__main__':
    cli()
