"""Visibility gating and observer look angle computations."""

import numpy as np
import pandas as pd
from skyfield.api import EarthSatellite, Time

from leo_sidelobe_gain.stations import Station
from leo_sidelobe_gain.antenna import antenna_gain
from leo_sidelobe_gain.geometry import compute_look_vector, compute_off_axis_angle


def compute_observer_look_angles(
    sat: EarthSatellite, observer: Station, t_sf: Time
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute look angles from observer to satellite.

    Uses Skyfield topocentric geometry.

    Args:
        sat: Skyfield EarthSatellite object
        observer: Observer station
        t_sf: Skyfield Time array, shape (N,)

    Returns:
        Tuple of (elev_deg, az_deg, range_m):
            - elev_deg: Elevation angle in degrees, shape (N,)
            - az_deg: Azimuth angle in degrees, shape (N,)
            - range_m: Slant range in meters, shape (N,)
    """
    # Get observer's Skyfield position
    observer_sf = observer.to_skyfield()

    # Compute topocentric position
    difference = sat - observer_sf
    topocentric = difference.at(t_sf)

    # Get alt, az, distance
    alt, az, distance = topocentric.altaz()

    # Convert to numpy arrays
    elev_deg = alt.degrees
    az_deg = az.degrees
    range_m = distance.m

    return elev_deg, az_deg, range_m


def compute_satellite_subpoints(sat: EarthSatellite, t_sf: Time) -> tuple[np.ndarray, np.ndarray]:
    """Compute satellite subsatellite points.

    Args:
        sat: Skyfield EarthSatellite object
        t_sf: Skyfield Time array, shape (N,)

    Returns:
        Tuple of (lat_deg, lon_deg):
            - lat_deg: Latitude array, shape (N,)
            - lon_deg: Longitude array, shape (N,)
    """
    geocentric = sat.at(t_sf)
    subpoint = geocentric.subpoint()

    lat_deg = subpoint.latitude.degrees
    lon_deg = subpoint.longitude.degrees

    return lat_deg, lon_deg


def compute_observer_timeseries(
    t_sec: np.ndarray,
    r_ecef_m: np.ndarray,
    boresight_u: np.ndarray,
    observer: Station,
    sat: EarthSatellite,
    t_sf: Time,
    dish_diameter_m: float,
    freq_hz: float,
    min_elev_deg: float,
    subpoint_lat_deg: np.ndarray,
    subpoint_lon_deg: np.ndarray,
) -> pd.DataFrame:
    """Compute gain timeseries for an observer with elevation gating.

    Args:
        t_sec: Time in seconds from start, shape (N,)
        r_ecef_m: Satellite ECEF positions, shape (N, 3)
        boresight_u: Boresight unit vectors, shape (N, 3)
        observer: Observer station
        sat: Skyfield satellite object
        t_sf: Skyfield time array
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz
        min_elev_deg: Minimum elevation for visibility
        subpoint_lat_deg: Satellite subpoint latitudes, shape (N,)
        subpoint_lon_deg: Satellite subpoint longitudes, shape (N,)

    Returns:
        DataFrame with columns: t_sec, gain_dbi, gain_rel_db, sat_elev_deg,
        sat_az_deg, sat_range_m, sat_lat_deg, sat_lon_deg, visible.
        ALL time steps are included.
        gain_rel_db is relative to peak over visible samples only.
    """
    # Compute look angles for all time steps
    elev_deg, az_deg, range_m = compute_observer_look_angles(sat, observer, t_sf)

    # Compute visibility mask
    visible_mask = elev_deg >= min_elev_deg

    # Compute observer ECEF position
    observer_ecef = observer.to_ecef_m()

    # Compute look vectors from satellite to observer (all samples)
    los_u = compute_look_vector(r_ecef_m, observer_ecef)

    # Compute off-axis angles (all samples)
    off_axis_rad = compute_off_axis_angle(boresight_u, los_u)

    # Compute gains (all samples)
    gain_dbi, _ = antenna_gain(off_axis_rad, dish_diameter_m, freq_hz)

    # Compute relative gain (0 dB at peak over visible samples only)
    if np.any(visible_mask):
        peak_gain_dbi = np.max(gain_dbi[visible_mask])
    else:
        # No visible samples - use global peak
        peak_gain_dbi = np.max(gain_dbi)

    gain_rel_db = gain_dbi - peak_gain_dbi

    # Build DataFrame with all time steps
    df = pd.DataFrame({
        "t_sec": t_sec,
        "gain_dbi": gain_dbi,
        "gain_rel_db": gain_rel_db,
        "sat_elev_deg": elev_deg,
        "sat_az_deg": az_deg,
        "sat_range_m": range_m,
        "sat_lat_deg": subpoint_lat_deg,
        "sat_lon_deg": subpoint_lon_deg,
        "visible": visible_mask,
    })

    return df
