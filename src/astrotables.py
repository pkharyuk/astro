import os
import io
import re
import time
import datetime
import argparse
import logging
import typing

import xlwt
import csv

import skyfield.api
import skyfield.jpllib
import skyfield.timelib
import numpy as np

import compute
import simbad_query
import coord

from common_types import (
    Float,
    CoordPair,
    QueryInterval,
    QueryCriteriaResult
)

Table = dict[str, dict[str, str]]
VPhiInterval = tuple[Float|None, Float]

class AstroTablesCLIArgs(typing.Protocol):
    start_date: str
    end_date: str    
    catalogue: str
    tz_shift: int
    coordinate_system: str
    months_per_file: int
    log_level: int


from common_constants import (
    _root_directory,
    _ephemeris_filename,
    _coordinate_systems,
    
    _ephemeris_directory,
    _config_directory,
    _astrotables_catalogue_info_filename,
    _output_directory,
    _astrotables_save_sub_directory,
    _log_directory,
    
    _default_coordinate_system,
    _astrotables_catalogue_list,
    _astrotables_catalogue_info_filename,
    _astrotables_catalogue_config_filename,
    
    _default_months_per_file,
    _months_per_file_values,
    _default_start_date,
    _default_end_date,
    _default_tz_shift,
    _tz_shift_values,
    _log_levels,
    _default_log_level,
    
    _code_colname,
    _vphi_colname,
    _lon_colname,
    _lat_colname,
    _is_phi_vec_colname,
    _columns_colname,
    _columns_delimiter,
    _use_name_colname,
    _catlist_fullname_colname,
    _catlist_comment_colname,

    _query_input_flux_colname,

    _query_output_mainid_colname,
    _query_output_name_colname,
    _query_output_ra_colname,
    _query_output_dec_colname,
    _query_output_flux_colname,
    _query_output_lon_colname,
    _query_output_lat_colname,

    _table_lon_colname,
    _table_lat_colname,
    _table_ra_colname,
    _table_dec_colname,

    _output_base_prefix_columns,
    _output_name_column,
    _output_flux_colname,
    _output_base_postfix_columns,
    
    _bold_style_string
)
_default_catalogue: str = "hip"


def parse_cli_args():
    '''
    Parse command line arguments
    '''
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Astrotables: compute conjunctions between Sun and static objects"
        )
    )
    parser.add_argument(
        "--start_date", help="DD/MM/YYYY", type=str,
        default=_default_start_date
    )
    parser.add_argument(
        "--end_date", help="DD/MM/YYYY", type=str, default=_default_end_date
    )
    parser.add_argument(
        "--catalogue", help="|".join(_astrotables_catalogue_list), type=str,
        choices=_astrotables_catalogue_list, default=_default_catalogue
    )
    parser.add_argument(
        "--tz_shift", type=int, choices=_tz_shift_values,
        default=_default_tz_shift
    )
    parser.add_argument(
        "--coordinate_system", type=str, choices=_coordinate_systems,
        default=_default_coordinate_system
    )
    parser.add_argument(
        "--months_per_file", type=int, choices=_months_per_file_values,
        default=_default_months_per_file
    )
    parser.add_argument(
        "--log_level", type=int, choices=_log_levels,
        default=_default_log_level
    )
    args: AstroTablesCLIArgs = parser.parse_args()
    return args

