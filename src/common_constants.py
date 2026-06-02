# File with the common constants

_root_directory: str = ".."

_ephemeris_directory: str = "ephem"
_config_directory: str = "config"
_output_directory: str = "result"
_log_directory: str = "logs"

_localization_sub_directory: str = "locale"
_font_sub_directory: str = "fonts"

_astrotables_save_sub_directory: str = "astrotables"
_astrocircle_save_sub_directory: str = "astrocircle"

_astrocircle_font_filename: str = "Symbola.otf"
_ephemeris_filename: str = "de421.bsp"
_astrotables_catalogue_info_filename: str = "catalogue_info.csv"
_astrotables_catalogue_config_filename: str = "catalogue_config.csv"
_astrotables_catalogue_objects_filename: str = "sample.csv"
_astrotables_localization_filename_base: str = "astrotables"

_astrotables_catalogue_list: tuple[str, ...] = (
    "aco",
    "gcl",
    "hh",
    "hip",
    "lbn",
    "leda",
    "ocl",
    "pn",
    "qso",
    "snr",
    "ldn",
    #"mgc", # millenium galaxy catalogue
    #"sh2", # sharpless, emission nebulae
    #"pl", # general planets, incluyding confirmed exoplanets
    #"b0", # brown dwarf, between massive planets  and low-mass stars
    #"pm" # planetary mass / free floating planets
)

_locales: tuple[str, ...] = ("ru", "en")
_default_locale: str = "ru"

_bold_style_string: str = "font: bold on"

_coordinate_systems: tuple[str, ...] = (
    "equatorial",
    "true_ecliptic"
)
_default_coordinate_system: str = "true_ecliptic"
_mean_ecl_postfix: str = "mean_ecliptic"

_default_months_per_file: int = 12
_months_per_file_values: tuple[int, ...] = tuple(range(1, 13))

_default_start_date: str = "01/01/2026"
_default_end_date: str = "01/01/2027"
_default_tz_shift: int = 3
_tz_shift_values: tuple[int, ...] = tuple(range(-12, 13))

_log_levels: tuple[int, ...] = (0, 1)
_default_log_level: int = 1

_code_colname: str = "code"
_vphi_colname: str = "vphi"
_lon_colname: str = "lon"
_lat_colname: str = "lat"
_is_phi_vec_colname: str = "is_phi_vec"
_columns_colname: str = "columns"
_columns_delimiter: str = '|'
_use_name_colname: str = "use_name"
_catlist_fullname_colname: str = "fullname"
_catlist_comment_colname: str = "comment"

_query_input_flux_colname: str = "flux(V)"

_query_output_mainid_colname: str = "MAIN_ID"
_query_output_name_colname: str = "NAME "
_query_output_ra_colname: str = "RA_d"
_query_output_dec_colname: str = "DEC_d"
_query_output_flux_colname: str = "FLUX_V"
_query_output_lon_colname: str = "RA_ECL_d_l"
_query_output_lat_colname: str = "DEC_ECL_d_b"

_table_lon_colname: str = "LON"
_table_lat_colname: str = "LAT"
_table_ra_colname: str = "RA"
_table_dec_colname: str = "DEC"

_output_code_column: str = "Code"
_output_date_column: str = "Date"
_output_time_column: str = "Time"

_output_base_prefix_columns: tuple[str, ...] = (
    _output_date_column, _output_time_column, _output_code_column
)
_output_name_column: str = "Name"
_output_flux_colname: str = "Flux(V)"
_output_distance_colname: str = "Distance"
_output_decimal_postfix: str = "(decim.)"
_output_lon_decimal_colname: str = (
    f"{_table_lon_colname}_{_output_decimal_postfix}"
)
_output_lat_decimal_colname: str = (
    f"{_table_lat_colname}_{_output_decimal_postfix}"
)
_output_ra_decimal_colname: str = (
    f"{_table_ra_colname}_{_output_decimal_postfix}"
)
_output_dec_decimal_colname: str = (
    f"{_table_dec_colname}_{_output_decimal_postfix}"
)
_output_base_postfix_columns: tuple[str, ...] = (
    _output_distance_colname,
    "",
    _output_lon_decimal_colname, _output_lat_decimal_colname,
    f"Sun_{_output_lon_decimal_colname}", f"Sun_{_output_lat_decimal_colname}",
    "",
    _output_ra_decimal_colname, _output_dec_decimal_colname,
    f"Sun_{_output_ra_decimal_colname}", f"Sun_{_output_dec_decimal_colname}",
    "",
    _table_lon_colname, _table_lat_colname,
    f"Sun_{_table_lon_colname}", f"Sun_{_table_lat_colname}",
    "",
    _table_ra_colname, _table_dec_colname,
    f"Sun_{_table_ra_colname}", f"Sun_{_table_dec_colname}",
)

_mean_ecliptic_lon_colname: str = f"{_table_lon_colname}_{_mean_ecl_postfix}"
_mean_ecliptic_lat_colname: str = f"{_table_lat_colname}_{_mean_ecl_postfix}"
_mean_ecliptic_lon_decimal_colname: str = (
    f"{_mean_ecliptic_lon_colname}_{_output_decimal_postfix}"
)
_mean_ecliptic_lat_decimal_colname: str = (
    f"{_mean_ecliptic_lat_colname}_{_output_decimal_postfix}"
)


_planet_names: tuple[str, ...] = (
    "sun",
    "moon",
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "pluto" # Taumantus
)

_astrocircle_localization_filename_base: str = "planet_display_names"
_astrocircle_static_objects_filename: str = "astrocircle_static_objects.csv"



