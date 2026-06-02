import os
import typing
import argparse

import xlrd
import pandas as pd

import simbad_query
import astrotables

from common_types import (
    Float,
    QueryCriteriaResult
)

class AstroTablesExtractObjectsCLIArgs(typing.Protocol):
    data_directory: str
    catalogue: str
    output_filename: str

from common_constants import (
    _root_directory,
    _config_directory,
    _coordinate_systems,
    _output_directory,
    _use_name_colname,
    _output_name_column,
    _columns_colname,
    _is_phi_vec_colname,
    _output_flux_colname,
    _astrotables_catalogue_list,
    _output_ra_decimal_colname,
    _output_dec_decimal_colname,
    _table_lon_colname,
    _table_lat_colname,
    _output_code_column,
    _astrotables_catalogue_objects_filename,
    _output_lon_decimal_colname,
    _output_lat_decimal_colname,
    _output_date_column,
    _output_time_column,
    _mean_ecliptic_lon_colname,
    _mean_ecliptic_lat_colname
)

_ra_dec_columns: tuple[str, str] = (
    _output_ra_decimal_colname, _output_dec_decimal_colname
)



def parse_cli_args():
    '''
    Parse command line arguments
    '''
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Astrotables: extract table data from excel files"
        )
    )
    parser.add_argument("--data_directory", type=str)
    parser.add_argument(
        "--catalogue", help="|".join(_astrotables_catalogue_list), type=str,
        choices=_astrotables_catalogue_list
    )
    parser.add_argument(
        "--output_filename", type=str,
        default=_astrotables_catalogue_objects_filename
    )
    args: AstroTablesExtractObjectsCLIArgs = parser.parse_args()
    return args


def validate_queried_coordinates(
    df: pd.DataFrame,
    columns: list[str],
    code_colname: str = _output_code_column,
    ra_dec_columns: tuple[str, str] = _ra_dec_columns
) -> bool:
    '''
    Check whether all queried coordinates coincide for every object
    '''
    w: pd.DataFrame = df[columns]
    num_unique: np.ndarray = w.groupby(code_colname)[
        list(ra_dec_columns)
    ].nunique()
    return (num_unique == 1).all().all()

def load_append_data_to_df(
    path: str,
    df: pd.DataFrame,
    columns: list[str]
) -> pd.DataFrame:
    '''
    Load data from excel table and append to the df
    '''
    df_dict = pd.read_excel(path, sheet_name=None, skiprows=2)
    sheet_name: str
    cdf: pd.DataFrame
    for sheet_name, cdf in df_dict.items():
        cdf = cdf[columns].dropna(how="all")
        df = pd.concat([df, cdf], axis=0, ignore_index=True)
        #print(sheet_name, df.head())
    return df
    
def query_mean_ecliptic_coordinates(
    df: pd.DataFrame,
    base_columns: list[str],
    specific_columns: list[str],
    code_colname: str = _output_code_column
) -> pd.DataFrame:
    '''
    Build dataframe with mean ecliptic coordinates queried from the Simbad
    '''
    w: pd.DataFrame = df[base_columns + specific_columns]
    c_columns: list[str] = list(_ra_dec_columns) + specific_columns
    w = w.groupby(code_colname)[c_columns].first().reset_index()
    custom_simbad: simbad_query.Simbad = simbad_query.Simbad()
    #custom_simbad.add_vot_fields(("COO(d; ECL)", ))
    custom_simbad.add_vot_fields(
        simbad_query._simbad_mean_ecliptic_vot_fields
    )
    ecl_lon: list[Float] = []
    ecl_lat: list[Float] = []
    row: pd.Series
    i: int
    for i, row in w.iterrows():
        current_id: str = " ".join(row[code_colname].split()) # remove spaces
        result: QueryCriteriaResult
        n: int
        result, n = custom_simbad.query_object(current_id)
        lon: float = float(
            result[simbad_query._simbad_output_mean_ecliptic_lon][0]
        )
        lat: float = float(
            result[simbad_query._simbad_output_mean_ecliptic_lat][0]
        )
        ecl_lon.append(lon)
        ecl_lat.append(lat)
    w[_mean_ecliptic_lon_colname] = ecl_lon
    w[_mean_ecliptic_lat_colname] = ecl_lat
    return w
    
    
