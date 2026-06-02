import os
import io
import gc
import typing
import datetime
import argparse

#import xlwt
#import cv2
import numpy as np
#import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

import skyfield.timelib
import skyfield.positionlib
import skyfield.units
import skyfield.timelib
import skyfield.framelib
import skyfield.api

import compute
import localization


from common_types import (
    Float,
    CoordPair
)

class AstrocircleCLIArgs(typing.Protocol):
    start_date: str
    end_date: str
    tz_shift: int
    dT_minutes: int
    coordinate_system: str
    language: str
    

from common_constants import (
    _ephemeris_filename,
    _coordinate_systems,

    _root_directory,
    _ephemeris_directory,
    _config_directory,
    _output_directory,

    _localization_sub_directory,
    _font_sub_directory,
    
    _default_coordinate_system,
    _default_tz_shift,
    _tz_shift_values,
    
    _planet_names,
    _astrocircle_localization_filename_base,
    _astrocircle_static_objects_filename,
    _astrocircle_font_filename,
    _astrocircle_save_sub_directory,
    
    _default_locale,
    _locales
)

_default_dT_minutes: str = 10
_default_start_date: str ="01/01/2026"
_default_end_date: str ="01/01/2027"

_object_signs: dict[str, str] = {
    "sun": u"\u2609",
    "mercury": u"\u263F",
    "venus": u"\u2640",
    "moon": u"\u263D",
    "mars": u'\u2642',
    "jupiter": u"\u2643",
    "saturn": u"\u2644",
    "uranus": u"\u2645",
    "neptune": u"\u2646",
    "pluto": u"\u2BD3" # Taumantus
}


def parse_cli_args() -> AstrocircleCLIArgs:
    '''
    Helper function to parse command-line arguments
    '''
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="Astrocircle: visualize geocentric planet positions"
    )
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
    parser.add_argument(
        "--dT_minutes", type=int, default=_default_dT_minutes
    )
    parser.add_argument(
        "--coordinate_system", type=str, choices=_coordinate_systems,
        default=_default_coordinate_system
    )
    parser.add_argument(
        "--language", type=str, choices=_locales,
        default=_default_locale
    )
    args: AstrocircleCLIArgs = parser.parse_args()
    return args

def select_display_text(
    default_string: str,
    key: str,
    locale_dict: dict[str, str]|None = None
) -> str:
    '''
    Query localized text if any
    '''
    if (locale_dict is None) or (key not in locale_dict):
        return default_string
    return locale_dict[key]

def is_left_polar_halfspace(
    angle: float,
    start_shift: float = 180.,
    eps: float = 1
) -> bool:
    '''
    Determine whether the angle comes from the left half of the circle
    '''
    alpha: Float = compute.wrap_degrees_180(angle + start_shift)
    return -90 <= alpha + eps <= 90.
    
def setup_astrocircle(
    ax: plt.Axes,
    orbits_r: list[Float],
    zero_location: str,
    title_x: Float = 0.7,
    title_y: Float = 1.075,
    title_fontsize: int = 21,
    default_title: str = "Planet movements on the ecliptic plane",
    locale_title_key: str = "title",
    localization_dict: dict[str, str]|None = None
) -> None:
    '''
    Configure the polar plot: grid for every pi/3 angle, tick only for the 0,
    set the zero angle location
    '''
    ax.set_theta_zero_location(zero_location)
    ax.set_yticks(orbits_r)
    ax.set_yticklabels([])
    angles = np.arange(0., 2*np.pi, np.pi/6)
    ax.set_xticks(angles)
    ax.set_xticklabels([f"{int(round(np.degrees(a)))}" for a in angles])
    ax.grid(alpha=0.5, lw=0.25)
    #xticks = ax.get_xticks()
    #ax.set_xticklabels([0 if t == xticks[0] else "" for t in xticks])
    title: str = select_display_text(
        default_title, locale_title_key, localization_dict
    )
    ax.set_title(
        title, x=title_x, y=title_y, pad=1, fontweight="bold",
        fontsize=title_fontsize
    )
    
def plot_planet(
    ax: plt.Axes,
    planet: str,
    r: Float,
    phi_rad: Float,
    phi_deg: Float,
    localization_dict: dict[str, str]|None = None,
    font_prop: fm.FontProperties|None = None,
    object_signs: dict[str, str] = _object_signs
) -> None:
    '''
    Helper function to display planet on its orbit
    '''
    cname: str = select_display_text(
        planet.capitalize(), planet, localization_dict
    )
    object_sign: str = object_signs[planet]
    label: str = f"{object_sign}   {cname}: {phi_deg:.3f}"
    ax.plot(
        (0, phi_rad),
        (0, r),
        c="firebrick",
        linewidth=0.95,
        alpha=0.9,
        label=label,
        antialiased=True,
        solid_capstyle="round"
    )
    ax.text(
        phi_rad,
        r,
        object_sign,
        ha="center",
        va="center",
        fontsize=15,
        fontproperties=font_prop,
        weight="bold"
    )
    
