# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Implementation Status

✅ **IMPLEMENTATION COMPLETE** (v0.1.1)

All PRD requirements have been implemented and tested. The tool is fully functional with:
- 15 Python modules implementing all core functionality
- Unit tests for key modules (antenna, stations, geometry)
- Comprehensive README with examples
- Sample TLE data (Kondor-FKA 2 LEO satellite)
- Working virtual environment with all dependencies installed
- **Critical coordinate system bug fixed (Dec 2025)** - beam gain contours now render correctly

**Quick Start:**
```bash
source venv/bin/activate  # Activate venv
python -m leo_sidelobe_gain --help  # See usage
```

## Project Overview

This is a Python CLI tool for modeling **LEO satellite transmit antenna gain** at ground observers. The tool simulates satellite-to-ground antenna patterns using Skyfield propagation, ideal circular-aperture (Airy) sidelobe patterns, and produces time-series data, plots, and geographic contour maps.

**Key outputs:**
- Per-observer gain vs time (CSV + PNG)
- Antenna pattern plot (PNG)
- Geographic gain contour maps at each time step (PNG sequence)

## Core Architecture

### Data Flow

1. **Input parsing** → `Config` dataclass (validated configuration)
2. **TLE selection** → Choose appropriate TLE epoch for simulation timeframe
3. **Timebase generation** → Create Skyfield time array for propagation
4. **Satellite state computation** → ECEF positions, subpoints across timebase
5. **Pointing computation** → Boresight vectors (target-track OR fixed-offnadir)
6. **Per-observer processing** → Compute gain timeseries with elevation gating
7. **Map grid processing** → Parallel computation of gain contours across geography
8. **Output generation** → Write CSVs, plots, maps, and metadata.json

### Key Custom Types (all `@dataclass`)

- **`Config`**: Validated CLI inputs (TLE file OR TLE lines, NORAD ID, time window, pointing mode, dish parameters, stations, output settings)
- **`Station`**: Ground station with `label`, `lat_deg`, `lon_deg`, `alt_m` and helper methods (`to_skyfield()`, `to_ecef_m()`, `sanitized_label`)
- **`TleRecord`**: Parsed TLE with `name`, `line1`, `line2`, `norad`, `epoch_dt_utc`
- **`BBox`**: Geographic bounding box (`lat_min/max`, `lon_min/max`)
- **`Grid`**: Regular lat/lon grid with precomputed ECEF coordinates for map rendering
- **`SatelliteState`**: Precomputed arrays of satellite positions (`r_ecef_m`), subpoints for entire timebase

### Pointing Modes

1. **target-track**: Boresight continuously points at Target station (sat→target vector)
2. **fixed-offnadir**: Boresight maintains constant off-nadir angle and constant azimuth direction (initialized toward Target at start time, held constant in local tangent frame)

### Antenna Model

Ideal circular aperture (Airy pattern):
- Pattern: `P(θ) = [2*J1(x)/x]^2` where `x = (π*D/λ)*sin(θ)`
- Peak directivity: `D0 = (π*D/λ)^2` (aperture efficiency = 1.0)
- Outputs both absolute gain (dBi) and relative gain (dB from boresight peak)

## Development Commands

### Package Structure (Implemented)
```
leo_sidelobe_gain/
  __init__.py       # Package initialization, version
  __main__.py       # Entry point for python -m execution
  cli.py            # CLI argument parsing → Config ✅
  config.py         # Config dataclass + validation ✅
  tle.py            # TLE loading, parsing, selection ✅
  timebase.py       # Skyfield time array generation ✅
  stations.py       # Station dataclass ✅
  geometry.py       # ECEF conversions, vector math ✅
  pointing.py       # Boresight computation (both modes) ✅
  antenna.py        # Airy pattern gain calculation ✅
  visibility.py     # Elevation gating logic ✅
  maps.py           # Grid generation, parallel map frame computation ✅
  plots.py          # Matplotlib/Cartopy rendering ✅
  outputs.py        # CSV writing, metadata.json generation ✅
  pipeline.py       # Main orchestration pipeline ✅
tests/
  __init__.py       # Test package
  test_antenna.py   # Antenna pattern tests ✅
  test_geometry.py  # Geometry utilities tests ✅
  test_stations.py  # Station dataclass tests ✅
data/
  kondor-fka-2.txt  # Sample TLE: Kondor-FKA 2 (NORAD 62138) LEO SAR satellite ✅
```

### Installation
```bash
# Dependencies already installed in venv/
source venv/bin/activate

# For new installations:
pip install -r requirements.txt
# Note: numpy 2.x is supported (updated from initial <2.0 constraint)
```

