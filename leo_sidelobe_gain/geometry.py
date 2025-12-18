"""Coordinate transformations and vector geometry utilities."""

import numpy as np


# WGS84 ellipsoid parameters
WGS84_A = 6378137.0  # Semi-major axis in meters
WGS84_F = 1 / 298.257223563  # Flattening
WGS84_B = WGS84_A * (1 - WGS84_F)  # Semi-minor axis
WGS84_E2 = 2 * WGS84_F - WGS84_F**2  # First eccentricity squared


def geodetic_to_ecef(lat_deg: float, lon_deg: float, alt_m: float) -> np.ndarray:
    """Convert geodetic coordinates to ECEF Cartesian coordinates.

    Uses WGS84 ellipsoid parameters.

    Args:
        lat_deg: Latitude in degrees
        lon_deg: Longitude in degrees
        alt_m: Altitude above ellipsoid in meters

    Returns:
        numpy array of shape (3,) with ECEF coordinates [x, y, z] in meters
    """
    lat_rad = np.deg2rad(lat_deg)
    lon_rad = np.deg2rad(lon_deg)

    # Prime vertical radius of curvature
    N = WGS84_A / np.sqrt(1 - WGS84_E2 * np.sin(lat_rad)**2)

    x = (N + alt_m) * np.cos(lat_rad) * np.cos(lon_rad)
    y = (N + alt_m) * np.cos(lat_rad) * np.sin(lon_rad)
    z = (N * (1 - WGS84_E2) + alt_m) * np.sin(lat_rad)

    return np.array([x, y, z])


def geodetic_to_ecef_array(
    lats_deg: np.ndarray, lons_deg: np.ndarray, alts_m: np.ndarray | float = 0.0
) -> np.ndarray:
    """Convert arrays of geodetic coordinates to ECEF.

    Vectorized version for efficiency with large grids.

    Args:
        lats_deg: Latitudes in degrees, shape (...,)
        lons_deg: Longitudes in degrees, shape (...,)
        alts_m: Altitudes in meters, scalar or shape (...,)

    Returns:
        numpy array of shape (..., 3) with ECEF coordinates in meters
    """
    lats_rad = np.deg2rad(lats_deg)
    lons_rad = np.deg2rad(lons_deg)

    # Prime vertical radius of curvature
    N = WGS84_A / np.sqrt(1 - WGS84_E2 * np.sin(lats_rad)**2)

    x = (N + alts_m) * np.cos(lats_rad) * np.cos(lons_rad)
    y = (N + alts_m) * np.cos(lats_rad) * np.sin(lons_rad)
    z = (N * (1 - WGS84_E2) + alts_m) * np.sin(lats_rad)

    return np.stack([x, y, z], axis=-1)


def normalize_vector(v: np.ndarray, axis: int = -1) -> np.ndarray:
    """Normalize vector(s) to unit length.

    Args:
        v: Vector or array of vectors
        axis: Axis along which to normalize

    Returns:
        Unit vector(s) with same shape as input
    """
    norm = np.linalg.norm(v, axis=axis, keepdims=True)
    # Avoid division by zero
    norm = np.where(norm == 0, 1, norm)
    return v / norm


def compute_nadir_vector(r_ecef_m: np.ndarray) -> np.ndarray:
    """Compute nadir unit vector(s) from satellite position(s).

    Nadir points from satellite toward Earth center.

    Args:
        r_ecef_m: Satellite ECEF position(s), shape (..., 3)

    Returns:
        Nadir unit vector(s), shape (..., 3)
    """
    return -normalize_vector(r_ecef_m, axis=-1)


