import sys
import datetime

import skyfield.api
import skyfield.jpllib
import skyfield.timelib
import skyfield.framelib
import numpy as np

import coord

from common_types import (
    Float,
    CoordPair,
    QueryInterval
)
CoordTriplet = tuple[Float, Float, Float]


_seconds_per_degree: int = 60*60
_min_declination: float = -90.
_max_declination: float = 90.
_max_degree: int = 360
_max_hour: int = 24
_degrees_per_hour: int = 15

#_seconds_per_hour: int = 60*60
#_star_day: int = _seconds_per_hour*24 # 86164.090530833 #seconds
#_amplitude_declination_angle: float = 23.44 # 23.45 ?? # axial tilt
#_degrees_per_radian: float = np.pi / 180.
#_mean_solar_year: float = 365.24
#_earth_eccentricity: float = 0.0167

def load_ephemeris(
    ephemeris_directory: str,
    ephemeris_filename: str
) -> skyfield.jpllib.SpiceKernel:
    '''
    Load ephemeris from a specified directory using Skyfield API
    '''
    load: skyfield.api.Loader = skyfield.api.Loader(ephemeris_directory)
    return load(ephemeris_filename)
    
def compute_object_position(
    ts: skyfield.timelib.Timescale,
    earth: skyfield.vectorlib.VectorSum,
    obj: skyfield.jpllib.ChebyshevPosition, # planet, sun
    datetime_utc: datetime.datetime,
    use_true_ecliptic: bool = True
) -> CoordPair:
    '''
    Compute either equatorial or true ecliptic (both geocentric, ignoring
    light-travel and relativistic corrections) object coordinates
    for a given date and time (UTC)
    '''
    ltime: skyfield.timelib.Time = ts.from_datetime(
        datetime_utc.replace(tzinfo=datetime.timezone.utc)
    )
    # astrometric: ?
    #astrometric = earth.at(ltime).observe(obj) # apparent!
    astrometric: skyfield.positionlib.Astrometric = (
        obj.at(ltime) - earth.at(ltime)
    )
    if use_true_ecliptic:
        lon: skyfield.units.Angle
        lat: skyfield.units.Angle
        lat, lon, _ = astrometric.frame_latlon(
            skyfield.framelib.ecliptic_frame
        )
        return lon.degrees, lat.degrees
    ra: skyfield.units.Angle
    dec: skyfield.units.Angle
    ra, dec, _ = astrometric.radec()
    return ra.hours, dec.degrees

def compute_sun_position(
    ts: skyfield.timelib.Timescale,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    datetime_utc: datetime.datetime,
    use_true_ecliptic: bool = True
) -> CoordPair:
    '''
    Compute either equatorial or true ecliptic (both geocentric, ignoring
    light-travel and relativistic corrections) Sun coordinates
    for a given date and time (UTC)
    '''
    return compute_object_position(
        ts, earth, sun, datetime_utc, use_true_ecliptic
    )
    #ltime: skyfield.timelib.Time = ts.from_datetime(
    #    datetime_utc.replace(tzinfo=datetime.timezone.utc)
    #)
    # type ?

    #astrometric: skyfield.positionlib.Astrometric = (
    #    sun.at(ltime) - earth.at(ltime)
    #)
    #if use_true_ecliptic:
    #    lon: skyfield.units.Angle
    #    lat: skyfield.units.Angle
    #    lat, lon, _ = astrometric.frame_latlon(
    #        skyfield.framelib.ecliptic_frame
    #    )
    #    return lon.degrees, lat.degrees
    #ra: skyfield.units.Angle
    #dec: skyfield.units.Angle
    #ra, dec, _ = astrometric.radec()
    #return ra.hours, dec.degrees
   

