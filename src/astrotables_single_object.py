import re
import os
import datetime
import typing
import argparse

import xlwt
import numpy as np
import skyfield.jpllib
import skyfield.api
import skyfield.timelib

import coord
import compute
import simbad_query
import astrotables

from common_types import (
    Float,
    CoordPair,
    QueryCriteriaResult
)

class AstroTablesSingleObjectCLIArgs(typing.Protocol):
    object_name: str
    start_date: str
    end_date: str
    tz_shift: int
    add_flux_value: bool

from common_constants import (
    _ephemeris_filename,
    _coordinate_systems,
    _root_directory,
    _output_directory,
    _ephemeris_directory,
    _astrotables_save_sub_directory,
    
    _output_base_prefix_columns,
    _output_base_postfix_columns,
    _query_input_flux_colname,
    _output_flux_colname,
    _query_output_flux_colname,
    _mean_ecliptic_lon_colname,
    _mean_ecliptic_lat_colname,
    _default_tz_shift,
    _tz_shift_values,
    _output_ra_decimal_colname,
    _output_dec_decimal_colname,
    _mean_ecliptic_lon_decimal_colname,
    _mean_ecliptic_lat_decimal_colname,
    _table_ra_colname,
    _table_dec_colname,
    _bold_style_string,
    _query_output_mainid_colname,
    _query_output_ra_colname,
    _query_output_dec_colname,
    _query_output_lon_colname,
    _query_output_lat_colname
)

_default_start_date: str = "01/01/2026"
_default_end_date: str = "01/01/2027"

_decimal_colnames: tuple[str, ...] = (
    _output_ra_decimal_colname, _output_dec_decimal_colname,
    _mean_ecliptic_lon_decimal_colname, _mean_ecliptic_lat_decimal_colname
)
_hdms_colnames: tuple[str, ...] = (
    _table_ra_colname, _table_dec_colname,
    _mean_ecliptic_lon_colname, _mean_ecliptic_lat_colname
)

def parse_cli_args():
    '''
    Parse command line arguments
    '''
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Astrotables: query data and compute Sun-single static object"
            " conjunctions"
        )
    )
    parser.add_argument("--object_name", type=str)
    parser.add_argument(
        "--start_date", help="DD/MM/YYYY", type=str,
        default=_default_start_date
    )
    parser.add_argument(
        "--end_date", help="DD/MM/YYYY", type=str, default=_default_end_date
    )
    parser.add_argument(
        "--tz_shift", type=int, choices=_tz_shift_values,
        default=_default_tz_shift
    )
    parser.add_argument("--add_flux_value", type=bool, default=True)
    args: AstroTablesSingleObjectCLIArgs = parser.parse_args()
    return args
    
def convert_string_to_filename(s: str) -> str:
    '''
    Several object identifiers may contain characters unacceptable to be used
    in a filename
    '''
    unacceptable_patterns: str = r"""[*?\/\\"><| :]"""
    collapse_underscores_pattern: str = r"_+"
    s = re.sub(unacceptable_patterns, "_", s)
    s = re.sub(collapse_underscores_pattern, "_", s)
    s = s.strip("_")
    return s

def simple_split(s: str, delimiter: str = ' ') -> tuple[str, str]:
    '''
    Return the part after the first space
    OR a full string, if no space detecteed
    '''
    if delimiter in s:
        return s.split(' ', 1)
    return s, ""
    
def strip_name(s: str) -> str:
    '''
    Remove "NAME " prefix
    '''
    return s.replace("NAME ", "")
    
def write_lines_to_excel_table(
    wb: xlwt.Workbook,
    main_id: str,
    lines_dict: dict[str, list[list[str]]],
    columns: tuple[str, ...],
    style: xlwt.Style.XFStyle,
    row_offset: int
) -> None:
    '''
    Write lines of data store in lines_dict to the excel file.
    key = coordinate system = excel list
    '''
    coordinate_system: str
    lines: list[list[str]]
    for coordinate_system, lines in lines_dict.items():
        ws: xlwt.Worksheet = wb.add_sheet(coordinate_system)
        ws.write(0, 0, main_id, style=style)
        j: int
        val: str
        for j, val in enumerate(columns):
            ws.write(row_offset, j, val, style=style)
        i: int
        line: list[str]
        for i, line in enumerate(lines):
            for j, val in enumerate(line):      
                ws.write(i+row_offset+1, j, val)

