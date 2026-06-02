import os
import io
import typing
import argparse
import csv

import xlwt
import xlrd
import xlutils.copy
import xlutils.styles

import astrotables_single_object
import astrotables_localize
import localization

class AstroTablesLocalizeSingleObjectCLIArgs(typing.Protocol):
    source_path: str
    target_directory: str
    language: str

from common_constants import (
    _config_directory,
    _output_directory,
    _root_directory,
    _localization_sub_directory,
    _coordinate_systems,
    _astrotables_catalogue_list,
    _astrotables_catalogue_objects_filename,
    _astrotables_localization_filename_base,
    _locales,
    _default_locale,
    _bold_style_string
)

def parse_cli_args():
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Astrotables: localize tables and sample files"
        )
    )
    parser.add_argument("--source_directory", type=str)
    parser.add_argument("--target_directory", type=str)
    parser.add_argument("--object", type=str)
    parser.add_argument(
        "--language", type=str, choices=_locales,
        default=_default_locale
    )
    args: AstroTablesLocalizeSingleObjectCLIArgs = parser.parse_args()
    return args

def localize_xls_book(
    load_path: str,
    save_path: str,
    locale_dict: dict[str, str],
    max_row: int = 3
) -> None:
    src_book: xlrd.Book = xlrd.open_workbook(load_path, formatting_info=True)
    tgt_book: xlwt.Workbook = xlutils.copy.copy(src_book)
    n_sheets: int = src_book.nsheets
    styles: xlutils.styles.Styles = xlutils.styles.Styles(src_book)
    i: int
    for i in range(n_sheets):
        src_sheet: xlrd.sheet.Sheet = src_book.sheet_by_index(i)
        tgt_sheet: xlwt.Worksheet = tgt_book.get_sheet(i)
        tgt_sheet.cell_overwrite_ok = True
        astrotables_localize.localize_sheet_name(tgt_sheet, locale_dict)
        row: int
        if i == 0:
            for row in (2, 4, 7): ###
                astrotables_localize.localize_sheet_row(
                    src_sheet, tgt_sheet, locale_dict, row, styles,
                    min_col=3
                )
            continue
        for row in range(max_row):
            astrotables_localize.localize_sheet_row(
                src_sheet, tgt_sheet, locale_dict, row, styles
            )
    tgt_book.save(save_path)
    
        
if __name__ == "__main__":
    args: AstroTablesLocalizeSingleObjectCLIArgs = parse_cli_args()
    
    source_directory: str = args.source_directory
    target_directory: str = args.target_directory
    object_name: str = args.object
    language: str = args.language
    
    localization_directory: str = os.path.join(
        _root_directory,
        _config_directory,
        _localization_sub_directory
    )
    localization_path: str = os.path.join(
        localization_directory,
        f"{_astrotables_localization_filename_base}_{language}.csv"
    )
    locale_dict: dict[str, str] = localization.load_locale_dict(
        localization_path
    )
    
    os.makedirs(target_directory, exist_ok=True)
    filename_base: str = astrotables_single_object.convert_string_to_filename(
        object_name
    )
    filename: str = f"{filename_base}.xls"
    src_path: str = os.path.join(source_directory, filename)
    tgt_path: str = os.path.join(target_directory, filename)
    print(f"Processing: {src_path} -> {tgt_path}...")
    localize_xls_book(
        src_path, tgt_path, locale_dict
    )

    