def compute_edge_sun_positions(
    ts: skyfield.timelib.Timescale,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    start_datetime: datetime.datetime,
    end_datetime: datetime.datetime,
    use_true_ecliptic: bool = True
) -> tuple[CoordPair, CoordPair]:
    '''
    Compute a pair of Sun positions for given dates.
    Used for establishing borderlines for a given day.
    '''
    sun1: CoordPair = compute_sun_position(
        ts, earth, sun, start_datetime, use_true_ecliptic
    )
    sun2: CoordPair = compute_sun_position(
        ts, earth, sun, end_datetime, use_true_ecliptic
    )
    return sun1, sun2

def wrap_degrees_180(v: Float) -> Float:
    '''
    Map degree to [-180, 180) interval
    '''
    half_T: int = _max_degree // 2
    return (v + half_T) % _max_degree - half_T
    
def wrap_degrees_90(v: Float) -> Float:
    '''
    Map degree to [-90, 90] interval (latitude).
    '''
    if abs(v) <= _max_degree/4.:
        return v
    w: Float = np.radians(v)
    w = np.sin(w)
    w = np.arcsin(w)
    return np.degrees(w)
    
def compute_sun_true_ecliptic_utc_lon_lat(
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    ltime: skyfield.timelib.Time
) -> CoordPair:
    '''
    Compute true ecliptic (geocentric, ignoring
    light-travel and relativistic corrections) Sun coordinates
    for a given ltime
    '''
    sun_astrometric: skyfield.positionlib.Astrometric = (
        sun.at(ltime) - earth.at(ltime)
    )
    sun_lon: skyfield.units.Angle
    sun_lat: skyfield.units.Angle
    sun_lat, sun_lon, _ = sun_astrometric.frame_latlon(
        skyfield.framelib.ecliptic_frame
    )
    return sun_lon.degrees, sun_lat.degrees 

def spherical_to_cartesian(
    lon_degrees: Float, lat_degrees: Float
) -> CoordTriplet:
    '''
    Geometric transformation from spherical coorinates (r = 1)
    to unit Cartesian vector.
    
    x = cos(lat) cos(lon)
    y = cos(lat) sin(lon)
    z = sin(lat)
    '''
    lon_rad: Float = np.radians(lon_degrees)
    lat_rad: Float = np.radians(lat_degrees)
    
    sin_lon: Float = np.sin(lon_rad)
    cos_lon: Float = np.cos(lon_rad)
    sin_lat: Float = np.sin(lat_rad)
    cos_lat: Float = np.cos(lat_rad)
    
    x: Float = cos_lat * cos_lon
    y: Float = cos_lat * sin_lon
    z: Float = sin_lat
    
    return x, y, z

def object_as_pure_geometric_instance(
    ra_hours: Float,
    dec_degrees: Float,
    t: skyfield.timelib.Time
) -> skyfield.positionlib.Geometric:
    '''
    Create a Skyfield instance representing a static object.
    (ra_h, dec) -> (x, y, z) -> Skyfield Geometric
    '''
    xyz: CoordTriplet = spherical_to_cartesian(
        ra_hours * _degrees_per_hour, dec_degrees
    )
    return skyfield.positionlib.Geometric(xyz, t=t)
    
def compute_static_object_true_ecliptic_utc_lon_lat(
    ra_hours: Float,
    dec_degrees: Float,
    ltime: skyfield.timelib.Time
) -> CoordPair:
    '''
    Compute true ecliptic (geocentric, ignoring light-travel and
    relativistic corrections) coordinates for a static object.
    '''
    obj_astrometric: skyfield.positionlib.Geometric = (
        object_as_pure_geometric_instance(ra_hours, dec_degrees, ltime)
    )
    obj_lon: skyfield.units.Angle
    obj_lat: skyfield.units.Angle
    obj_lat, obj_lon, _ = obj_astrometric.frame_latlon(
        skyfield.framelib.ecliptic_frame    
    )
    return obj_lon.degrees, obj_lat.degrees
    