def get_queried_value(
    queried_data: dict[str, list[str]],
    colname: str,
    ind: int = 0
) -> Float:
    sval: str = queried_data[colname][ind]
    return sval
                
def get_queried_float_value(
    queried_data: dict[str, list[str]],
    colname: str,
    ind: int = 0
) -> Float:
    sval: str = get_queried_value(queried_data, colname, ind)
    return float(sval)

def convert_ra_dec_lon_lat_to_hdms(
    obj_ra: Float,
    obj_dec: Float,
    obj_lon_mean_ecl: Float,
    obj_lat_mean_ecl: Float,
) -> tuple[str, str, str, str]:
    obj_ra_c: coord.Coord = coord.Coord(
        0, 0, obj_ra*compute._seconds_per_degree, 1, "hour"
    )
    obj_dec_c = coord.Coord(
        0, 0, abs(obj_dec)*compute._seconds_per_degree, int(np.sign(obj_dec)),
        "degree"
    )
    obj_lon_mean_ecl_c = coord.Coord(
        0, 0, obj_lon_mean_ecl*compute._seconds_per_degree, 1, "degree"
    )
    obj_lat_mean_ecl_c = coord.Coord(
        0, 0, abs(obj_lat_mean_ecl)*compute._seconds_per_degree,
        int(np.sign(obj_lat_mean_ecl)), "degree"
    )
    c: str
    return (
        str(c) for c in (
            obj_ra_c, obj_dec_c, obj_lon_mean_ecl_c, obj_lat_mean_ecl_c
        )
    )
    
def write_data_sheet_to_excel(
    wb: xlwt.Workbook,
    main_id: str,
    alt_names: list[str],
    ra_dec_coords: CoordPair,
    lon_lat_mean_ecl_coords: CoordPair,
    style: xlwt.Style.XFStyle,
    row_offset: int,
    col_offset: int = 0,
    flux_value: str = "",
    sheetname: str = "Object",
    decimal_colnames: tuple[str, ...] = _decimal_colnames,
    hdms_colnames: tuple[str, ...] = _hdms_colnames
) -> None:
    ws: xlwt.Worksheet = wb.add_sheet(sheetname)
    ws.write(0, 0, main_id, style=style)
    prev_alt_name_key: str = ""
    i: int
    alt_name: str
    for i, alt_name in enumerate(sorted(alt_names)):
        alt_name_key: str
        alt_name_value: str
        alt_name_key, alt_name_value = simple_split(alt_name)
        if prev_alt_name_key != alt_name_key:
            ws.write(i+row_offset, col_offset, alt_name_key, style=style)
            prev_alt_name_key = alt_name_key
        ws.write(i+row_offset, col_offset+1, alt_name_value)
    col_offset += 3
    obj_ra: Float
    obj_dec: Float
    obj_ra, obj_dec = ra_dec_coords
    obj_lon_mean_ecl: Float
    obj_lat_mean_ecl: Float
    obj_lon_mean_ecl, obj_lat_mean_ecl = lon_lat_mean_ecl_coords
    
    obj_ra_s: str
    obj_dec_s: str
    obj_lon_mean_ecl_s: str
    obj_lat_mean_ecl_s: str
    obj_ra_s, obj_dec_s, obj_lon_mean_ecl_s, obj_lat_mean_ecl_s = (
        convert_ra_dec_lon_lat_to_hdms(
            obj_ra, obj_dec, obj_lon_mean_ecl, obj_lat_mean_ecl
        )
    )
    j: int
    colname: str
    value: str
    coord_value: Float
    for j, (colname, coord_value) in enumerate(
        zip(
            decimal_colnames,
            (obj_ra, obj_dec, obj_lon_mean_ecl, obj_lat_mean_ecl)
        )
    ):
        value = f"{coord_value:.6f}"
        ws.write(row_offset, j+col_offset, colname, style=style)
        ws.write(row_offset+1, j+col_offset, value)
    row_offset += 2
    for j, (colname, value) in enumerate(
        zip(
           hdms_colnames,
           (obj_ra_s, obj_dec_s, obj_lon_mean_ecl_s, obj_lat_mean_ecl_s)
        )
    ):
        ws.write(row_offset, j+col_offset, colname, style=style)
        ws.write(row_offset+1, j+col_offset, value)
    row_offset += 3
    if flux_value:
        ws.write(row_offset, col_offset, _output_flux_colname, style=style)
        ws.write(row_offset, col_offset+1, flux_value)
        