def plot_single_static_object(
    ax: plt.Axes,
    static_object_name: str,
    lon: Float,
    r_max: Float,
    minus_dr: Float,
    plus_dr: Float,
    current_r: Float,
) -> None:
    '''
    Add tick and text label to the polar circle
    '''
    lon_rad: Float = np.radians(lon)
    ax.plot(
        (lon_rad, lon_rad),
        (r_max-minus_dr, r_max+plus_dr),
        lw=1,
        zorder=1,
        c="darkred",
        clip_on=False,
        alpha=0.5
    )
    ax.plot(
        (lon_rad, lon_rad),
        (0., r_max),
        "--",
        lw=0.5,
        zorder=1,
        c="gray",
        clip_on=False,
        alpha=0.5
    )
    label: mpl.text.Text = ax.text(
        lon_rad,
        current_r,
        static_object_name,
        rotation=compute.wrap_degrees_180(lon),
        fontsize=8,
        rotation_mode="anchor",
        clip_on=False,
        zorder=1,
        ha="right"
    )
    if is_left_polar_halfspace(lon, 180.):
        label.set_rotation(lon+180.)
        label.set_ha("left")    
        
def ploat_all_static_objects(
    ax: plt.Axes,
    static_objects: dict[str, float],
    max_cnt: int = 1,
    max_dlon: Float = 1.,
    plus_dr_0: float = 0.5,
    minus_dr_0: float = 0.05,
    alpha_r: Float = 0.2
) -> None:
    '''
    Add ticks and static object names to the polar circle.
    Left and right half circles employ different text rotations.
    Tried to fix the overlap issue (limited solution)
    '''
    r_max: Float = ax.get_rmax()
    plon: Float|None = None
    pr: Float|None = None
    #pname: str|None = None
    cnt: int = 0
    plus_dr: Float = plus_dr_0
    minus_dr: Float = minus_dr_0
    static_object_name: str
    lon: Float
    for (static_object_name, lon) in static_objects.items():
        current_r: Float = r_max
        if (
            (plon is not None)
            and (abs(lon-plon) < max_dlon)
            and (cnt < max_cnt)
        ):
            current_r = pr - alpha_r*len(static_object_name)
            cnt += 1
            plus_dr = minus_dr_0
            minus_dr = plus_dr_0
        else:
            cnt = 0
            plus_dr = plus_dr_0
            minus_dr = minus_dr_0
        plot_single_static_object(
            ax, static_object_name, lon, r_max, minus_dr, plus_dr,
            current_r
        )
        plon = lon
        pr = current_r
        #pname = static_object_name
    ax.set_ylim(0, r_max)
    xticks: np.ndarray = ax.get_xticks()
    ax.set_xticklabels([0 if lon == xticks[0] else "" for lon in xticks])        
        

def plot_astrocircle(
    orbits_phi_degrees: np.ndarray,
    datetime: datetime.datetime,
    save_dirname: str,
    save_filename_base: str = "planets",
    orbit_step: float = 1.,
    orbit_step_alpha: float = 0.93,
    orbit_0: float = 2.,
    figsize: tuple[int, int] = (10, 8),
    zero_location: str = "W",
    font_prop: fm.FontProperties|None = None,
    localization_dict: dict[str, str]|None = None,
    static_objects: dict[str, float]|None = None,
    dpi_value: int = 300
) -> None:
    '''
    Display longitudes of planret and static objects (if any) and save
    to a file. A sequence of such frames may be converted to a video.
    '''
    n_planets: int = len(_planet_names)
    orbits_r: list[float] = [0.]*(n_planets)
    orbits_r[0] = orbit_0
    i: int
    for i in range(n_planets-1):
        orbits_r[i+1] = orbits_r[i] + orbit_step
        orbit_step *= orbit_step_alpha
    
    fig: plt.Figure = plt.figure(figsize=figsize)
    ax: plt.Axes = fig.add_subplot(111, polar=True)
    setup_astrocircle(
        ax, orbits_r, zero_location, localization_dict=localization_dict
    )

    orbits_phi: np.ndarray = np.radians(orbits_phi_degrees)
    ax.scatter(
        orbits_phi, orbits_r, marker='p', color="firebrick", s=1
    )
    planet: str
    r: Float
    phi_rad: Float
    phi_deg: Float
    for i, (planet, r, phi_rad, phi_deg) in enumerate(
        zip(_planet_names, orbits_r, orbits_phi, orbits_phi_degrees)
    ):
        plot_planet(
            ax, planet, r, phi_rad, phi_deg, localization_dict, font_prop
        )

    if static_objects is not None:
        ploat_all_static_objects(ax, static_objects)

    #ax.grid(alpha=0.5, lw=0.25)
    legend: mpl.legend.Legend = ax.legend(
        title=datetime.strftime("%d/%m/%Y %H:%M"),
        handlelength=0,
        prop=font_prop,
        bbox_to_anchor=(1.05, -0.075),
        loc="lower left"
    )
    text: mpl.text.Text
    for text in legend.get_texts():
        text.set_verticalalignment("center_baseline")
    #title: str = select_display_text(
    #    f"Planet movements on the ecliptic plane", "title", localization_dict
    #)
    #ax.set_title(title, x=0.7, y=1.075, pad=1, fontweight="bold", fontsize=21)
    fig.tight_layout()
    save_filename: str = (
        f"{save_filename_base}_{datetime.strftime('%Y%m%d_%H%M')}.png"
    )
    save_path = os.path.join(save_dirname, save_filename)
    fig.savefig(save_path, dpi=dpi_value)
    fig.clear()
    plt.close(fig)
    #del fig, ax, angles, orbits_r, orbits_phi, orbits_phi_degrees
    #gc.collect()
    
