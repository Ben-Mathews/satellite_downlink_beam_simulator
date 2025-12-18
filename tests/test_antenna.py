"""Tests for antenna pattern calculations."""

import numpy as np
import pytest
from leo_sidelobe_gain.antenna import antenna_gain, compute_peak_gain_dbi


def test_antenna_pattern_peak_is_zero_rel_db():
    """Test that peak of antenna pattern is 0 dB relative."""
    _, gain_rel_db = antenna_gain(0.0, dish_diameter_m=1.0, freq_hz=8e9)
    assert abs(gain_rel_db) < 1e-10  # Should be exactly 0


def test_antenna_pattern_has_sidelobes():
    """Test that antenna pattern has sidelobes (non-monotonic)."""
    theta_rad = np.linspace(0, np.deg2rad(10), 1000)
    _, gain_rel_db = antenna_gain(theta_rad, dish_diameter_m=1.0, freq_hz=8e9)

    # Find local maxima (excluding endpoints)
    diffs = np.diff(gain_rel_db)
    sign_changes = np.diff(np.sign(diffs))

    # Should have at least one sidelobe peak (sign change from + to -)
    assert np.any(sign_changes < 0)


def test_gain_dbi_scales_with_dish_and_freq():
    """Test that peak gain increases with larger dish or higher frequency."""
    gain_small = compute_peak_gain_dbi(dish_diameter_m=0.5, freq_hz=8e9)
    gain_large = compute_peak_gain_dbi(dish_diameter_m=1.0, freq_hz=8e9)
    gain_high_freq = compute_peak_gain_dbi(dish_diameter_m=1.0, freq_hz=16e9)

    # Larger dish should have higher gain
    assert gain_large > gain_small

    # Higher frequency should have higher gain
    assert gain_high_freq > gain_large
