"""Map grid generation and parallel frame computation."""

import numpy as np
import multiprocessing as mp
from pathlib import Path
from typing import Callable

from leo_sidelobe_gain.stations import Station
from leo_sidelobe_gain.config import BBox, Grid
from leo_sidelobe_gain.geometry import (
    geodetic_to_ecef_array,
    compute_look_vector,
    compute_off_axis_angle,
    compute_elevation_angles,
)
from leo_sidelobe_gain.antenna import antenna_gain


def build_bbox(target: Station, observers: list[Station], margin_deg: float) -> BBox:
    """Build bounding box enclosing target and all observers with margin.

    Args:
        target: Target station
        observers: List of observer stations
        margin_deg: Margin to add around bounding box

    Returns:
        BBox object
    """
    all_stations = [target] + observers

    lats = [s.lat_deg for s in all_stations]
    lons = [s.lon_deg for s in all_stations]

    bbox = BBox(
        lat_min=min(lats) - margin_deg,
        lat_max=max(lats) + margin_deg,
        lon_min=min(lons) - margin_deg,
        lon_max=max(lons) + margin_deg,
    )

    return bbox.clamp()


def build_grid(bbox: BBox, grid_res_deg: float) -> Grid:
    """Build regular lat/lon grid with precomputed ECEF coordinates.

    Args:
        bbox: Geographic bounding box
        grid_res_deg: Grid resolution in degrees

    Returns:
        Grid object with lat/lon arrays and ECEF coordinates
    """
    # Generate 1D latitude and longitude arrays
    lats_deg = np.arange(bbox.lat_min, bbox.lat_max + grid_res_deg / 2, grid_res_deg)
    lons_deg = np.arange(bbox.lon_min, bbox.lon_max + grid_res_deg / 2, grid_res_deg)

    # Create 2D meshgrid
    lon_grid, lat_grid = np.meshgrid(lons_deg, lats_deg)

    # Convert to ECEF (altitude = 0)
    ecef_m = geodetic_to_ecef_array(lat_grid, lon_grid, alts_m=0.0)

    return Grid(lats_deg=lats_deg, lons_deg=lons_deg, ecef_m=ecef_m)


def compute_map_frame(
    t_idx: int,
    r_ecef_m: np.ndarray,
    boresight_u: np.ndarray,
    grid: Grid,
    dish_diameter_m: float,
    freq_hz: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute gain and elevation fields for a single time step.

    Args:
        t_idx: Time index
        r_ecef_m: Satellite ECEF positions for all time, shape (N, 3)
        boresight_u: Boresight unit vectors for all time, shape (N, 3)
        grid: Grid object
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz

    Returns:
        Tuple of (gain_rel_db, elevation_deg):
            - gain_rel_db: Relative gain in dB for grid, shape (Ny, Nx)
            - elevation_deg: Elevation angles in degrees for grid, shape (Ny, Nx)
    """
    # Get satellite state at this time
    sat_pos = r_ecef_m[t_idx]  # Shape: (3,)
    boresight = boresight_u[t_idx]  # Shape: (3,)

    # Compute look vectors from satellite to all grid points
    # grid.ecef_m shape: (Ny, Nx, 3)
    # We need to broadcast satellite position
    los_vectors = grid.ecef_m - sat_pos  # Shape: (Ny, Nx, 3)

    # Normalize to unit vectors
    los_norms = np.linalg.norm(los_vectors, axis=-1, keepdims=True)  # Shape: (Ny, Nx, 1)
    los_u = los_vectors / np.where(los_norms == 0, 1, los_norms)  # Shape: (Ny, Nx, 3)

    # Compute off-axis angles
    # Dot product between boresight and LOS vectors
    dot_products = np.sum(boresight * los_u, axis=-1)  # Shape: (Ny, Nx)
    dot_products = np.clip(dot_products, -1.0, 1.0)
    off_axis_rad = np.arccos(dot_products)  # Shape: (Ny, Nx)

    # Compute gain (we only need relative gain for maps)
    _, gain_rel_db = antenna_gain(off_axis_rad, dish_diameter_m, freq_hz)

    # Compute elevation angles from each grid point to satellite
    elevation_deg = compute_elevation_angles(sat_pos, grid.ecef_m)  # Shape: (Ny, Nx)

    return gain_rel_db, elevation_deg


def _worker_compute_frame(args):
    """Worker function for parallel frame computation.

    This function is called in separate processes.
    """
    t_idx, r_ecef_m, boresight_u, grid, dish_diameter_m, freq_hz = args
    gain_rel_db, elevation_deg = compute_map_frame(
        t_idx, r_ecef_m, boresight_u, grid, dish_diameter_m, freq_hz
    )
    return t_idx, gain_rel_db, elevation_deg


def compute_all_map_frames_parallel(
    r_ecef_m: np.ndarray,
    boresight_u: np.ndarray,
    grid: Grid,
    dish_diameter_m: float,
    freq_hz: float,
    num_workers: int,
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Compute gain and elevation maps for all time steps in parallel.

    Args:
        r_ecef_m: Satellite ECEF positions, shape (N, 3)
        boresight_u: Boresight unit vectors, shape (N, 3)
        grid: Grid object
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz
        num_workers: Number of parallel workers

    Returns:
        Tuple of (gain_maps, elevation_maps):
            - gain_maps: List of gain arrays (relative dB), one per time step
            - elevation_maps: List of elevation arrays (degrees), one per time step
    """
    n_steps = r_ecef_m.shape[0]

    # Prepare arguments for each worker
    tasks = [
        (i, r_ecef_m, boresight_u, grid, dish_diameter_m, freq_hz)
        for i in range(n_steps)
    ]

    # Run in parallel
    with mp.Pool(processes=num_workers) as pool:
        results = pool.map(_worker_compute_frame, tasks)

    # Sort by time index and extract gains and elevations
    results.sort(key=lambda x: x[0])
    gain_maps = [gain for _, gain, _ in results]
    elevation_maps = [elev for _, _, elev in results]

    return gain_maps, elevation_maps