def setup_logger(
    log_directory: str,
    log_filename: str,
    logger_name: str = "astrotables_logger"
) -> logging.Logger:
    '''
    Initialize logging instance
    '''
    os.makedirs(log_directory, exist_ok=True)
    logger: logging.Logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    file_handler: logging.FileHandler = logging.FileHandler(
        os.path.join(log_directory, log_filename)
    )
    file_handler.setLevel(logging.INFO)
    formatter: logging.Formatter = logging.Formatter(
        "[%(levelname)s] %(asctime)s :: %(message)s"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger
    
def send_log_message(
    msg: str, logger: logging.Logger|None = None
) -> None:
    '''
    Send message to the standard output and to logger.
    '''
    if logger is not None:
        logger.info(msg)
    print(msg)

def parse_vphi_string(s: str) -> list[VPhiInterval]:
    '''
    Substitution function in order to remove eval() call.
    Parse the latitude intervals from config file.
    '''
    pair_matching_pattern: str = r"\[\s*(None|[0-9.]+)\s*,\s*([0-9.]+)\s*\]"
    pairs: list[tuple[str, str]] = re.findall(pair_matching_pattern, s)
    vphi: list[VPhiInterval] = []
    a: str
    b: str
    for a, b in pairs:
        u: float|None = None
        if a != "None":
            u = float(a)
        v: float = float(b)
        vphi.append((u, v))
    return vphi

def load_catalogue_info(
    table: Table,
    catalogue_info_path: str,
    csv_delimiter: str = ',',
    csv_quotechar: str = '\'',
) -> None:
    '''
    Load catalogue information from the config file. Contains short
    descriptions
    '''
    csvfile: io.TextIOWrapper
    with open(catalogue_info_path, 'r') as csvfile:
        fid: csv.DictReader = csv.DictReader(
            csvfile, delimiter=csv_delimiter, quotechar=csv_quotechar
        )
        row: dict[str, str]
        for row in fid:
            crow: str = row[_code_colname]
            table[crow][_catlist_fullname_colname] = (
                row[_catlist_fullname_colname]
            )
            table[crow][_catlist_comment_colname] = (
                row[_catlist_comment_colname]
            )
    
def load_table_parameters(
    config_path: str,
    catalogue_info_path: str,
    csv_delimiter: str = ',',
    csv_quotechar: str = '\'',
) -> Table:
    '''
    Load configuration parameters and basic descriptions for catalogues
    '''
    table: Table = dict()
    csvfile: io.TextIOWrapper
    with open(config_path, 'r') as csvfile:
        fid: csv.DictReader = csv.DictReader(
            csvfile, delimiter=csv_delimiter, quotechar=csv_quotechar
        )
        row: dict[str, str]
        for row in fid:
            # angle distance
            vphi: list[VPhiInterval] = parse_vphi_string(
                row[_vphi_colname]
            ) # safer
            is_phi_vec: bool = (len(vphi) > 1) or (vphi[0][0] is not None)
            # columns
            columns: list[str] = []
            if len(row[_columns_colname]) > 0:
                columns += row[_columns_colname].split(_columns_delimiter)
            # name
            use_name: bool = bool(row[_use_name_colname])
            # fill in table
            table[row[_code_colname]] = {
                _vphi_colname: vphi,
                _is_phi_vec_colname: is_phi_vec,
                _columns_colname: columns,
                _use_name_colname: use_name
            }
    load_catalogue_info(
        table, catalogue_info_path, csv_delimiter, csv_quotechar
    )
    return table

def make_list_header(
    ws: xlwt.Worksheet,
    table_row: dict[str, str],
    rc_x: list[int, int],
) -> None:
    '''
    Fulfills the first row of the excel file's list (column names)
    '''
    style: xlwt.Style.XFStyle = xlwt.easyxf(_bold_style_string)
    
    rowx: int = rc_x[0]
    colx: int = rc_x[1]
    ws.write(
        rowx, colx, table_row[_catlist_fullname_colname], style=style
    )
    rowx += 1
    ws.write(
        rowx, colx, table_row[_catlist_comment_colname], style=style
    )
    rowx += 1
    s: str
    for s in _output_base_prefix_columns:
        ws.write(rowx, colx, s,  style=style)
        colx += 1
    if table_row[_use_name_colname]:
        ws.write(rowx, colx, _output_name_column, style=style)
        colx += 1
    for s in table_row[_columns_colname]:
        ws.write(rowx, colx, s.upper(), style=style)
        colx += 1
    if table_row[_is_phi_vec_colname]:
        ws.write(rowx, colx, _output_flux_colname, style=style)
        colx += 1
    for s in _output_base_postfix_columns:
        ws.write(rowx, colx, s, style=style)
        colx += 1
    rc_x[0] = rowx + 1
    rc_x[1] = 0
    
def formulate_query(
    code: str,
    ra_interest: QueryInterval, # hour
    dec_interest: QueryInterval # degree
) -> str:
    '''
    Computes query intervals and creates their string representation
    suitable to be passed within a Simbad script
    '''
    query: str = f"cat in ('{code}') & "
    # e.g., equinox date
    if abs(ra_interest[1] - ra_interest[0]) > 0.5*compute._max_hour:
        query += f"(rah >= {ra_interest[0]} | rah < {ra_interest[1]})"
    else:
        query += f"(rah >= {ra_interest[0]} & rah < {ra_interest[1]})"
    query += f" & (dec > {dec_interest[0]} & dec < {dec_interest[1]})"
    return query

def write_row(
    ws: xlwt.Worksheet,
    buffer_list: list[str],
    rc_x: list[int, int]
) -> None:
    '''
    Fulfill an excel-list row
    '''
    rowx: int = rc_x[0]
    colx: int = rc_x[1]
    element: str
    for element in buffer_list:
        ws.write(rowx, colx, element)
        colx += 1
    rc_x[0] = rowx + 1
    rc_x[1] = 0
    
def astrotables_config_loader(
    config_directory: str,
    config_filename: str = _astrotables_catalogue_config_filename,
    info_filename: str = _astrotables_catalogue_info_filename
) -> Table:
    '''
    Helper to load configuration parameters
    '''
    if not os.path.isdir(config_directory):
        raise ValueError("No directory with configuration settings")
    config_path: str = os.path.join(config_directory, config_filename)
    if not os.path.isfile(config_path):
        raise ValueError("No file with configuration settings")
    info_path: str = os.path.join(config_directory, info_filename)
    if not os.path.isfile(info_path):
        raise ValueError("No file with catalogue information")
    code_table: Table = load_table_parameters(config_path, info_path)
    return code_table
    
def retrieve_object_names(
    code_config: dict[str, str],
    alt_names: list[str],
) -> list[str]:
    '''
    Handle object identificators queried from the Simbad.
    Parse and format them in a form suitable to be put in the table
    '''
    names: list[str] = []
            
    if code_config[_use_name_colname]:
        lname: str = ""
        alt_name: str
        for alt_name in alt_names:
            if not alt_name.startswith(_query_output_name_colname):
                continue
            if len(lname) > 0:
                lname += " / "
            lname += alt_name.replace(
                _query_output_name_colname, ''
            )
        names.append(lname)
    colname: str
    for colname in code_config[_columns_colname]:
        locid: str = ""
        alt_name: str
        for alt_name in alt_names:
            if not alt_name.startswith(colname.upper() + ' '):
                continue
            if len(locid) > 0:
                locid += ' / '
            locid += alt_name.replace("*", '') 
        names.append(locid)
    return names
    
def append_rows_to_hdms_coord_line(
    obj_coord_pair: CoordPair,
    hdms_coord_line: list[str],
    is_ecliptic: bool = False
) -> None:
    '''
    Helper function to add hour/decimal representation to the line
    '''
    obj_sph_lon_c: coord.Coord
    if is_ecliptic:
        obj_sph_lon_c = coord.Coord(
            0, 0, obj_coord_pair[0]*compute._seconds_per_degree, 1, "degree"
        )
    else:
        obj_sph_lon_c: coord.Coord = coord.Coord(
            0, 0, obj_coord_pair[0]*compute._seconds_per_degree, 1, "hour"
        )
    hdms_coord_line.append(str(obj_sph_lon_c))
    obj_sph_lat_c: coord.Coord = coord.Coord(
        0,
        0,
        abs(obj_coord_pair[1])*compute._seconds_per_degree,
        int(np.sign(obj_coord_pair[1])),
        "degree"
    )
    hdms_coord_line.append(str(obj_sph_lat_c))
    
def check_vmag_levels(
    code_config,
    vmag: float|None,
    hdist: float
) -> bool:
    '''
    Reject or accept object basing on the flux values and configuration file
    '''
    reject: bool = True
    hdist = abs(hdist)
    if vmag is not None:
        #vmag_val: float = float(vmag)
        vml: float|None
        hdl: float
        for vml, hdl in code_config[_vphi_colname]:
            if vml is None or vmag < vml:
                reject = hdist >= hdl
            if not reject:
                break
    return reject

def astrotables_main_loop(
    code_config: dict[str, str],
    code: str,
    day_start: datetime.date,
    day_end: datetime.date,
    ephemeris_directory: str,
    output_directory: str,
    log_directory: str,
    months_per_file: int,
    timezone_shift: datetime.timedelta,
    coordinate_system: str = _default_coordinate_system,
    ephemeris_filename: str = _ephemeris_filename,
    log_level: int = _default_log_level
    #progressBar = None,
) -> None:
    '''
    Handles main logic behind the scenes.
    -- load ephemerides, configuration files
    -- set up logger
    -- process each day in a main loop
        -- select border Sun positions
        -- formulatie search query
        -- query and process data from Simbad
    -- create excel file with results
    '''
    # todo: split into more smaller functions
    assert coordinate_system in _coordinate_systems
    assert months_per_file in _months_per_file_values
    dt_day: datetime.timedelta = datetime.timedelta(days=1)
    os.makedirs(output_directory, exist_ok=True)
    logger: logging.Logger|None = None
    if log_level > 0:
        log_filename: str = (
            f"{code.upper()}_{day_start.strftime('%d-%m-%Y')}--"
            f"{(day_end - dt_day).strftime('%d-%m-%Y')}"
            f"_{coordinate_system}.log"
        )
        logger = setup_logger(log_directory, log_filename)
    
    curdate: datetime.datetime = datetime.datetime.combine(
        day_start, datetime.time(0)
    )
    curmonth: int = curdate.month 
    wb: xlwt.Workbook.Workbook = xlwt.Workbook()
    sheetname: str = f"{curdate.strftime('%b')} {str(curdate.year)[-2:]}"
    sheet_num: int = 0
    ws: xlwt.Worksheet = wb.add_sheet(sheetname)
    rc_x: list[int, int] = [0, 0]
    make_list_header(ws, code_config, rc_x)
    
    custom_simbad: simbad_query.Simbad = simbad_query.Simbad()
    if len(code_config[_columns_colname]) > 0:
        custom_simbad.add_vot_field(f"id({code})")
    if code_config[_is_phi_vec_colname]:
        custom_simbad.add_vot_field(_query_input_flux_colname)
    #customsimbad_query.Simbad.ROW_LIMIT = -1
    
    
    ephemeris: skyfield.jpllib.SpiceKernel = compute.load_ephemeris(
        ephemeris_directory, ephemeris_filename
    )
    ts: skyfield.timelib.Timescale = skyfield.api.load.timescale()   
    all_days: int = (day_end - day_start).days
    numday: int
    for numday in range(all_days):
        objects_per_day: int = 0
        if curdate.month != curmonth:
            curmonth = curdate.month
            sheet_num += 1
            if sheet_num == months_per_file:
                c_day_end: datetime.date = curdate - dt_day
                save_filename: str = (
                    f"{code.upper()}_{day_start.strftime('%d-%m-%Y')}--"
                    f"{c_day_end.strftime('%d-%m-%Y')}_{coordinate_system}.xls"
                )
                save_path: str = os.path.join(output_directory, save_filename)
                msg: str = f"Saving to: {save_path}"
                send_log_message(msg, logger)
                wb.save(save_path)
                
                wb: xlwt.Workbook.Workbook = xlwt.Workbook()
                sheet_num = 0
                day_start = curdate
            sheetname = f"{curdate.strftime('%b')} {str(curdate.year)[-2:]}"
            ws: xlwt.Worksheet = wb.add_sheet(sheetname)
            rc_x = [0, 0]
            make_list_header(ws, code_config, rc_x)
            
        vphi: float
        _, vphi = code_config[_vphi_colname][0]
        t_start_utc: datetime.datetime = curdate - timezone_shift
        t_end_utc: datetime.datetime = t_start_utc + dt_day
        
        ras: QueryInterval
        decs: QueryInterval
        ra_interest, dec_interest = compute.select_query_intervals(
            ts, t_start_utc, t_end_utc, ephemeris["earth"], ephemeris["sun"],
            vphi, coordinate_system
        )

        query: str = formulate_query(code, ra_interest, dec_interest)
        n_results: int
        result: QueryCriteriaResult
        result, n_results = custom_simbad.query_criteria(query)
        if n_results == 0:
            msg: str = f"Day {numday+1}/{all_days} finished w/o output"
            send_log_message(msg, logger)
            #if progressBar is not None:
            #    progressBar.setValue(numday / all_days * 100)
            curdate = curdate + dt_day
            continue
        lines: list[list[str]] = []
        #############################################
        obj_ra_str: str
        obj_dec_str: str
        obj_main_id: str
        i: int
        for i, (obj_main_id, obj_ra_str, obj_dec_str) in enumerate(
            zip(
                result[_query_output_mainid_colname],
                result[_query_output_ra_colname],
                result[_query_output_dec_colname]
            )
        ):
        # colnames = [
        #    _query_output_mainid_colname,
        #    _query_output_ra_colname,
        #    _query_output_dec_colname
        #]
        # for i, row in enumerate(
        #    zip(*[result[colname] for colname in colnames])
        #):
            obj_ra: Float = float(obj_ra_str) / compute._degrees_per_hour
            obj_dec: Float = float(obj_dec_str)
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
            ##############################################3
            if t is None:
                msg: str = (
                    f"skipped: {ra_interest} ra={obj_ra} dec={obj_dec}"
                    f" [{obj_main_id}]"
                )
                send_log_message(msg, logger)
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
            if code_config[_is_phi_vec_colname]:
                vmag_str: str = result[_query_output_flux_colname][i]
                vmag: float|None = None
                if len(vmag_str) > 0:
                    vmag = float(vmag_str)
                reject: bool = check_vmag_levels(code_config, vmag, hdist)
                if reject:
                    msg: str = (
                        f"rejected (flux/distance): vmag={vmag} hdist={hdist}"
                        f" [{obj_main_id}]"
                    )
                    send_log_message(msg, logger)
                    continue
                    
            t += timezone_shift
            conjunction_date_str: str = t.strftime("%d/%m/%Y")
            conjunction_time_str: str = t.strftime("%H:%M:%S")
            
            line: list[str] = [
                conjunction_date_str, conjunction_time_str, obj_main_id
            ]
            alt_names: list[str] = custom_simbad.query_object_ids(obj_main_id)
            object_names: list[str] = retrieve_object_names(
                code_config, alt_names
            )
            line += object_names
            if code_config[_is_phi_vec_colname]:
                if vmag is None:
                    line.append("")
                else:
                    line.append(f"{vmag:.3f}")
                    
            line.append(f"{hdist:.5f}")
                      
            hdms_coord_line: list[str] = [""]
            append_rows_to_hdms_coord_line(
                (obj_lon, obj_lat), hdms_coord_line, is_ecliptic=True
            )
            append_rows_to_hdms_coord_line(
                (sun_lon, sun_lat), hdms_coord_line, is_ecliptic=True
            )
            hdms_coord_line.append("")
            append_rows_to_hdms_coord_line(
                (obj_ra, obj_dec), hdms_coord_line, is_ecliptic=False
            )
            append_rows_to_hdms_coord_line(
                (sun_ra, sun_dec), hdms_coord_line, is_ecliptic=False
            )
            
            decimal_coord_line: list[str] = [""]
            decimal_coord_line += [f"{obj_lon:.6f}", f"{obj_lat:.6f}"]
            decimal_coord_line += [f"{sun_lon:.6f}", f"{sun_lat:.6f}"]
            decimal_coord_line.append("")
            decimal_coord_line += [f"{obj_ra:.6f}", f"{obj_dec:.6f}"]
            decimal_coord_line += [f"{sun_ra:.6f}", f"{sun_dec:.6f}"]
            
            line += decimal_coord_line + hdms_coord_line
                        
            lines.append(line)
            objects_per_day += 1
        curdate = curdate + dt_day
        if objects_per_day > 0:
            lines: list[str] = sorted(lines, key=lambda x: x[1])
            line: str
            for line in lines:
                write_row(ws, line, rc_x)
            write_row(ws, [''], rc_x)
        msg: str = f"Day {numday+1}/{all_days} finished"
        send_log_message(msg, logger)
        #if progressBar is not None:
        #    progressBar.setValue((numday+1.0) / all_days * 100)
    save_filename: str = (
        f"{code.upper()}_{day_start.strftime('%d-%m-%Y')}--"
        f"{(day_end - dt_day).strftime('%d-%m-%Y')}_{coordinate_system}.xls"
    )
    save_path: str = os.path.join(output_directory, save_filename)
    msg: str = f"Saving to: {save_path}"
    send_log_message(msg, logger)
    wb.save(save_path)
    if log_level > 0:
        logging.shutdown()
    
if __name__ == '__main__':
    args: AstroTablesCLIArgs = parse_cli_args()
    
    d1: datetime.datetime = datetime.datetime.strptime(
        args.start_date, "%d/%m/%Y"
    )
    d2: datetime.datetime = datetime.datetime.strptime(
        args.end_date, "%d/%m/%Y"
    )
    cat: str = args.catalogue
    months_per_file: int = args.months_per_file
    tz_shift: datetime.timedelta = datetime.timedelta(hours=args.tz_shift)
    coordinate_system: str = args.coordinate_system
    log_level: int = args.log_level
    
    output_directory: str = os.path.join(
        _root_directory,
        _output_directory,
        _astrotables_save_sub_directory
    )
    ephemeris_directory: str = os.path.join(
        _root_directory,
        _ephemeris_directory
    )
    config_directory: str = os.path.join(
        _root_directory,
        _config_directory
    )
    log_directory: str = os.path.join(
        _root_directory,
        _log_directory
    )
    
    code_table: Table = astrotables_config_loader(config_directory)
    astrotables_main_loop(
        code_table[cat],
        cat,
        d1,
        d2,
        ephemeris_directory,
        output_directory,
        log_directory,
        months_per_file,
        tz_shift,
        coordinate_system,
        log_level=log_level
    )
        
        
        
        
