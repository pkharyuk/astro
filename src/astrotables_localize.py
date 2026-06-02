import os
import io
import typing
import argparse
import csv

import xlwt
import xlrd
import xlutils.copy
import xlutils.styles

import localization

class AstroTablesLocalizeCLIArgs(typing.Protocol):
    source_directory: str
    target_directory: str
    catalogue: str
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
    parser.add_argument(
        "--catalogue", help="|".join(_astrotables_catalogue_list), type=str,
        choices=_astrotables_catalogue_list
    )
    parser.add_argument(
        "--language", type=str, choices=_locales,
        default=_default_locale
    )
    parser.add_argument(
        "--output_filename", type=str,
        default=_astrotables_catalogue_objects_filename
    )
    args: AstroTablesLocalizeCLIArgs = parser.parse_args()
    return args

def localize_sheet_name(
    sheet: xlwt.Workbook,
    locale_dict: dict[str, str],
    delimiter: str = ' '
) -> None:
    words: list[str] = sheet.name.split(delimiter)
    w: str
    new_name: str = f"{delimiter}".join(locale_dict.get(w, w) for w in words)
    sheet.name = new_name
    
def localize_sheet_row(
    src_sheet: xlrd.sheet.Sheet,
    tgt_sheet: xlwt.Workbook,
    locale_dict: dict[str, str],
    row: int,
    use_bold: bool = True,
    min_col: int = 0
) -> None:
    max_col: int = src_sheet.row_len(row)
    col: int
    for col in range(min_col, max_col):
        cell: xlrd.sheet.Cell = src_sheet.cell(row, col)
        cval: str = cell.value
        cval = locale_dict.get(cval, cval)
        xf_style: xlwt.Style.XFStyle|None = None
        if use_bold:
            xf_style = xlwt.easyxf(_bold_style_string)
        tgt_sheet.write(row, col, cval, style=xf_style)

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
        localize_sheet_name(tgt_sheet, locale_dict)
        row: int
        for row in range(max_row):
            localize_sheet_row(
                src_sheet, tgt_sheet, locale_dict, row, styles
            )
    tgt_book.save(save_path)
    
def localize_objects_list(
    load_path_csv: str,
    save_path_xls: str,
    catalogue_name: str,
    locale_dict: dict[str, str],
    csv_delimiter: str = ',',
    csv_quotechar: str = '\''
) -> None:
    bold_style: xlwt.Style.XFStyle = xlwt.easyxf(_bold_style_string)
    wb: xlwt.Workbook.Workbook = xlwt.Workbook()
    sheetname: str = f"{catalogue_name.upper()}"
    ws: xlwt.Worksheet = wb.add_sheet(sheetname)
    csvfile: io.TextIOWrapper
    with open(load_path_csv, 'r') as csvfile:
        fid: csv.DictReader = csv.DictReader(
            csvfile, delimiter=csv_delimiter, quotechar=csv_quotechar
        )
        j: int
        for j, field_name in enumerate(fid.fieldnames):
            localized_field_name: str = locale_dict.get(field_name, field_name)
            ws.write(0, j, localized_field_name, style=bold_style)
        row: dict[str, str]
        i: int
        for i, row in enumerate(fid):
            col: str
            for j, col in enumerate(fid.fieldnames):
                ws.write(i+1, j, row[col])
    wb.save(save_path_xls)
        
if __name__ == "__main__":
    args: AstroTablesLocalizeCLIArgs = parse_cli_args()
    
    source_directory: str = args.source_directory
    target_directory: str = args.target_directory
    catalogue: str = args.catalogue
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
    filename_list: list[str] = os.listdir(source_directory)
    fnm: str
    for fnm in sorted(filename_list):
        src_path: str = os.path.join(source_directory, fnm)
        if fnm == _astrotables_catalogue_objects_filename:
            fnm_base: str
            fnm_base, _ = os.path.splitext(fnm)
            tgt_path: str = os.path.join(
                target_directory, f"{fnm_base}.xls"
            )
            localize_objects_list(
                src_path, tgt_path, catalogue, locale_dict
            )
            continue
        if not fnm.endswith(".xls"):
            continue
        tgt_path: str = os.path.join(target_directory, fnm)
        print(f"Processing: {src_path} -> {tgt_path}...")
        localize_xls_book(
            src_path, tgt_path, locale_dict
        )

    #language: str = "ru"
    #localization_path: str = os.path.join(
    #    _localization_directory,
    #    f"{_localization_filename_base}_{language}.csv"
    #)
    #locale_dict: dict[str, str] = localization.load_locale_dict(
    #    localization_path
    #)
    #
    #coordinate_system: str
    #for coordinate_system in _coordinate_systems:
    #    catalogue: str
    #    for catalogue in _catalogue_list:
    #        subdir_str: str = os.path.join(
    #            coordinate_system,
    #            catalogue
    #        )
    #        src_subdir_str: str = os.path.join(
    #            _output_directory,
    #            subdir_str
    #        )
    #        tgt_subdir_str: str = os.path.join(
    #            _localization_directory,
    #            subdir_str
    #        )
    #        os.makedirs(tgt_subdir_str, exist_ok=True)
    #        
    #        fnm: str
    #        for fnm in os.listdir(src_subdir_str):
    #            src_path: str = os.path.join(src_subdir_str, fnm)
    #            if fnm == "sample.csv":
    #                tgt_path: str = os.path.join(
    #                    tgt_subdir_str, os.path.splitext(fnm)[0]+".xls"
    #                )
    #                localize_objects_list(
    #                    src_path, tgt_path, catalogue, locale_dict
    #                )
    #                continue
    #            if not fnm.endswith(".xls"):
    #                continue
    #            tgt_path: str = os.path.join(tgt_subdir_str, fnm)
    #            print(
    #                f"Processing: {src_path} -> {tgt_path}..."
    #            )
    #            localize_xls_book(
    #                src_path, tgt_path , locale_dict
    #            )
                