def angular_difference(angle1_degrees: Float, angle2_degrees: Float) -> Float:
    '''
    Compute difference between angles with periodic condition.
    
    d phi = angle1 - angle2
    rho = arctg( tg( dphi) )
    '''
    angle1_radians: Float = np.radians(angle1_degrees)
    angle2_radians: Float = np.radians(angle2_degrees)
    difference_radians: Float = angle1_radians - angle2_radians
    angular_difference_radians: Float = np.arctan2(
        np.sin(difference_radians), np.cos(difference_radians)
    )
    #np.arcsin(
    #    np.sin(angle1_radians - angle2_radians)
    #)
    return np.degrees(angular_difference_radians)
    
    
def compute_sun_statobj_conjun_t_true_ecliptic(
    ts: skyfield.timelib.Timescale,
    t_start_utc: datetime.datetime,
    t_end_utc: datetime.datetime,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    obj_radec: CoordPair,
    eps: float = 1e-7
) -> datetime.datetime|None:
    '''
    Compute time of true ecliptic conjunction between Sun and static object
    via binary search (bisection method).
    '''
    ltime_s: skyfield.timelib.Time = ts.from_datetime(
        t_start_utc.replace(tzinfo=datetime.timezone.utc)
    )
    ltime_t: skyfield.timelib.Time = ts.from_datetime(
        t_end_utc.replace(tzinfo=datetime.timezone.utc)
    )
    sun_lon_s: Float
    sun_lon_s, _ = compute_sun_true_ecliptic_utc_lon_lat(earth, sun, ltime_s)
    obj_lon_s: Float
    obj_lon_s, _ = compute_static_object_true_ecliptic_utc_lon_lat(
        obj_radec[0], obj_radec[1], ltime_s
    )
    ad_s: Float = angular_difference(sun_lon_s, obj_lon_s)
    sun_lon_t: Float
    sun_lon_t, _ = compute_sun_true_ecliptic_utc_lon_lat(earth, sun, ltime_t)
    obj_lon_t: Float
    obj_lon_t, _ = compute_static_object_true_ecliptic_utc_lon_lat(
        obj_radec[0], obj_radec[1], ltime_t
    )
    ad_t: Float = angular_difference(sun_lon_t, obj_lon_t)
    if ad_s*ad_t > 0:
        return None
    #while ltime_s < ltime_t:
    while (ltime_s < ltime_t) and (abs(ltime_s - ltime_t) >= eps*1e-2):
        midpoint_tdb: Float = 0.5*(ltime_s.tdb + ltime_t.tdb)
        ltime_m: skyfield.timelib.Time = ts.tdb_jd(midpoint_tdb)
        sun_lon_m: Float
        sun_lon_m, _ = compute_sun_true_ecliptic_utc_lon_lat(
            earth, sun, ltime_m
        )
        obj_lon_m: Float
        obj_lon_m, _ = compute_static_object_true_ecliptic_utc_lon_lat(
            obj_radec[0], obj_radec[1], ltime_m
        )
        ad_m: Float = angular_difference(sun_lon_m, obj_lon_m)
        if abs(ad_m) < eps:
            return ltime_m.utc_datetime()
        if ad_s*ad_m > 0:
            sun_lon_s = sun_lon_m
            obj_lon_s = obj_lon_m
            ltime_s = ltime_m
        else:
            sun_lon_t = sun_lon_m
            obj_lon_t = obj_lon_m
            ltime_t = ltime_m
    return None
    
def select_query_intervals_from_equatorial(
    ts: skyfield.timelib.Timescale,
    t_start_utc: datetime.datetime,
    t_end_utc: datetime.datetime,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    vphi: Float
    #check_results: bool = True      
) -> tuple[QueryInterval, QueryInterval]:
    '''
    Compute border equatorial coordinates of Sun for further Simbad query.
    '''
    ra1: Float
    dec1: Float
    ra2: Float
    dec2: Float
    (ra1, dec1), (ra2, dec2) = compute_edge_sun_positions(
        ts, earth, sun, t_start_utc, t_end_utc, use_true_ecliptic=False
    )
    c: Float
    d: Float
    c, d = dec1, dec2
    if c > d:
        c, d = d, c
    ra_interest: QueryInterval = (ra1, ra2)
    dec_interest: QueryInterval = (
        wrap_degrees_90(c - vphi), wrap_degrees_90(d + vphi)
    )
    return ra_interest, dec_interest
    