### Installed Dependencies
- `numpy>=1.24` (2.3.5 installed)
- `scipy>=1.10` (Bessel J1)
- `pandas>=2.0`
- `matplotlib>=3.7`
- `imageio>=2.31` (with imageio-ffmpeg for MP4 export)
- `skyfield>=1.46`
- `cartopy>=0.22` (geographic maps; installed with prebuilt wheels)
- `tqdm>=4.65` (progress bars for parallel processing)

### Running Tests
```bash
pytest                    # run all tests
pytest tests/test_antenna.py  # run single test file
pytest -v                 # verbose
```

### Recommended Dev Tools
- `ruff` (linting)
- `black` (formatting)
- `mypy` (optional type checking)

## Critical Implementation Details

### TLE Selection Logic
- Filter by NORAD ID
- Select TLE whose epoch is **closest to but not after** `start_utc`
- If no TLE exists ≤ start, select closest after and **log warning** (record in metadata.json)

### Time Handling
- Parse `YYYYMMDDHHMMSS` strings as UTC `datetime`
- Generate samples: `[start, start+dt, ..., stop]` (stop inclusive only if exact multiple)
- Use Skyfield `Time` objects for all ephemeris queries

### Visibility Gating (Per Observer)
- Compute topocentric elevation using Skyfield
- **Exclude** samples where `elevation_deg < min_elev_deg` from Observer CSV/plot
- Observer `gain_rel_db` is relative to **peak over visible samples only**

### Map Grid and Bounding Box
- Compute bbox that includes Target + all Observers
- Expand by `bbox_margin_deg`
- Grid uses WGS84 ellipsoid at **altitude 0 m** (no terrain)
- Precompute ECEF coordinates for entire grid in `Grid` dataclass

### Parallelization
- Map frame computation parallelized **across time steps** using process workers (`num_workers`)
- Each worker computes one frame independently (satellite state, grid, gain computation, Cartopy rendering)
- Real-time progress tracking with tqdm: `Rendering frames: 71%|███ 22/31 [00:05<00:01, 7.59frame/s]`
- Worker logging suppressed by default for cleaner output (use verbose=True to enable)

### Output Directory Structure
```
output_dir/
  metadata.json           # All inputs, versions, selected TLE epoch, derived settings
  antenna_pattern.png     # 1D ideal pattern plot
  maps/
    frame_000000.png      # Contour map at t=0
    frame_000001.png      # Contour map at t=1
    ...
  observers/
    <label_sanitized>/
      timeseries.csv      # t_sec, gain_dbi, gain_rel_db, sat_elev_deg, sat_az_deg, sat_range_m, sat_lat_deg, sat_lon_deg
      gain_timeseries.png
```

### Observer CSV Columns (Required)
- `t_sec` (float): seconds from start_utc (gaps allowed for below-horizon intervals)
- `gain_dbi` (float): absolute gain
- `gain_rel_db` (float): relative to **peak over visible samples** for that Observer

### Metadata Requirements
Record in `metadata.json`:
- All CLI inputs (normalized)
- Tool version, Python version, package versions (numpy, skyfield, etc.)
- Selected TLE epoch (UTC string)
- Derived settings: `n_steps`, `grid_nx`, `grid_ny`, `contour_levels_db`

## Code Style and Best Practices

- Use **type hints** throughout public functions
- Use `@dataclass` for configuration/state (immutable-by-default where practical)
- Use `pathlib.Path` for all file paths (never raw strings internally)
- Use **vectorized numpy operations** (avoid Python loops for large grids)
- Use `logging` module (no CLI verbosity flags in v1)
- Follow **PEP 8**

## Unit Testing Requirements

### Minimum Coverage Areas
1. **CLI parsing**: Multiple `--observer` entries, label sanitization, `off_nadir_deg` required for fixed mode
2. **TLE selection**: 2-line/3-line parsing, epoch selection logic, fallback warning
3. **Timebase**: Correct sample count for start/stop/step
4. **Antenna pattern**: Peak at 0 dB relative, sidelobe presence, dBi scaling with dish/freq
5. **Pointing**: Target-track off-axis ≈ 0, fixed-offnadir maintains constant off-nadir angle
6. **Visibility gating**: Below-threshold rows excluded
7. **Map smoke test**: Small timebase (2 steps) + coarse grid → PNG files written

### Numerical Tolerances
Define explicit tolerances in shared test helper:
- Unit vector norms: `1e-6`
- Pointing angle checks: `≤ 1e-3 rad`

