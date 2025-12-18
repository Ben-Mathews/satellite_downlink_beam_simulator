"""Antenna pattern calculations for ideal circular aperture."""

import numpy as np
from scipy.special import j1  # Bessel function of the first kind, order 1


# Speed of light in m/s
C_LIGHT = 299792458.0


def antenna_gain(
    off_axis_rad: np.ndarray | float, dish_diameter_m: float, freq_hz: float
) -> tuple[np.ndarray, np.ndarray]:
    """Compute antenna gain for ideal circular aperture (Airy pattern).

    Uses Bessel J1 function to model sidelobe pattern.
    Pattern: P(θ) = [2*J1(x)/x]^2, where x = (π*D/λ)*sin(θ)
    Peak directivity: D0 = (π*D/λ)^2 (aperture efficiency = 1.0)

    Args:
        off_axis_rad: Off-axis angle(s) in radians, scalar or array
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz

    Returns:
        Tuple of (gain_dbi, gain_rel_db):
            - gain_dbi: Absolute gain in dBi (includes peak directivity)
            - gain_rel_db: Relative gain in dB (0 dB at boresight)
    """
    # Convert to array if scalar
    off_axis_rad = np.atleast_1d(np.asarray(off_axis_rad))

    # Wavelength
    wavelength = C_LIGHT / freq_hz

    # Peak directivity (ideal circular aperture, efficiency = 1.0)
    D0 = (np.pi * dish_diameter_m / wavelength) ** 2

    # Pattern parameter: x = (π*D/λ) * sin(θ)
    x = (np.pi * dish_diameter_m / wavelength) * np.sin(off_axis_rad)

    # Power pattern: P(θ) = [2*J1(x)/x]^2
    # Handle x→0 limit: lim(x→0) 2*J1(x)/x = 1
    with np.errstate(divide='ignore', invalid='ignore'):
        pattern = np.where(
            np.abs(x) < 1e-10,
            1.0,  # x ≈ 0 limit
            (2 * j1(x) / x) ** 2
        )

    # Absolute gain in dBi
    gain_dbi = 10 * np.log10(D0 * pattern)

    # Relative gain in dB (0 dB at θ=0)
    gain_rel_db = 10 * np.log10(pattern)

    # Return scalars if input was scalar
    if off_axis_rad.size == 1:
        return float(gain_dbi[0]), float(gain_rel_db[0])

    return gain_dbi, gain_rel_db


def compute_peak_gain_dbi(dish_diameter_m: float, freq_hz: float) -> float:
    """Compute peak gain for ideal circular aperture.

    Args:
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz

    Returns:
        Peak gain in dBi
    """
    wavelength = C_LIGHT / freq_hz
    D0 = (np.pi * dish_diameter_m / wavelength) ** 2
    return 10 * np.log10(D0)


def compute_3db_beamwidth_deg(dish_diameter_m: float, freq_hz: float) -> float:
    """Compute approximate 3-dB beamwidth for circular aperture.

    Uses approximation: θ_3dB ≈ 1.02 * λ/D (in radians)

    Args:
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz

    Returns:
        3-dB beamwidth in degrees
    """
    wavelength = C_LIGHT / freq_hz
    beamwidth_rad = 1.02 * wavelength / dish_diameter_m
    return np.rad2deg(beamwidth_rad)