def convert_true_ecliptic_lon_lat_to_icrs_ra_dec(
    ltime: skyfield.timelib.Time,
    lon_degrees: Float,
    lat_degrees: Float,
    rotation_matrix: np.ndarray|None = None
) -> CoordPair:
    '''
    Convert true ecliptic coordinates to equatorial (ICRS frame).
    (lat, lon) -> (x, y, z) -> {rotate} -> (ra, dec)
    '''
    if rotation_matrix is None:
        rotation_matrix = skyfield.framelib.ecliptic_frame.rotation_at(ltime)
    xyz: CoordTriplet = spherical_to_cartesian(lon_degrees, lat_degrees)
    i_xyz: np.ndarray = rotation_matrix.T @ xyz
    ra_rad: Float = np.arctan2(i_xyz[1], i_xyz[0])
    dec_rad: Float = np.arcsin(i_xyz[2] / np.linalg.norm(i_xyz))
    return (
        (np.degrees(ra_rad) % _max_degree) / _degrees_per_hour,
        np.degrees(dec_rad)
    )
    
    
def select_min_max_ra(ra_coords: list[Float]) -> QueryInterval:
    '''
    Correstion accounting for equinox jump (24 -> 0). Moves the mean
    of point cloud to the 180 degrees, computes min and max, then moves
    them back.
    '''
    ra_coords_rad: np.ndarray = np.radians(
        np.array(ra_coords)*_degrees_per_hour
    )
    mean_cos_ra: np.Float = np.mean(np.cos(ra_coords_rad))
    mean_sin_ra: np.Float = np.mean(np.sin(ra_coords_rad))
    mean_ra_rad: np.Float = np.arctan2(mean_sin_ra, mean_cos_ra)
    shifted_ra_rad: np.ndarray = ra_coords_rad - mean_ra_rad + np.pi
    shifted_ra_rad %= 2*np.pi
    shifted_ra_rad -= np.pi
    min_max_ra_rad: np.ndarray = np.array(
        (shifted_ra_rad.min(), shifted_ra_rad.max())
    )
    min_max_ra_rad += mean_ra_rad
    min_max_ra_rad %= 2*np.pi
    min_max_ra_hours: np.ndarray = (
        np.degrees(min_max_ra_rad) / _degrees_per_hour
    )
    min_max_ra_hours %= _max_hour
    
    return tuple(min_max_ra_hours)

    
