import os
import csv

import xlrd
import numpy as np
import pandas as pd

import compute
from astrowork import _catalogue_list

from common_constants import (
    _src_directory,
    _config_directory,
    _output_directory,
    _coordinate_systems,
    _output_ra_decimal_colname,
    _output_dec_decimal_colname,
    _output_lon_decimal_colname,
    _output_lat_decimal_colname,
    _table_lon_colname,
    _table_lat_colname,
    _mean_ecl_postfix
)

def load_xls_book(
    load_path: str,
    row_offset: int = 2
) -> pd.DataFrame:
    '''
    Load data from all lists within excel file into pandas dataframe.
    '''
    src_book: xlrd.Book = xlrd.open_workbook(load_path, formatting_info=True)
    n_sheets: int = src_book.nsheets
    df: list[list[str]] = []
    keys: list[str] = []
    k: int
    for k in range(n_sheets):
        src_sheet: xlrd.sheet.Sheet = src_book.sheet_by_index(k)
        n_rows: int = src_sheet.nrows
        i: int
        for i in range(row_offset, n_rows):
            c_row: list[str] = []
            n_cols: int = src_sheet.row_len(i)
            j: int
            for j in range(n_cols):
                cell: xlrd.sheet.Cell = src_sheet.cell(i, j)
                cval: str = cell.value
                c_row.append(cval)
            if i == row_offset:
                # get column names
                if k == 0:
                    keys += c_row
                    continue
                # validate consistency
                for j in range(len(keys)):
                    assert keys[j] == c_row[j]
                continue
            df.append(c_row)
    return pd.DataFrame(df, columns=keys)
            

if __name__ == "__main__":
    min_vals = {
        _output_ra_decimal_colname: np.inf,
        _output_dec_decimal_colname: np.inf,
        _output_lon_decimal_colname: np.inf,
        _output_lat_decimal_colname: np.inf
    }
    max_vals = {
        _output_ra_decimal_colname: -np.inf,
        _output_dec_decimal_colname: -np.inf,
        _output_lon_decimal_colname: -np.inf,
        _output_lat_decimal_colname: -np.inf
    }
    coordinate_system: str
    for coordinate_system in _coordinate_systems:
        catalogue: str
        for catalogue in _catalogue_list:
            print(f"\t\t{coordinate_system} --- {catalogue}")
            subdir_str: str = os.path.join(
                _src_directory,
                _output_directory,
                coordinate_system,
                catalogue
            )
            sample_df = pd.read_csv(
                os.path.join(subdir_str, "sample.csv"),
                index_col=_output_code_column
            )
            fnm: str
            for fnm in sorted(os.listdir(subdir_str)):
                src_path: str = os.path.join(subdir_str, fnm)
                if not fnm.endswith(".xls"):
                    continue
                print(fnm)
                cdf = load_xls_book(src_path)
                data_df = cdf.replace("", None).dropna(how="all")
                for col_data, col_sample in zip(
                    (
                        _output_ra_decimal_colname,
                        _output_dec_decimal_colname,
                        _output_lon_decimal_colname,
                        _output_lat_decimal_colname
                    ), (
                        _output_ra_decimal_colname,
                        _output_dec_decimal_colname
                        f"{_table_lon_colname}_{_mean_ecl_postfix}",
                        f"{_table_lat_colname}_{_mean_ecl_postfix}",
                    )
                ):
                    data_df[col_data] = data_df[col_data].astype(float)
                    sample_df[col_sample] = sample_df[col_sample].astype(float)
                    if col_data in (
                        _output_ra_decimal_colname,
                        _output_dec_decimal_colname
                    ):
                        x = data_df[col_data].values
                        y = sample_df.loc[
                            data_df[_output_code_column], col_sample
                        ].values
                        if col_data == _output_ra_decimal_colname:
                            x *= compute._degrees_per_hour
                            y *= compute._degrees_per_hour
                        dist = compute.angular_difference(
                            x, y
                        )
                        if col_data == _output_ra_decimal_colname:
                            dist /= compute._degrees_per_hour
                    else:
                        dist = np.abs(
                            data_df[col_data].values
                            - sample_df.loc[data_df[
                                _output_code_column], col_sample
                            ].values
                        )
                    min_dist = np.min(dist)
                    min_vals[col_data] = np.minimum(
                        min_vals[col_data], min_dist
                    )
                    max_dist = np.max(dist)
                    max_vals[col_data] = np.maximum(
                        max_vals[col_data], max_dist
                    )
                    print(
                        f"|{col_data} - {col_sample}|: "
                        f"MIN = {min_dist} / MAX = {max_dist}"
                    )
                print()
    print(min_vals)
    print(max_vals)