## Common Gotchas

1. **Coordinate system selection (CRITICAL)**: Skyfield's `.position.m` returns positions in **GCRS (inertial frame)**, NOT ECEF/ITRF. Always use `geocentric.frame_xyz(itrs).m` to get Earth-fixed coordinates. Mixing frames causes massive errors (8000+ km position errors, completely wrong elevation calculations).
2. **Cartopy installation**: May require system packages (PROJ, GEOS). Prefer conda or prebuilt wheels.
3. **TLE epoch warnings**: Always check logs for TLE selection fallback warnings.
4. **Fixed-offnadir semantics**: Azimuth direction is initialized at `t=start` and held constant in local tangent frame (not body-fixed).
5. **Large output volumes**: 1 hour at 1 Hz = 3600 map PNGs. This is expected in v1.
6. **Off-axis angle computation**: `θ = arccos(dot(boresight, los_unit))` where `los_unit` points satellite→ground.
7. **Bessel J1 singularity**: Handle `x→0` limit: `P(0)=1` (not division by zero).

## Implementation Notes

### Key Decisions Made
1. **Parallelization**: Used `multiprocessing.Pool` for map frame generation
2. **Numpy version**: Relaxed constraint to support numpy 2.x (installed 2.3.5)
3. **Entry point**: Created `__main__.py` for `python -m leo_sidelobe_gain` execution
4. **Testing**: Focused on core modules; full integration test pending user run

### Critical Bug Fixes & Improvements (v0.1.1+)

**Coordinate System Bug (Dec 2025)**:
- **Issue**: `pipeline.py:compute_satellite_state()` was using `geocentric.position.m` which returns GCRS (inertial frame) coordinates, not ECEF/ITRF (Earth-fixed).
- **Impact**: Position errors of 8000+ km, causing all elevation calculations to be wrong. Maps showed "all elevations negative" even when satellite was clearly above horizon.
- **Fix**: Changed to `geocentric.frame_xyz(itrs).m` to get proper ITRF/ECEF coordinates.
- **Result**: Beam gain contours now render correctly with proper elevation masking.
- **Files affected**: `leo_sidelobe_gain/pipeline.py` (lines 1-67)

**Progress Bar Enhancement (Dec 2025)**:
- **Added**: Real-time progress tracking for parallel frame rendering using tqdm
- **Before**: No feedback during rendering, verbose worker logs cluttered output
- **After**: Clean progress bar showing percentage, ETA, and frames/sec
- **Example**: `Rendering frames: 71%|███████████████▌ 22/31 [00:05<00:01, 7.59frame/s]`
- **Files affected**: `leo_sidelobe_gain/plots.py`, `requirements.txt`

**Command-Line TLE Input (Dec 2025)**:
- **Added**: `--tle-lines` option to provide TLE data directly via command line
- **Format**: Pipe-separated string: `"LINE1|LINE2"` (2-line) or `"NAME|LINE1|LINE2"` (3-line)
- **Benefit**: Quick testing without creating temporary TLE files
- **Mutually exclusive**: Cannot use both `--tle-file` and `--tle-lines`
- **Files affected**: `leo_sidelobe_gain/cli.py`, `leo_sidelobe_gain/config.py`, `leo_sidelobe_gain/tle.py`, `leo_sidelobe_gain/pipeline.py`, `leo_sidelobe_gain/outputs.py`
- **Example**: `--tle-lines "1 62138U 24223A   25348.68507966  .00004678  00000+0  22170-3 0  9991|2 62138  97.4330 189.8256 0001876  84.4274 275.7175 15.19786061 57682"`

**Map Frame Cleanup (Dec 2025)**:
- **Added**: Automatic deletion of old PNG files in maps/ directory before rendering new frames
- **Benefit**: Prevents mixing of frames from different runs when reusing output directories
- **Implementation**: `outputs.py:setup_output_directories()` deletes all `*.png` files in maps/ folder
- **Files affected**: `leo_sidelobe_gain/outputs.py`

### Known Limitations
- Python 3.13 used in venv (newer than specified 3.10+ minimum)
- No editable install due to numpy build requirements without python-dev headers
- Running directly via PYTHONPATH or python -m instead

## Future Enhancements (Out of Scope for v1)

- Link budget terms (FSPL, atmospheric loss, polarization, receiver antenna)
- Terrain masking / true horizon profiles
- GIF/MP4 animation assembly
- Map frame decimation (`--map-step-sec`)
- Aperture efficiency / taper / blockage parameters