def select_query_intervals_from_ecliptic(
    ts: skyfield.timelib.Timescale,
    t_start_utc: datetime.datetime,
    t_end_utc: datetime.datetime,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    vphi: Float,
    n_time_points: int = 1000,
    n_latitude_points: int = 500
    #check_results: bool = True      
) -> tuple[QueryInterval, QueryInterval]:
    '''
    Computes (ra, dec) search interval from the conditions on true ecliptic
    coordinates.
    1. Computes true ecliptic vorderpoints
    2. Sample points among the border lines
    3. Converts the point cloud to the equatorial coordinates
    4. Estimates min/max values from the resulting cloud
    '''
    ltime_s: skyfield.timelib.Time = ts.from_datetime(
        t_start_utc.replace(tzinfo=datetime.timezone.utc)
    )
    ltime_t: skyfield.timelib.Time = ts.from_datetime(
        t_end_utc.replace(tzinfo=datetime.timezone.utc)
    )
    ra_coords: list[Float] = []
    dec_coords: list[Float] = []
    ltime: skyfield.timelib.Time
    tdb_time: Float
    sun_lon: Float
    sun_lat: Float    
    ra: Float
    dec: Float
    for tdb_time in np.linspace(ltime_s.tdb, ltime_t.tdb, n_time_points):
        ltime = ts.tdb_jd(tdb_time)
        sun_lon, sun_lat = compute_sun_true_ecliptic_utc_lon_lat(
            earth, sun, ltime
        )
        phi: Float
        for phi in (vphi, -vphi):
            ra, dec = convert_true_ecliptic_lon_lat_to_icrs_ra_dec(
                ltime, sun_lon, sun_lat - phi
            )
            ra_coords.append(ra)
            dec_coords.append(dec)
    for ltime in (ltime_s, ltime_t):
        sun_lon, sun_lat = compute_sun_true_ecliptic_utc_lon_lat(
            earth, sun, ltime
        )
        rotation_matrix: np.ndarray = (
            skyfield.framelib.ecliptic_frame.rotation_at(ltime)
        )
        clat: Float
        for clat in np.linspace(sun_lat-vphi, sun_lat+vphi, n_latitude_points):
            ra, dec = convert_true_ecliptic_lon_lat_to_icrs_ra_dec(
                ltime, sun_lon, clat, rotation_matrix
            )
            ra_coords.append(ra)
            dec_coords.append(dec)         
    ra_interest: QueryInterval = select_min_max_ra(ra_coords)
    dec_interest: QueryInterval = min(dec_coords), max(dec_coords)
    #if check_results:
    #    assert_estimated_equatorial_corners(
    #        ra_interest, dec_interest,
    #        (left, right), (bottom, upper)
    #    )
    return ra_interest, dec_interest
    
    
def select_query_intervals(
    ts: skyfield.timelib.Timescale,
    t_start_utc: datetime.datetime,
    t_end_utc: datetime.datetime,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    vphi: Float,
    coordinate_system: str
) -> tuple[QueryInterval, QueryInterval]:
    '''
    Interface function to compute equatorial query intervals
    '''
    ras: QueryInterval
    decs: QueryInterval
    if coordinate_system == "true_ecliptic":
        ras, decs = select_query_intervals_from_ecliptic(
            ts, t_start_utc, t_end_utc, earth, sun, vphi
        )
    elif coordinate_system == "equatorial":
        ras, decs = select_query_intervals_from_equatorial(
            ts, t_start_utc, t_end_utc, earth, sun, vphi
        )
    else:
        raise ValueError
    return ras, decs
    
def compute_sun_statobj_conjun_t_equatorial(
    ts: skyfield.timelib.Timescale,
    t_start_utc: datetime.datetime,
    t_end_utc: datetime.datetime,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    obj_radec: CoordPair,
    eps: float = 1e-7
) -> datetime.datetime|None:
    '''
    Compute time of equatorial conjunction between Sun and static object
    via binary search (bisection method).
    '''
    obj_ra: Float
    obj_ra, _ = obj_radec

    ltime_s: skyfield.timelib.Time = ts.from_datetime(
        t_start_utc.replace(tzinfo=datetime.timezone.utc)
    )
    ltime_t: skyfield.timelib.Time = ts.from_datetime(
        t_end_utc.replace(tzinfo=datetime.timezone.utc)
    )
    sun_ra_s: Float
    sun_ra_s, _ = compute_sun_position(
        ts, earth, sun, t_start_utc, use_true_ecliptic=False
    )
    ad_s: Float = angular_difference(sun_ra_s, obj_ra)
    sun_ra_t: Float
    sun_ra_t, _ = compute_sun_position(
        ts, earth, sun, t_end_utc, use_true_ecliptic=False
    )
    ad_t: Float = angular_difference(sun_ra_t, obj_ra)
    if ad_s*ad_t > 0:
        return None
    #while ltime_s < ltime_t:
    while (ltime_s < ltime_t) and (abs(ltime_s - ltime_t) >= eps*1e-2):
        midpoint_tdb: Float = 0.5*(ltime_s.tdb + ltime_t.tdb)
        ltime_m: skyfield.timelib.Time = ts.tdb_jd(midpoint_tdb)
        sun_ra_m: Float
        sun_ra_m, _ = compute_sun_position(
            ts, earth, sun, ltime_m.utc_datetime(), use_true_ecliptic=False
        )
        ad_m: Float = angular_difference(sun_ra_m, obj_ra)
        if abs(ad_m) < eps:
            return ltime_m.utc_datetime()
        if ad_s*ad_m > 0:
            sun_ra_s = sun_ra_m
            ltime_s = ltime_m
        else:
            sun_ra_t = sun_ra_m
            ltime_t = ltime_m
    return None
    
