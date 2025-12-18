"""Antenna pointing computation for both modes."""

import numpy as np
from leo_sidelobe_gain.geometry import (
    compute_nadir_vector,
    compute_azimuth_vector,
    normalize_vector,
)


def compute_boresight_target_track(
    r_ecef_m: np.ndarray, target_ecef_m: np.ndarray
) -> np.ndarray:
    """Compute boresight for target-track pointing mode.

    Boresight continuously points from satellite toward target station.

    Args:
        r_ecef_m: Satellite ECEF position(s), shape (3,) or (N, 3)
        target_ecef_m: Target station ECEF position, shape (3,)

    Returns:
        Boresight unit vector(s), shape matching r_ecef_m
    """
    # Vector from satellite to target
    to_target = target_ecef_m - r_ecef_m
    return normalize_vector(to_target, axis=-1)


def compute_boresight_fixed_offnadir(
    r_ecef_m: np.ndarray,
    target_ecef_m: np.ndarray,
    off_nadir_deg: float,
) -> np.ndarray:
    """Compute boresight for fixed off-nadir pointing mode.

    Boresight maintains constant off-nadir angle and constant azimuth direction.
    Azimuth direction is initialized toward target at the first time step and
    held constant in the local tangent frame.

    Args:
        r_ecef_m: Satellite ECEF position(s), shape (N, 3)
        target_ecef_m: Target station ECEF position, shape (3,)
        off_nadir_deg: Off-nadir angle in degrees (0 = nadir, 90 = horizon)

    Returns:
        Boresight unit vector(s), shape (N, 3)
    """
    off_nadir_rad = np.deg2rad(off_nadir_deg)

    # Get nadir vectors for all time steps
    nadir_u = compute_nadir_vector(r_ecef_m)  # Shape: (N, 3)

    # Compute initial azimuth direction (at t=0)
    r_init = r_ecef_m[0]  # Shape: (3,)
    azimuth_init = compute_azimuth_vector(r_init, target_ecef_m, tangent_plane=True)  # Shape: (3,)

    # For each time step, compute boresight as:
    # boresight = cos(off_nadir) * nadir + sin(off_nadir) * tangent_dir
    # where tangent_dir is the azimuth direction projected to local tangent plane

    # At each time step, project initial azimuth to local tangent plane
    # Remove component along nadir to ensure it stays in tangent plane
    # tangent_component = azimuth_init - dot(azimuth_init, nadir) * nadir
    dot_products = np.sum(azimuth_init * nadir_u, axis=-1, keepdims=True)  # Shape: (N, 1)
    tangent_component = azimuth_init - dot_products * nadir_u  # Shape: (N, 3)
    tangent_dir_u = normalize_vector(tangent_component, axis=-1)  # Shape: (N, 3)

    # Compute boresight
    boresight = np.cos(off_nadir_rad) * nadir_u + np.sin(off_nadir_rad) * tangent_dir_u

    return normalize_vector(boresight, axis=-1)


def compute_boresight(
    mode: str,
    r_ecef_m: np.ndarray,
    target_ecef_m: np.ndarray,
    off_nadir_deg: float | None = None,
) -> np.ndarray:
    """Compute antenna boresight for specified pointing mode.

    Args:
        mode: 'target-track' or 'fixed-offnadir'
        r_ecef_m: Satellite ECEF position(s), shape (N, 3)
        target_ecef_m: Target station ECEF position, shape (3,)
        off_nadir_deg: Off-nadir angle (required for fixed-offnadir mode)

    Returns:
        Boresight unit vector(s), shape (N, 3)

    Raises:
        ValueError: If mode is invalid or required parameters are missing
    """
    if mode == "target-track":
        return compute_boresight_target_track(r_ecef_m, target_ecef_m)
    elif mode == "fixed-offnadir":
        if off_nadir_deg is None:
            raise ValueError("off_nadir_deg is required for fixed-offnadir mode")
        return compute_boresight_fixed_offnadir(r_ecef_m, target_ecef_m, off_nadir_deg)
    else:
        raise ValueError(f"Invalid pointing mode: '{mode}'. Must be 'target-track' or 'fixed-offnadir'")
