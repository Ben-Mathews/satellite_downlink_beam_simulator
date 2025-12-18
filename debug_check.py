#!/usr/bin/env python3
"""Debug script to check elevation and gain data."""

import json
import numpy as np
from pathlib import Path

# Load metadata
meta_path = Path("output/final_test2/metadata.json")
with open(meta_path) as f:
    meta = json.load(f)

print("=== Metadata Check ===")
print(f"Grid shape: {meta['derived']['grid_ny']} x {meta['derived']['grid_nx']}")
print(f"Satellite at t=0: lat={meta['inputs']['target']['lat_deg']}, lon={meta['inputs']['target']['lon_deg']}")
print(f"Target (Moscow): lat={meta['inputs']['target']['lat_deg']}, lon={meta['inputs']['target']['lon_deg']}")
print(f"Min elevation: {meta['inputs']['min_elev_deg']}°")
print()

# Check CSV
csv_path = Path("output/final_test2/target_timeseries.csv")
print("=== Target Timeseries ===")
with open(csv_path) as f:
    lines = f.readlines()
    print(lines[0].strip())  # Header
    for line in lines[1:]:
        print(line.strip())
print()

# Try to import and compute elevation for a test point
try:
    import sys
    sys.path.insert(0, str(Path(__file__).parent))

    from leo_sidelobe_gain.geometry import compute_elevation_angles, geodetic_to_ecef

    # Satellite position from CSV (approximate from metadata)
    sat_lat, sat_lon = 35.82, 41.48
    sat_alt_m = 600000  # 600 km
    sat_ecef = geodetic_to_ecef(sat_lat, sat_lon, sat_alt_m)

    # Test points
    test_points = [
        ("Moscow", 55.75, 37.62),
        ("Stockholm", 59.33, 18.07),
        ("Helsinki", 60.17, 24.94),
        ("Map center", 57.5, 27.5),
        ("Map south", 50.75, 27.5),
        ("Map north", 65.0, 27.5),
    ]

    print("=== Elevation Checks ===")
    for name, lat, lon in test_points:
        ground_ecef = geodetic_to_ecef(lat, lon, 0.0)
        elev_deg = compute_elevation_angles(sat_ecef, ground_ecef)
        print(f"{name:15} ({lat:5.2f}°N, {lon:5.2f}°E): elevation = {elev_deg:6.2f}°")

except ImportError as e:
    print(f"Cannot import modules: {e}")
    print("Skipping elevation checks")