def compute_local_tangent_basis(r_ecef_m: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute local tangent plane basis vectors at satellite position.

    Returns East-North-Up basis vectors in ECEF frame.

    Args:
        r_ecef_m: Satellite ECEF position, shape (3,) or (N, 3)

    Returns:
        Tuple of (east, north, up) unit vectors, each shape matching input
    """
    # Up is -nadir
    up = -compute_nadir_vector(r_ecef_m)

    # East is perpendicular to up and z-axis
    z_axis = np.array([0.0, 0.0, 1.0])

    # Handle both single vector and array of vectors
    if r_ecef_m.ndim == 1:
        east = np.cross(z_axis, up)
        east = normalize_vector(east)
        north = np.cross(up, east)
    else:
        # Broadcasting for arrays
        east = np.cross(z_axis, up)
        east = normalize_vector(east, axis=-1)
        north = np.cross(up, east)

    return east, north, up


def compute_look_vector(sat_ecef_m: np.ndarray, ground_ecef_m: np.ndarray) -> np.ndarray:
    """Compute unit look vector from satellite to ground point.

    Args:
        sat_ecef_m: Satellite ECEF position, shape (3,) or (N, 3)
        ground_ecef_m: Ground point ECEF position, shape (3,) or (M, 3) or (N, M, 3)

    Returns:
        Unit look vector(s) pointing from satellite to ground, appropriate shape
    """
    los = ground_ecef_m - sat_ecef_m
    return normalize_vector(los, axis=-1)


def compute_off_axis_angle(boresight_u: np.ndarray, los_u: np.ndarray) -> np.ndarray:
    """Compute off-axis angle between boresight and line-of-sight vectors.

    Args:
        boresight_u: Boresight unit vector(s), shape (..., 3)
        los_u: Line-of-sight unit vector(s), shape (..., 3)

    Returns:
        Off-axis angle(s) in radians, shape (...)
    """
    # Dot product, clamped to valid range for arccos
    dot_product = np.sum(boresight_u * los_u, axis=-1)
    dot_product = np.clip(dot_product, -1.0, 1.0)
    return np.arccos(dot_product)


def compute_azimuth_vector(
    r_ecef_m: np.ndarray, target_ecef_m: np.ndarray, tangent_plane: bool = True
) -> np.ndarray:
    """Compute azimuth direction vector from satellite toward target.

    For fixed-offnadir mode, this direction is held constant over time.

    Args:
        r_ecef_m: Satellite ECEF position, shape (3,)
        target_ecef_m: Target station ECEF position, shape (3,)
        tangent_plane: If True, project to local tangent plane; else just normalize

    Returns:
        Azimuth unit vector in ECEF frame, shape (3,)
    """
    # Direction toward target
    to_target = target_ecef_m - r_ecef_m

    if tangent_plane:
        # Project to local tangent plane (remove component along nadir)
        nadir_u = compute_nadir_vector(r_ecef_m)
        # Remove component along nadir
        tangent_component = to_target - np.dot(to_target, nadir_u) * nadir_u
        return normalize_vector(tangent_component)
    else:
        return normalize_vector(to_target)


def compute_elevation_angles(
    sat_ecef_m: np.ndarray, ground_ecef_m: np.ndarray
) -> np.ndarray:
    """Compute elevation angles from ground points to satellite.

    Elevation is the angle above the local horizontal plane at each ground point.

    Args:
        sat_ecef_m: Satellite ECEF position, shape (3,)
        ground_ecef_m: Ground point(s) ECEF position, shape (..., 3)

    Returns:
        Elevation angle(s) in degrees, shape (...)
    """
    # Compute look vector from ground to satellite
    look_vec = sat_ecef_m - ground_ecef_m  # Shape: (..., 3)

    # Normalize look vector
    look_u = normalize_vector(look_vec, axis=-1)  # Shape: (..., 3)

    # Compute local "up" direction at each ground point
    # Up is radial outward from Earth center
    up_u = normalize_vector(ground_ecef_m, axis=-1)  # Shape: (..., 3)

    # Elevation = arcsin(dot(look, up))
    # Equivalently: elevation = 90° - zenith_angle
    dot_product = np.sum(look_u * up_u, axis=-1)  # Shape: (...)
    dot_product = np.clip(dot_product, -1.0, 1.0)

    # Convert to degrees
    elevation_deg = np.rad2deg(np.arcsin(dot_product))

    return elevation_deg