def compute_static_objects_true_ecliptic_longitudes(
    ts: skyfield.timelib.Timescale,
    datetime_utc: datetime.datetime,
    static_objects_dict: dict[str, tuple[str, str]],
    static_objects_dict_keys: tuple[str, ...]
) -> dict[str, Float]|None:
    '''
    Helper function to evaluate static object true ecliptic longitudes 
    at the given date and time
    '''
    if static_objects_dict is None:
        return None
    static_object_longitudes: dict[str, Float] = dict()
    ltime: skyfield.timelib.Time = ts.from_datetime(
        datetime_utc.replace(tzinfo=datetime.timezone.utc)
    )
    static_object_name: str
    ra: str
    dec: str
    key: str
    for (static_object_name, ra, dec) in zip(
        *(static_objects_dict[key] for key in static_objects_dict_keys)
    ):
        lon: Float
        lon, _ = compute.compute_static_object_true_ecliptic_utc_lon_lat(
            float(ra), float(dec), ltime
        )
        static_object_longitudes[static_object_name] = lon
    return static_object_longitudes
    
def resave_static_objects_equatorial_longitudes(
    static_objects_dict: dict[str, tuple[str, str]],
    static_objects_dict_keys: tuple[str, ...]
) -> dict[str, Float]|None:
    '''
    Helper function to evaluate static object equatorial longitude coordinates
    '''
    if static_objects_dict is None:
        return None
    static_object_longitudes: dict[str, Float] = dict()
    static_object_name: str
    ra: str
    key: str
    for (static_object_name, ra, _) in zip(
        *(static_objects_dict[key] for key in static_objects_dict_keys)
    ):  
        static_object_longitudes[static_object_name] = (
            ra*compute._seconds_per_degree
        )
    return static_object_longitudes
    
def load_locale(
    language: str|None,
    localization_directory: str|None,
    localization_filename_base: str = _astrocircle_localization_filename_base
) -> dict[str, str]:
    '''
    Helper function to load the locale dictionary
    '''
    if language is None or localization_directory is None:
        return dict() # empty dict
    localization_path: str = os.path.join(
        localization_directory,
        f"{localization_filename_base}_{language}.csv"
    )
    localization_dict: dict[str, str] = localization.load_locale_dict(
        localization_path
    )
    return localization_dict
    
def load_static_objects_from_csv(
    config_directory: str,
    static_objects_filename: str,
    delimiter: str = ','
) -> tuple[tuple[str, ...], dict[str, list[str]]]:
    '''
    Load names and equatorial coordinates of static objects
    listed in the csv file. Returns separate keys (name, ra, dec)
    and corresponding dictionary
    '''
    static_objects_dict_keys: tuple[str, ...]
    static_objects_dict: dict[str, tuple[str, str]] = dict()
    static_objects_path: str = os.path.join(
        config_directory, static_objects_filename
    )
    fd: io.TextIOWrapper
    with open(static_objects_path, "r") as fd:
        line: str
        for line in fd:
            line = line.strip()
            if not line:
                continue
            key: str
            val: str
            if not static_objects_dict:
                static_objects_dict_keys = tuple(line.split(delimiter))
                for key in static_objects_dict_keys:
                    static_objects_dict[key] = []
                continue
            i: int
            for i, val in enumerate(line.split(delimiter)):
                key = static_objects_dict_keys[i]            
                static_objects_dict[key].append(val)
    return static_objects_dict_keys, static_objects_dict
    