def astrotables_single_object_main_loop(
    object_name: str,
    start_date: datetime.datetime,
    end_date: datetime.datetime,
    timezone_shift: datetime.timedelta,
    save_path: str,
    ephemeris_directory: str,
    ephemeris_filename: str = _ephemeris_filename,
    add_flux_value: bool = True,
) -> None:
    custom_simbad: simbad_query.Simbad = simbad_query.Simbad()
    if add_flux_value:
        custom_simbad.add_vot_fields([_query_input_flux_colname])
    alt_names: list[str] = custom_simbad.query_object_ids(object_name)
    custom_simbad.add_vot_fields(
        simbad_query._simbad_mean_ecliptic_vot_fields
    )
    queried_data: dict[str, list[str]]
    queried_data, _ = custom_simbad.query_object(object_name)
    
    wb: xlwt.Workbook = xlwt.Workbook()
    bold_style: xlwt.Style.XFStyle = xlwt.easyxf(_bold_style_string)
    main_id: str = get_queried_value(queried_data, _query_output_mainid_colname)
    row_offset: int = 2
    
    obj_ra: float = (
        get_queried_float_value(queried_data, _query_output_ra_colname)
        / compute._degrees_per_hour
    )
    obj_dec: float = get_queried_float_value(
        queried_data, _query_output_dec_colname
    )
    obj_lon_mean_ecl: float = get_queried_float_value(
        queried_data, _query_output_lon_colname
    )
    obj_lat_mean_ecl: float = get_queried_float_value(
        queried_data, _query_output_lat_colname
    )
    obj_flux_val: str = get_queried_value(
        queried_data, _query_output_flux_colname
    )
    
    write_data_sheet_to_excel(
        wb,
        main_id,
        alt_names,
        (obj_ra, obj_dec),
        (obj_lon_mean_ecl, obj_lat_mean_ecl),
        bold_style,
        row_offset,
        flux_value=obj_flux_val
    )

    ephemeris: skyfield.jpllib.SpiceKernel = compute.load_ephemeris(
        ephemeris_directory, ephemeris_filename
    )
    ts: skyfield.timelib.Timescale = skyfield.api.load.timescale()
    curdate: datetime.datetime = start_date
    coordinate_system: str
    lines_dict: dict[str, list[list[str]]] = dict(
        (coordinate_system, []) for coordinate_system in _coordinate_systems
    )
    obj_main_id: str = strip_name(main_id)
    dt_day: datetime.timedelta = datetime.timedelta(days=1)
    while curdate < end_date:
        t_start_utc: datetime.datetime = curdate - timezone_shift
        t_end_utc: datetime.datetime = t_start_utc + dt_day
        
        for coordinate_system in _coordinate_systems:
            t: datetime.datetime|None = (
                compute.compute_sun_statobj_conjunction_time(
                    ts,
                    t_start_utc,
                    t_end_utc,
                    ephemeris["earth"],
                    ephemeris["sun"],
                    (obj_ra, obj_dec),
                    coordinate_system
                )
            )
            if t is None:
                continue
            obj_lon: Float
            obj_lat: Float
            obj_lon, obj_lat = (
                compute.compute_static_object_true_ecliptic_utc_lon_lat(
                    obj_ra, obj_dec, ts.from_datetime(t)
                )
            )
            sun_ra: Float
            sun_dec: Float
            sun_ra, sun_dec = compute.compute_sun_position(
                ts, ephemeris["earth"], ephemeris["sun"], t,
                use_true_ecliptic=False
            )
            sun_lon: Float
            sun_lat: Float            
            sun_lon, sun_lat = compute.compute_sun_position(
                ts, ephemeris["earth"], ephemeris["sun"], t,
                use_true_ecliptic=True
            )

            hdist: Float
            if coordinate_system == "true_ecliptic":
                hdist = obj_lat - sun_lat
            elif coordinate_system == "equatorial":
                hdist = obj_dec - sun_dec
            else:
                raise ValueError
                
            
            t += timezone_shift
            conjunction_date_str: str = t.strftime("%d/%m/%Y")
            conjunction_time_str: str = t.strftime("%H:%M:%S")
            
            line: list[str] = [
                conjunction_date_str, conjunction_time_str, obj_main_id
            ]
            line.append(f"{hdist:.5f}")
                      
            hdms_coord_line: list[str] = [""]
            astrotables.append_rows_to_hdms_coord_line(
                (obj_lon, obj_lat), hdms_coord_line, is_ecliptic=True
            )
            astrotables.append_rows_to_hdms_coord_line(
                (sun_lon, sun_lat), hdms_coord_line, is_ecliptic=True
            )
            hdms_coord_line.append("")
            astrotables.append_rows_to_hdms_coord_line(
                (obj_ra, obj_dec), hdms_coord_line, is_ecliptic=False
            )
            astrotables.append_rows_to_hdms_coord_line(
                (sun_ra, sun_dec), hdms_coord_line, is_ecliptic=False
            )
            
            decimal_coord_line: list[str] = [""]
            decimal_coord_line += [f"{obj_lon:.6f}", f"{obj_lat:.6f}"]
            decimal_coord_line += [f"{sun_lon:.6f}", f"{sun_lat:.6f}"]
            decimal_coord_line.append("")
            decimal_coord_line += [f"{obj_ra:.6f}", f"{obj_dec:.6f}"]
            decimal_coord_line += [f"{sun_ra:.6f}", f"{sun_dec:.6f}"]
            
            line += decimal_coord_line + hdms_coord_line
                        
            lines_dict[coordinate_system].append(line)
        curdate += dt_day
    
    columns: tuple[str, ...] = (
        _output_base_prefix_columns +  _output_base_postfix_columns
    )
    write_lines_to_excel_table(
        wb, main_id, lines_dict, columns, bold_style, row_offset
    )
    wb.save(save_path)

        

if __name__ == "__main__":
    args: AstroTablesSingleObjectCLIArgs = parse_cli_args()
    
    object_name: str = args.object_name
    start_date: str = args.start_date
    end_date: str = args.end_date
    tz_shift: int = args.tz_shift
    #add_flux_value: bool = args.add_flux_value
    
    output_directory: str = os.path.join(
        _root_directory,
        _output_directory,
        _astrotables_save_sub_directory
    )
    output_filename_base: str = convert_string_to_filename(object_name)
    save_path: str = os.path.join(
        output_directory, f"{output_filename_base}.xls"
    )
    #save_path: str = f"../result/Sgr_A.xls"

    d1: datetime.datetime = datetime.datetime.strptime(
        start_date, "%d/%m/%Y"
    )
    d2: datetime.datetime = datetime.datetime.strptime(
        end_date, "%d/%m/%Y"
    )
    timezone_shift = datetime.timedelta(hours=tz_shift)
    
    ephemeris_directory: str = os.path.join(
        _root_directory,
        _ephemeris_directory
    )
    
    astrotables_single_object_main_loop(
        object_name,
        d1,
        d2,
        timezone_shift,
        save_path,
        ephemeris_directory
    )        