def compute_sun_statobj_conjunction_time(
    ts: skyfield.timelib.Timescale,
    t_start_utc: datetime.datetime,
    t_end_utc: datetime.datetime,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    obj_radec: CoordPair,
    coordinate_system: str,
    eps: float = 1e-7
) -> datetime.datetime|None:
    '''
    Selector function to compute conjunction time between Sun and static object
    '''
    t: datetime.datetime|None
    if coordinate_system == "true_ecliptic":
        t = compute_sun_statobj_conjun_t_true_ecliptic(
            ts, t_start_utc, t_end_utc, earth, sun, obj_radec, eps
        )
    elif coordinate_system == "equatorial":
        t = compute_sun_statobj_conjun_t_equatorial(
            ts, t_start_utc, t_end_utc, earth, sun, obj_radec, eps
        )
    else:
        raise ValueError
    return t
    
def compute_kepler_position(
    ts: skyfield.timelib.Timescale,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    mpc_orbital_elements,
    datetime_utc: datetime.datetime,
    use_true_ecliptic: bool = True
) -> CoordPair:
    '''
    Compute either true ecliptic or equatorial position of the moving object
    on the given date and time (UTC)
    '''
    ltime: skyfield.timelib.Time = ts.from_datetime(
        datetime_utc.replace(tzinfo=datetime.timezone.utc)
    )
    mpc_obj_sun_barycenter: skyfield.keplerlib.KeplerOrbit = mpc.mpcorb_orbit(
        mpc_orbital_elements, ts, GM_SUN
    )
    # mpc.obj : ?
    mpc_obj: skyfield.positionlib.Barycentric = sun + mpc_obj_sun_barycenter
    # astrometric: ?
    astrometric: skyfield.positionlib.Astrometric = (
        earth.at(ltime) - mpc_obj.at(ltime)
    )
    if use_true_ecliptic:
        lon: skyfield.units.Angle
        lat: skyfield.units.Angle
        lat, lon, _ = astrometric.frame_latlon(
            skyfield.framelib.ecliptic_frame
        )
        return lon.degrees, lat.degrees
    ra: skyfield.units.Angle
    dec: skyfield.units.Angle
    ra, dec, _ = astrometric.radec()
    return ra.hours, dec.degrees
    
def compute_edge_kepler_positions(
    ts: skyfield.timelib.Timescale,
    earth: skyfield.vectorlib.VectorSum,
    sun: skyfield.jpllib.ChebyshevPosition,
    mpc_orbital_elements,
    start_datetime: datetime.datetime,
    end_datetime: datetime.datetime,
    use_true_ecliptic: bool = True
) -> tuple[CoordPair, CoordPair]:
    '''
    Compute border positions for a moving Kepler object
    '''
    pass
    #kep1: CoordPair = compute_sun_position(
    #    ts, earth, sun, mpc_orbital_elements, start_datetime, use_true_ecliptic
    #)
    #kep2: CoordPair = compute_sun_position(
    #    ts, earth, sun, mpc_orbital_elements, end_datetime, use_true_ecliptic
    #)
    #return kep1, kep2
    
    
    
    
    
    
    
    
    
    