def astrocircle_main_loop(
    dt_start: datetime.datetime,
    dt_end: datetime.datetime,
    save_dirname: str,
    ephemeris_directory: str,
    font_path: str, # to draw planet symbols
    locale_lang: str|None = None,
    localization_directory: str|None = None,
    use_true_ecliptic: bool = True,
    ephemeris_filename: str = _ephemeris_filename,
    static_objects_directory: str|None = None,
    static_objects_filename: str = _astrocircle_static_objects_filename
) -> None:
    '''
    Main loop for creating series of the plots
    '''
    os.makedirs(save_dirname,  exist_ok=True)
    ephemeris: skyfield.jpllib.SpiceKernel = compute.load_ephemeris(
        ephemeris_directory, ephemeris_filename
    )

    ts: skyfield.timelib.Timescale = skyfield.api.load.timescale()
    localization_dict: dict[str, str] = load_locale(
        locale_lang, localization_directory
    )
    
    plot_static_objects: bool = static_objects_directory is not None
    static_objects_dict_keys: tuple[str, ...]|None = None
    static_objects_dict: dict[str, list[str]]|None = None
    static_object_longitudes: dict[str, Float]|None = None
    if plot_static_objects:
        static_objects_dict_keys, static_objects_dict = (
            load_static_objects_from_csv(
                static_objects_directory,
                static_objects_filename
            )
        )
        if not use_true_ecliptic: # time independent coordinates
            static_object_longitudes: dict[str, Float]|None = (
                resave_static_objects_equatorial_longitudes(
                    static_objects_dict, static_objects_dict_keys
                )
            )
    
    font_prop: fm.FontProperties = fm.FontProperties(fname=font_path)
    cdt: dt.datetime = dt_start
    while cdt < dt_end:
        print(f"Processing {cdt.strftime('%d/%m/%Y %H:%M')}", end="\r")
        tmp: list[Float] = [0.]*len(_planet_names)
        i: int
        planet: str
        for i, planet in enumerate(_planet_names):
            ephem_planet_name: str = planet
            if ephem_planet_name not in ephemeris:
                ephem_planet_name = f"{planet} barycenter"
            lon, lat = compute.compute_object_position(
                ts,
                ephemeris["earth"],
                ephemeris[ephem_planet_name],
                cdt - tz_shift,
                use_true_ecliptic
            )
            tmp[i] = lon
        orbits_phi_degrees: np.ndarray = np.array(tmp)
        if use_true_ecliptic:
            static_object_longitudes: dict[str, Float]|None = (
                compute_static_objects_true_ecliptic_longitudes(
                    ts, cdt-tz_shift, static_objects_dict,
                    static_objects_dict_keys
                )
            )

        plot_astrocircle(
            orbits_phi_degrees,
            cdt,
            save_dirname,
            font_prop=font_prop,
            localization_dict=localization_dict,
            static_objects=static_object_longitudes
        )
        del static_object_longitudes
        gc.collect()
        
        cdt += delta_t
    print(f"Saved to {save_dirname}")
    
if __name__ == "__main__":
    mpl.use("Agg") # memory leak fix
    args: AstrocircleCLIArgs = parse_cli_args()
    
    dt_start: datetime.datetime = datetime.datetime.strptime(
        args.start_date, "%d/%m/%Y"
    )
    dt_end: datetime.datetime = datetime.datetime.strptime(
        args.end_date, "%d/%m/%Y"
    )
    tz_shift: datetime.timedelta = datetime.timedelta(hours=args.tz_shift)
    delta_t: datetime.timedelta = datetime.timedelta(minutes=args.dT_minutes)
    coordinate_system: str = args.coordinate_system
    language: str = args.language
    use_true_ecliptic: bool = coordinate_system == "true_ecliptic"
    
    font_path: str = os.path.join(
        _root_directory,
        _config_directory,
        _font_sub_directory,
        _astrocircle_font_filename
    )
    save_dirname: str = os.path.join(
        _root_directory,
        _output_directory,
        _astrocircle_save_sub_directory
    )
    ephemeris_directory: str = os.path.join(
        _root_directory,
        _ephemeris_directory
    )
    config_directory: str = os.path.join(
        _root_directory,
        _config_directory
    )
    localization_directory: str = os.path.join(
        _root_directory,
        _config_directory,
        _localization_sub_directory
    )
    
    astrocircle_main_loop(
        dt_start,
        dt_end,
        save_dirname,
        ephemeris_directory,
        font_path=font_path,
        locale_lang=language,
        localization_directory=localization_directory,
        use_true_ecliptic=use_true_ecliptic,
        static_objects_directory=config_directory
    )
    
    
    
    
    
    
    
    
    
    
    
    
