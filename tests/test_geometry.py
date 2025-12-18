"""Tests for geometry utilities."""

import numpy as np
from leo_sidelobe_gain.geometry import geodetic_to_ecef, normalize_vector, compute_nadir_vector


def test_geodetic_to_ecef():
    """Test geodetic to ECEF conversion."""
    # Test equator at prime meridian
    ecef = geodetic_to_ecef(0.0, 0.0, 0.0)
    assert ecef.shape == (3,)
    # Should be approximately WGS84 semi-major axis
    assert abs(ecef[0] - 6378137.0) < 1.0  # Within 1m
    assert abs(ecef[1]) < 1.0
    assert abs(ecef[2]) < 1.0


def test_normalize_vector():
    """Test vector normalization."""
    v = np.array([3.0, 4.0, 0.0])
    v_norm = normalize_vector(v)
    assert abs(np.linalg.norm(v_norm) - 1.0) < 1e-10


def test_compute_nadir_vector():
    """Test nadir vector computation."""
    # Test with position at equator
    r = geodetic_to_ecef(0.0, 0.0, 400000.0)  # 400 km altitude
    nadir = compute_nadir_vector(r)

    # Nadir should point toward Earth center
    # Should be opposite direction of position vector
    assert np.dot(nadir, r) < 0  # Pointing opposite direction
    assert abs(np.linalg.norm(nadir) - 1.0) < 1e-10  # Unit vector
