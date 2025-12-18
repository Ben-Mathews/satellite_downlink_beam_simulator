#!/usr/bin/env python3
"""Analyze the geometry for the test case."""

import numpy as np
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from leo_sidelobe_gain.geometry import geodetic_to_ecef, compute_elevation_angles, normalize_vector
from leo_sidelobe_gain.antenna import antenna_gain

# Satellite position at t=30s (from CSV)
sat_lat, sat_lon, sat_alt_m = 37.70, 40.98, 600000  # 600 km altitude
sat_ecef = geodetic_to_ecef(sat_lat, sat_lon, sat_alt_m)

# Target (Moscow) for boresight calculation
target_lat, target_lon = 55.75, 37.62
target_ecef = geodetic_to_ecef(target_lat, target_lon, 0)

# Boresight vector (satellite -> target)
boresight_vec = target_ecef - sat_ecef
boresight_u = normalize_vector(boresight_vec)

# Antenna parameters
dish_diameter_m = 1.0
freq_hz = 9.6e9

print("=" * 70)
print(f"Satellite: {sat_lat:.2f}°N, {sat_lon:.2f}°E, {sat_alt_m/1000:.0f} km")
print(f"Target (Moscow): {target_lat:.2f}°N, {target_lon:.2f}°E")
print("=" * 70)

# Test points on the map
test_points = [
    ("Map South Edge", 50.75, 28.0),
    ("Map Center", 57.5, 28.0),
    ("Map North Edge", 65.0, 28.0),
    ("Moscow", 55.75, 37.62),
]

print(f"\n{'Location':<20} {'Elevation':<12} {'Off-Axis':<12} {'Gain (dB)':<12}")
print("-" * 70)

for name, lat, lon in test_points:
    # Ground point
    ground_ecef = geodetic_to_ecef(lat, lon, 0)

    # Elevation angle
    elev_deg = compute_elevation_angles(sat_ecef, ground_ecef)

    # Off-axis angle
    los_vec = ground_ecef - sat_ecef
    los_u = normalize_vector(los_vec)
    dot_prod = np.clip(np.dot(boresight_u, los_u), -1, 1)
    off_axis_rad = np.arccos(dot_prod)
    off_axis_deg = np.rad2deg(off_axis_rad)

    # Gain
    _, gain_rel_db = antenna_gain(off_axis_rad, dish_diameter_m, freq_hz)

    status = "✓" if elev_deg >= 0 else "✗"
    print(f"{name:<20} {elev_deg:>6.2f}° {status:<4} {off_axis_deg:>6.2f}°      {gain_rel_db:>7.2f}")

print("\n" + "=" * 70)
print(f"Contour levels: -40 to 0 dB in 3 dB steps")
print(f"Conclusion: Points with gain < -40 dB will not show contours!")
print("=" * 70)