def get_additional_column_names(
    table_row: dict[str, str],
) -> list[str]:
    '''
    Extract catalogue-dependent additional column names from
    configuration setup
    '''
    columns: list[str] = []
    if table_row[_use_name_colname]:
        columns.append(_output_name_column)
    s: str
    for s in table_row[_columns_colname]:
        columns.append(s.upper())
    if table_row[_is_phi_vec_colname]:
        columns.append(_output_flux_colname)
    return columns
    
if __name__ == "__main__":
    args: AstroTablesExtractObjectsCLIArgs = parse_cli_args()
    
    data_directory: str = args.data_directory
    catalogue: str = args.catalogue
    output_filename: str = args.output_filename
    
    config_directory: str = os.path.join(
        _root_directory,
        _config_directory
    )
    code_table: astrotables.Table = astrotables.astrotables_config_loader(
        config_directory
    )
    
    specific_columns: list[str] = get_additional_column_names(
        code_table[catalogue]
    )
    base_columns: list[str] = [_output_code_column] + list(_ra_dec_columns)
    columns: list[str] = [
        _output_lon_decimal_colname, _output_lat_decimal_colname,
        _output_date_column, _output_time_column
    ]
    
    output_path: str = os.path.join(data_directory, output_filename)
    df: pd.DataFrame = pd.DataFrame()
    filename_list: list[str] = os.listdir(data_directory)
    fnm: str
    for fnm in sorted(filename_list):
        if not fnm.endswith(".xls"): ##
            continue
        src_path: str = os.path.join(data_directory, fnm)
        print(f"Processing: {src_path}..")
        df = load_append_data_to_df(
            src_path, df, base_columns + columns + specific_columns
        )
    is_consistent: bool = validate_queried_coordinates(
        df, base_columns + columns
    )
    assert is_consistent, "Critical: queried coordinates mismatched"
    objects_df: pd.DataFrame = query_mean_ecliptic_coordinates(
        df, base_columns, specific_columns
    )
    output_columns = [_output_code_column] + specific_columns
    output_columns += list(_ra_dec_columns)
    output_columns += [_mean_ecliptic_lon_colname, _mean_ecliptic_lat_colname]
    objects_df[output_columns].to_csv(output_path, index=False)
    
    #coordinate_system: str# = "equatorial"
    #coordinate_system: str = "true_ecliptic"
    #
    #for coordinate_system in _coordinate_systems:
    #    catalogue: str
    #    for catalogue in _catalogue_list:
    #        specific_columns = get_additional_column_names(code_table[catalogue])
    #        subdir_str: str = os.path.join(
    #            coordinate_system,
    #            catalogue
    #        )
    #
    #        src_subdir_str: str = os.path.join(
    #            _output_directory,
    #            subdir_str
    #        )
    #        tgt_path: str = os.path.join(
    #            src_subdir_str,
    #            "sample.csv"
    #        )
    #        if os.path.isfile(tgt_path):
    #            continue
    #        df = pd.DataFrame()
    #        fnm: str
    #        for fnm in sorted(os.listdir(src_subdir_str)):
    #            if not fnm.endswith(".xls"):
    #                continue
    #            src_path: str = os.path.join(src_subdir_str, fnm)
    #            print(
    #                f"Processing: {src_path}.."
    #            )
    #            df = load_data_to_df(src_path, df, columns+specific_columns)
    #        is_consistent = validate_queried_coordinates(df)
    #        assert is_consistent, "Critical: queried coordinates mismatched"
    #        objects_df = query_mean_ecliptic_coordinates(df, specific_columns)    
    #        output_columns = [_code_column] + specific_columns + _ra_dec_columns
    #        output_columns += [_mean_ecliptic_lon, _mean_ecliptic_lat]
    #        objects_df[output_columns].to_csv(tgt_path, index=False)
            
                

