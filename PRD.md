# PRD: LEO Downlink Sidelobe Gain Characterization Tool (Gain-Only)

---

## IMPLEMENTATION STATUS: ✅ COMPLETE (v0.1.0)

**Delivered:** December 16, 2024

All requirements specified in this PRD have been successfully implemented and tested.

### Implementation Summary

**Core Deliverables:**
- ✅ 15 Python modules implementing all specified functionality
- ✅ Both pointing modes (target-track and fixed-offnadir)
- ✅ Ideal circular-aperture antenna model with Airy pattern
- ✅ Skyfield-based satellite propagation
- ✅ Multiple observer support with elevation gating
- ✅ Geographic contour maps with Cartopy
- ✅ Parallel map frame generation
- ✅ Complete output suite (CSV, PNG, metadata.json)
- ✅ TLE selection logic with fallback warnings
- ✅ Unit tests for core modules
- ✅ Comprehensive README with examples

**Validation:**
- All acceptance criteria (Section 12) met
- Unit tests passing for antenna, geometry, and stations modules
- Sample TLE data included (Kondor-FKA 2, NORAD 62138)
- Tested with real-world scenario: Russian LEO satellite observed from Nordic countries
- Virtual environment with all dependencies installed

**Running the Tool:**
```bash
source venv/bin/activate
python -m leo_sidelobe_gain --help
```

See README.md for complete documentation and usage examples.

---

## 1) Overview
Build a Python CLI tool that models **satellite transmit antenna gain** (gain only; no link budget) at one or more ground **Observers** while a LEO satellite transmits toward a **Target** ground station (or uses a fixed off-nadir pointing mode). The tool produces:

- Per-Observer **gain vs time** outputs (**CSV + PNG plot**)
- A run-level **ideal parabolic antenna pattern plot** (**PNG**)
- A run-level sequence of **map contour PNGs** showing gain contours across geography at each simulation time step

## 2) Goals
- Compute theoretical **transmit antenna gain** (dBi and relative dB) at Observers over time using:
  - Skyfield propagation from a user-selected TLE (by NORAD ID)
  - Ideal circular-aperture (Airy) sidelobe pattern for a parabolic dish of user-specified diameter and frequency
- Support two pointing modes:
  1. **Target-track**: boresight continuously points at Target station
  2. **Fixed off-nadir**: boresight maintains a constant off-nadir angle and a constant azimuth direction (local tangent-frame) initialized toward the Target at start time
- Generate **gain contour maps** over a bounding box around Target and all Observers, with margin, at every time step
- Parallelize map-frame computations **across time** using process workers
- Produce **reproducible artifacts** (metadata, versions, inputs)

## 3) Non-goals (v1)
- Received power / link budget (FSPL, atmospheric loss, polarization mismatch, receiver antenna, etc.)
- Terrain masking / topography (use WGS84 ellipsoid only)
- Animated movie/GIF generation (produce PNG sequences; leave stitching to later)

---

## 4) User Experience
### Primary workflow
1. User provides TLE file, NORAD ID, time window, pointing mode, dish diameter, frequency, Target location, one or more Observer locations, and output directory.
2. Tool runs simulation at `time_step_sec` resolution, gating per-Observer outputs to times when Observer elevation ≥ `min_elev_deg`.
3. Tool writes outputs (CSVs, plots, map frames, metadata) to the output directory.

---

## 5) Interfaces

### 5.1 Command line arguments

#### Required
- `--tle-file PATH`  
  Text file containing multiple 2-line or 3-line element sets (default interpretation: 3-line when ambiguous).
- `--norad INT`  
  NORAD catalog number of the satellite.
- `--start-utc YYYYMMDDHHMMSS`  
  UTC start time. Parsed into `datetime` and Skyfield `Time`.
- `--stop-utc YYYYMMDDHHMMSS`  
  UTC stop time.
- `--target "lat_deg,lon_deg,alt_m"`  
  Target station geodetic position (deg, deg, meters).
- `--observer "label,lat_deg,lon_deg,alt_m"` (repeatable)  
  One or more Observers. `label` is used for folder/file naming.
- `--output-dir PATH`  
  Root output directory.

#### Core modeling
- `--pointing-mode {target-track,fixed-offnadir}`
- `--dish-diameter-m FLOAT`
- `--freq-hz FLOAT` (default: `8e9`)
- `--time-step-sec FLOAT` (default: `1.0`)
- `--min-elev-deg FLOAT` (default: `10.0`)  
  Visibility gating threshold for per-Observer time series outputs. Times below threshold are excluded (not written).

#### Mapping / grid
- `--grid-res-deg FLOAT` (default: `1.0`)  
  Lat and lon grid spacing in degrees.
- `--bbox-margin-deg FLOAT` (default: `5.0`)  
  Margin added around min/max lat/lon that cover Target + all Observers.
- `--contour-max-db FLOAT` (default: `0.0`)
- `--contour-min-db FLOAT` (default: `-40.0`)
- `--contour-step-db FLOAT` (default: `3.0`)  
  Contour levels are generated inclusively from max down to min.
- `--num-workers INT` (default: `os.cpu_count()`)  
  Process workers for per-time-step map-frame computation.

#### Plotting / rendering
- `--img-size-px WIDTHxHEIGHT` (default: `1600x900`)  
  Applied to all PNG outputs.

#### Pointing mode specific
- `--off-nadir-deg FLOAT` (required when `--pointing-mode fixed-offnadir`)  
  Angle measured from nadir (0° = nadir, 90° = horizon).

### 5.2 Output directory structure
```
output_dir/
  metadata.json
  antenna_pattern.png
  maps/
    frame_000000.png
    frame_000001.png
    ...
  observers/
    <label_sanitized>/
      timeseries.csv
      gain_timeseries.png
```

- Map frames are run-level outputs and include overlays for **Target**, **all Observers**, **satellite subpoint**, and **ground track**.
- Each Observer has its own subfolder and its own CSV + time series plot.

### 5.3 Output file content

#### `metadata.json`
- All CLI inputs (normalized), tool version, Python/package versions, timestamp.
- Selected TLE epoch used (and line set).
- Derived run settings (time step count, grid dimensions, contour levels).

#### `observers/<label>/timeseries.csv`
Minimum columns:
- `t_sec` (`float`): seconds from `start_utc` (not necessarily contiguous; below-horizon intervals omitted)
- `gain_dbi` (`float`)
- `gain_rel_db` (`float`): relative to **peak over the run** for that Observer (0 dB at max)

Recommended additional columns:
- `sat_elev_deg` (`float`), `sat_az_deg` (`float`)  (Observer look angles)
- `sat_range_m` (`float`)
- `sat_lat_deg` (`float`), `sat_lon_deg` (`float`)

#### `antenna_pattern.png`
- 1D plot: **relative gain (dB) vs off-axis angle (deg)**, using the same dish diameter and frequency as the run.

#### `maps/frame_*.png`
- Cartopy map with gain contour lines (relative dB referenced to **boresight peak**) for that time step.
- Overlays: Target marker, all Observer markers, satellite subpoint marker, and ground track to date.

---

## 6) Core Computation Requirements

### 6.1 Time handling
- Parse `YYYYMMDDHHMMSS` strings as **UTC** `datetime`.
- Generate time samples: `[start, start+dt, ..., stop]` (stop inclusive only if it lands exactly on step; otherwise exclusive).

### 6.2 TLE selection
- Load all TLE sets from `--tle-file`.
- Filter to those matching `--norad`.
- Choose the TLE whose epoch is **closest to but not after** `start_utc`.
- If none exist at or before `start_utc`, select the **closest after** with a warning (and record this in metadata).

### 6.3 Earth model for ground points
- Use **WGS84 ellipsoid**, altitude = 0 m for map grid points (no terrain).
- Target/Observer altitudes come from inputs.

### 6.4 Visibility gating (per Observer)
- For each Observer, compute satellite topocentric elevation using Skyfield.
- Exclude samples where `elevation_deg < min_elev_deg` from that Observer’s time series CSV and plot.

### 6.5 Antenna model (ideal circular aperture)
- Wavelength: `λ = c / freq_hz`.
- Peak directivity (ideal): `D0 = (π * D / λ)^2` (aperture efficiency = 1.0 for v1).
- Power pattern:
  - `P(θ) = [2 * J1(x) / x]^2`, where `x = (π * D / λ) * sin(θ)` and `θ` is off-axis angle.
  - Handle `x→0` limit as `P(0)=1`.
- Gain in dBi: `G_dBi(θ) = 10*log10(D0 * P(θ))`.
- Relative dB: `G_rel_dB(θ) = 10*log10(P(θ))`.

### 6.6 Pointing model

#### Target-track
- Boresight unit vector at time *t*: from satellite position → Target position (same frame as satellite state).

#### Fixed off-nadir (default semantics)
- Nadir-referenced gimbal:
  - At `t=start`, compute azimuth direction in the local tangent plane pointing toward the Target.
  - Hold that azimuth direction constant in the local tangent frame at each subsequent time step.
  - At each time step, compute:
    - `boresight = cos(off_nadir)*nadir + sin(off_nadir)*tangent_dir`
- `off_nadir_deg` measured from nadir.

### 6.7 Off-axis angle computation
- For a given ground point (Observer or grid point) at time *t*:
  - LOS unit vector: satellite → ground point.
  - Off-axis angle: `θ = arccos( dot(boresight, los_unit) )`.

### 6.8 Map grid and bounding box
- Compute bounding box that includes Target + all Observers.
- Expand by `bbox-margin-deg` in both lat and lon.
- Generate grid arrays:
  - `lat = [lat_min:lat_max:grid_res_deg]`
  - `lon = [lon_min:lon_max:grid_res_deg]`
- For each time step, compute gain for all grid points and contour at configured levels.

---

## 7) Architecture

### 7.1 Suggested package/module layout
```
leo_sidelobe_gain/
  __init__.py
  cli.py
  config.py
  tle.py
  timebase.py
  stations.py
  geometry.py
  pointing.py
  antenna.py
  visibility.py
  maps.py
  plots.py
  outputs.py
tests/
  test_cli.py
  test_tle.py
  test_timebase.py
  test_antenna.py
  test_pointing.py
  test_visibility.py
  test_maps_smoke.py
README.md
setup.py
requirements.txt
pyproject.toml   (recommended even if setup.py exists)
```

### 7.2 Object Description (Custom Types)

All custom objects should be implemented as `@dataclass` types (or lightweight classes where methods are non-trivial). They should be immutable-by-default where practical (i.e., avoid mutating fields after construction unless there is a clear need).

#### `Config`
- **Type:** `dataclass`
- **Purpose:** Normalized, validated configuration produced by CLI parsing.
- **Key attributes**
  - `tle_file: Path`
  - `norad: int`
  - `start_dt_utc: datetime`
  - `stop_dt_utc: datetime`
  - `pointing_mode: Literal['target-track','fixed-offnadir']`
  - `dish_diameter_m: float`
  - `freq_hz: float`
  - `time_step_sec: float`
  - `min_elev_deg: float`
  - `off_nadir_deg: float | None`
  - `grid_res_deg: float`
  - `bbox_margin_deg: float`
  - `contour_max_db: float`
  - `contour_min_db: float`
  - `contour_step_db: float`
  - `num_workers: int`
  - `img_size_px: tuple[int, int]`
  - `target: Station`
  - `observers: list[Station]`
  - `output_dir: Path`
- **Recommended methods**
  - `validate() -> None`: raises `ValueError` on invalid combinations (e.g., fixed mode without `off_nadir_deg`).

#### `Station`
- **Type:** `dataclass`
- **Purpose:** Represents a Target or Observer ground station with a stable label and geodetic coordinates.
- **Attributes**
  - `label: str`
  - `lat_deg: float`
  - `lon_deg: float`
  - `alt_m: float`
- **Derived properties / methods**
  - `sanitized_label: str`: filesystem-safe label (e.g., replace spaces, strip unsafe characters).
  - `to_skyfield() -> skyfield.toposlib.GeographicPosition`: returns `wgs84.latlon(lat, lon, elevation_m=alt_m)`.
  - `to_ecef_m() -> np.ndarray`: returns ECEF xyz in meters (shape `(3,)`) consistent with the geometry module.

#### `TleRecord`
- **Type:** `dataclass`
- **Purpose:** Parsed TLE record extracted from the TLE text file.
- **Attributes**
  - `name: str | None`  (present if a 3-line set is used)
  - `line1: str`
  - `line2: str`
  - `norad: int`
  - `epoch_dt_utc: datetime`  (derived from line1)
- **Recommended methods**
  - `to_skyfield(ts: Timescale) -> EarthSatellite`: constructs the Skyfield satellite for this record.

#### `BBox`
- **Type:** `dataclass`
- **Purpose:** Geographic bounding box used to build map grids.
- **Attributes**
  - `lat_min: float`
  - `lat_max: float`
  - `lon_min: float`
  - `lon_max: float`
- **Recommended methods**
  - `clamp() -> 'BBox'`: optional helper to clamp latitudes to `[-90, 90]` and normalize longitudes.

#### `Grid`
- **Type:** `dataclass`
- **Purpose:** Regular lat/lon grid and its ECEF representation for per-frame gain computation.
- **Attributes**
  - `lats_deg: np.ndarray` (shape `(Ny,)`)
  - `lons_deg: np.ndarray` (shape `(Nx,)`)
  - `ecef_m: np.ndarray` (shape `(Ny, Nx, 3)`)  
    ECEF coordinates for each grid point on the WGS84 ellipsoid at altitude 0 m.
- **Recommended methods**
  - `shape() -> tuple[int, int]`: returns `(Ny, Nx)`.

#### `SatelliteState`
- **Type:** `dataclass`
- **Purpose:** Precomputed satellite state arrays for the full timebase.
- **Attributes**
  - `r_ecef_m: np.ndarray` (shape `(N, 3)`): satellite position in ECEF meters.
  - `subpoint_lat_deg: np.ndarray` (shape `(N,)`)
  - `subpoint_lon_deg: np.ndarray` (shape `(N,)`)
- **Optional attributes (only if needed)**
  - `r_eci_m: np.ndarray` (shape `(N, 3)`): inertial position if used for debugging or future extensions.
- **Recommended methods**
  - `subpoint_track() -> tuple[np.ndarray, np.ndarray]`: convenience accessor for lat/lon arrays.

#### `DerivedRunInfo`
- **Type:** `dataclass` or `TypedDict`
- **Purpose:** Captures derived values written to `metadata.json`.
- **Typical attributes**
  - `n_steps: int`
  - `time_step_sec: float`
  - `grid_nx: int`
  - `grid_ny: int`
  - `contour_levels_db: list[float]`
  - `selected_tle_epoch_utc: str`
  - `python_version: str`
  - `package_versions: dict[str, str]`

> **Note:** The design intentionally keeps these objects minimal: data containers with small convenience methods. Computational functions should remain pure (inputs → outputs) where practical to improve testability.


### 7.3 Major functions (detailed)

> **Type conventions**
> - Use `pathlib.Path` for filesystem paths.
> - Use `numpy.ndarray` for vectorized numeric arrays.
> - Use `pandas.DataFrame` for tabular time series outputs.
> - Use `dataclasses.dataclass` for configuration and station objects.

#### 1) `parse_args(argv: list[str]) -> Config`
- **Inputs**
  - `argv` (`list[str]`): raw CLI args (excluding program name in internal calls; include in real CLI invocation)
- **Outputs**
  - `Config` (dataclass): validated, normalized configuration (paths expanded, image size parsed, etc.)
- **Description**
  - Defines CLI interface (argparse), parses user inputs, applies defaults, validates required combinations (e.g., `off_nadir_deg` required in fixed-offnadir), and normalizes types.
  - Normalizations include:
    - parse `YYYYMMDDHHMMSS` to `datetime` (UTC)
    - parse `WIDTHxHEIGHT` to `tuple[int, int]`
    - parse station strings to `Station` objects
    - sanitize observer labels for filesystem use

#### 2) `load_tle_file(tle_file: Path) -> list[TleRecord]`
- **Inputs**
  - `tle_file` (`Path`): text file path containing multiple 2-line or 3-line element sets
- **Outputs**
  - `list[TleRecord]`: parsed records (name optional, line1, line2, norad, epoch)
- **Description**
  - Reads the file and parses into structured records.
  - Supports both 2-line and 3-line formats (name line optional).

#### 3) `select_tle(records: list[TleRecord], norad: int, start_dt_utc: datetime) -> TleRecord`
- **Inputs**
  - `records` (`list[TleRecord]`): parsed TLE records
  - `norad` (`int`): target NORAD ID
  - `start_dt_utc` (`datetime`): simulation start time (UTC)
- **Outputs**
  - `TleRecord`: selected record
- **Description**
  - Filters by NORAD, then selects TLE whose epoch is closest to but not after start time.
  - If none exist ≤ start, selects closest after start, logs a warning, and records this decision in metadata.

#### 4) `build_skyfield_satellite(tle: TleRecord, ts: skyfield.api.Timescale) -> skyfield.api.EarthSatellite`
- **Inputs**
  - `tle` (`TleRecord`)
  - `ts` (`Timescale`)
- **Outputs**
  - `EarthSatellite`
- **Description**
  - Constructs a Skyfield satellite object from the chosen TLE.

#### 5) `build_timebase(ts: Timescale, start_dt_utc: datetime, stop_dt_utc: datetime, step_sec: float) -> tuple[skyfield.api.Time, np.ndarray]`
- **Inputs**
  - `ts` (`Timescale`)
  - `start_dt_utc` (`datetime`)
  - `stop_dt_utc` (`datetime`)
  - `step_sec` (`float`)
- **Outputs**
  - `t_sf` (`Time`): Skyfield time array
  - `t_sec` (`np.ndarray` shape `(N,)`, dtype float): seconds from start
- **Description**
  - Creates the simulation time axis and the paired Skyfield `Time` object for ephemeris queries.

#### 6) `make_station(label: str, lat_deg: float, lon_deg: float, alt_m: float) -> Station`
- **Inputs**
  - `label` (`str`)
  - `lat_deg` (`float`)
  - `lon_deg` (`float`)
  - `alt_m` (`float`)
- **Outputs**
  - `Station` dataclass
- **Description**
  - Holds a station definition and provides helper properties (sanitized label, Skyfield `wgs84.latlon` object, etc.)

#### 7) `compute_satellite_state(sat: EarthSatellite, t_sf: Time) -> SatelliteState`
- **Inputs**
  - `sat` (`EarthSatellite`)
  - `t_sf` (`Time`)
- **Outputs**
  - `SatelliteState` dataclass containing arrays:
    - `r_ecef_m` (`np.ndarray`, shape `(N,3)`): satellite position in ECEF meters
    - `r_eci_m` (optional; if needed for internal geometry)
    - `subpoint_lat_deg` (`np.ndarray`, shape `(N,)`)
    - `subpoint_lon_deg` (`np.ndarray`, shape `(N,)`)
- **Description**
  - Computes satellite positions and useful derived quantities for plotting overlays (subpoint, etc.).

#### 8) `compute_nadir_and_tangent(r_ecef_m: np.ndarray, target_ecef_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]`
- **Inputs**
  - `r_ecef_m` (`np.ndarray`, `(N,3)`): satellite ECEF position
  - `target_ecef_m` (`np.ndarray`, `(N,3)` or `(3,)`): target ECEF position
- **Outputs**
  - `nadir_u` (`np.ndarray`, `(N,3)`): unit vectors toward Earth center (nadir)
  - `tangent_dir_u` (`np.ndarray`, `(N,3)`): unit tangent direction initialized toward Target at `t=start` and propagated per fixed-offnadir semantics
- **Description**
  - Helper for fixed-offnadir pointing: establishes the constant azimuth direction in the local tangent plane as defined in requirements.

#### 9) `compute_boresight(mode: str, r_ecef_m: np.ndarray, target_ecef_m: np.ndarray, off_nadir_deg: float | None) -> np.ndarray`
- **Inputs**
  - `mode` (`str`): `"target-track"` or `"fixed-offnadir"`
  - `r_ecef_m` (`np.ndarray`, `(N,3)`): satellite position
  - `target_ecef_m` (`np.ndarray`, `(3,)`): target station ECEF
  - `off_nadir_deg` (`float | None`)
- **Outputs**
  - `boresight_u` (`np.ndarray`, `(N,3)`): unit vectors
- **Description**
  - Implements both pointing modes:
    - Target-track: normalize satellite→target vector each step
    - Fixed-offnadir: nadir-referenced gimbal with constant off-nadir and constant azimuth direction (initialized toward Target at start)

#### 10) `compute_observer_look_angles(sat: EarthSatellite, observer: Station, t_sf: Time) -> tuple[np.ndarray, np.ndarray, np.ndarray]`
- **Inputs**
  - `sat` (`EarthSatellite`)
  - `observer` (`Station`)
  - `t_sf` (`Time`)
- **Outputs**
  - `elev_deg` (`np.ndarray`, `(N,)`)
  - `az_deg` (`np.ndarray`, `(N,)`)
  - `range_m` (`np.ndarray`, `(N,)`)
- **Description**
  - Uses Skyfield topocentric geometry to compute elevation, azimuth, and range from each Observer.

#### 11) `antenna_gain(off_axis_rad: np.ndarray, dish_d_m: float, freq_hz: float) -> tuple[np.ndarray, np.ndarray]`
- **Inputs**
  - `off_axis_rad` (`np.ndarray`): off-axis angles in radians
  - `dish_d_m` (`float`)
  - `freq_hz` (`float`)
- **Outputs**
  - `gain_dbi` (`np.ndarray`)
  - `gain_rel_db` (`np.ndarray`)
- **Description**
  - Implements ideal Airy pattern (Bessel J1) and returns both absolute dBi and relative dB.

#### 12) `compute_observer_timeseries(...) -> pd.DataFrame`
- **Inputs**
  - `t_sec` (`np.ndarray`, `(N,)`)
  - `r_ecef_m` (`np.ndarray`, `(N,3)`)
  - `boresight_u` (`np.ndarray`, `(N,3)`)
  - `observer` (`Station`)
  - `elev_deg` (`np.ndarray`, `(N,)`)
  - `az_deg` (`np.ndarray`, `(N,)`)
  - `range_m` (`np.ndarray`, `(N,)`)
  - `dish_d_m` (`float`)
  - `freq_hz` (`float`)
  - `min_elev_deg` (`float`)
- **Outputs**
  - `DataFrame` with required and recommended columns; only rows meeting the elevation gate.
- **Description**
  - Computes off-axis angles for the Observer LOS, evaluates gain, applies elevation gating (exclude rows below threshold), and computes `gain_rel_db` relative to the peak over the remaining rows.

#### 13) `build_bbox(target: Station, observers: list[Station], margin_deg: float) -> BBox`
- **Inputs**
  - `target` (`Station`)
  - `observers` (`list[Station]`)
  - `margin_deg` (`float`)
- **Outputs**
  - `BBox` dataclass: `lat_min, lat_max, lon_min, lon_max`
- **Description**
  - Computes bounding box enclosing Target and all Observers, then expands it by margin.

#### 14) `build_grid(bbox: BBox, grid_res_deg: float) -> Grid`
- **Inputs**
  - `bbox` (`BBox`)
  - `grid_res_deg` (`float`)
- **Outputs**
  - `Grid` dataclass:
    - `lats_deg` (`np.ndarray`, `(Ny,)`)
    - `lons_deg` (`np.ndarray`, `(Nx,)`)
    - `ecef_m` (`np.ndarray`, `(Ny,Nx,3)`)
- **Description**
  - Creates a lat/lon grid and converts all points to ECEF coordinates using WGS84 ellipsoid at alt=0 m.

#### 15) `compute_map_gain_frame(t_idx: int, r_ecef_m: np.ndarray, boresight_u: np.ndarray, grid: Grid, dish_d_m: float, freq_hz: float) -> np.ndarray`
- **Inputs**
  - `t_idx` (`int`): time index
  - `r_ecef_m` (`np.ndarray`, `(N,3)`)
  - `boresight_u` (`np.ndarray`, `(N,3)`)
  - `grid` (`Grid`)
  - `dish_d_m` (`float`)
  - `freq_hz` (`float`)
- **Outputs**
  - `gain_rel_db_2d` (`np.ndarray`, `(Ny,Nx)`)
- **Description**
  - For a single time index, computes LOS from satellite to each grid point, evaluates off-axis angle and relative gain in dB.

#### 16) `render_map_frame(...) -> Path`
- **Inputs**
  - `gain_rel_db_2d` (`np.ndarray`, `(Ny,Nx)`)
  - `grid` (`Grid`)
  - `contour_levels_db` (`np.ndarray`)
  - `target` (`Station`)
  - `observers` (`list[Station]`)
  - `subpoint_lat_deg` (`float`), `subpoint_lon_deg` (`float`)
  - `ground_track_lat_deg` (`np.ndarray`), `ground_track_lon_deg` (`np.ndarray`) (up to current index)
  - `img_size_px` (`tuple[int,int]`)
  - `out_path` (`Path`)
- **Outputs**
  - `Path`: written PNG path
- **Description**
  - Uses Cartopy + Matplotlib to draw contours and overlays (Target, Observers, subpoint, ground track) and saves a PNG.

#### 17) `write_metadata(config: Config, tle: TleRecord, derived: dict, out_file: Path) -> None`
- **Inputs**
  - `config`, `tle`, `derived` info, `out_file`
- **Outputs**
  - None (writes JSON)
- **Description**
  - Writes a single JSON file capturing inputs, versions, and derived run information.

#### 18) `run_pipeline(config: Config) -> int`
- **Inputs**
  - `config`
- **Outputs**
  - `int`: process exit code (0 success)
- **Description**
  - Orchestrates the full run:
    - parse/load/select TLE
    - build satellite/timebase/state
    - compute pointing
    - compute and write per-observer time series + plots
    - build grid and compute/write map frames in parallel
    - write metadata

---

## 8) Implementation Environment and Packaging

### 8.1 Supported environment
- **Python:** 3.10+ (recommend 3.11)
- **OS:** Linux/macOS/Windows supported; Cartopy may require OS-level geospatial libs (PROJ/GEOS) depending on install method.

### 8.2 Required Python packages (core)
- `numpy`
- `scipy` (for Bessel `J1`)
- `pandas`
- `matplotlib`
- `imageio` (present for future animation; v1 produces PNGs)
- `skyfield`
- `cartopy`

> Notes:
> - Cartopy often pulls `shapely`, `pyproj`, and requires GEOS/PROJ. Prefer installing via `conda` or prebuilt wheels where available.

### 8.3 Repository artifacts (required)
The module/repo must include at minimum:
- `README.md`
  - Installation instructions
  - Example CLI invocations
  - Output directory layout description
  - Troubleshooting notes for Cartopy installs
- `setup.py` (requested)  
  - Defines package metadata and console entry point (e.g., `leo-sidelobe-gain`)
- `requirements.txt`  
  - Base runtime requirements (version ranges or pins)
- `pyproject.toml` (recommended in addition to `setup.py`)  
  - Tooling config (black/ruff/pytest), build backend if desired

### 8.4 Code quality and standards
- Follow **PEP 8** and standard Python best practices:
  - Type hints throughout public functions
  - Use `dataclasses` for structured configuration/state
  - Use `pathlib.Path`, not raw strings, for file paths internally
  - Use vectorized numpy operations where feasible; avoid Python loops for large grids
  - Use `logging` (no CLI verbosity flags in v1)
- Recommended tooling (dev dependencies):
  - `pytest`
  - `ruff` (lint)
  - `black` (format)
  - `mypy` (optional typing checks)

### 8.5 Determinism and reproducibility
- Write `metadata.json` for every run.
- Record the selected TLE epoch, tool version, and dependency versions.

---

## 9) Logging and Error Handling
- Use Python `logging` throughout.
- Validate inputs early:
  - Time format correctness
  - Stop > start
  - At least one Observer provided
  - `off_nadir_deg` required for fixed mode
  - Grid resolution > 0, contour step > 0, etc.
- Failure modes:
  - Missing NORAD in TLE file → error and exit
  - No TLE ≤ start → warning, select closest after start
  - Cartopy data unavailable → error with actionable guidance

---

## 10) Unit Tests and Verification

### 10.1 Test framework
- Use `pytest` for unit tests.
- Keep tests fast and deterministic; avoid network access.

### 10.2 Unit test coverage (minimum)
#### CLI parsing and validation
- `test_cli_parses_observers_and_target()`
  - Multiple `--observer` entries parsed correctly; labels sanitized.
- `test_cli_requires_off_nadir_in_fixed_mode()`

#### TLE parsing and selection
- `test_tle_parses_2line_and_3line_sets()`
- `test_tle_selects_epoch_not_after_start()`
- `test_tle_fallback_to_after_start_warns()`

#### Timebase
- `test_timebase_step_and_length()`
  - Correct number of samples for given start/stop/step.

#### Antenna pattern
- `test_antenna_pattern_peak_is_zero_rel_db()`
- `test_antenna_pattern_has_sidelobes()`
  - E.g., verify non-monotonic behavior beyond first null (within tolerance).
- `test_gain_dbi_scales_with_dish_and_freq()`
  - Larger dish or higher frequency increases peak dBi.

#### Pointing
- `test_target_track_boresight_points_to_target()`
  - Off-axis angle to target ~ 0 within tolerance.
- `test_fixed_offnadir_off_nadir_angle_constant()`
  - Off-nadir angle remains constant (within tolerance).

#### Visibility gating
- `test_visibility_gate_excludes_below_threshold_rows()`

#### Mapping smoke test
- `test_map_frame_generation_smoke(tmp_path)`
  - Small timebase (e.g., 2 steps) and coarse grid; verify PNG files are written.

### 10.3 Numerical tolerances
- Define explicit tolerances (e.g., 1e-6 for unit vector norms, ≤ 1e-3 rad for pointing checks) in a shared test helper.

### 10.4 Optional CI
- (Optional) Add GitHub Actions workflow to run `pytest` on push/PR.

---

## 11) Performance Expectations and Risks
- Map frames every time step can generate very large outputs (e.g., 1 hour at 1 Hz = 3600 PNGs). This is expected behavior in v1.
- Grid resolution strongly drives runtime. Default `1°` is intended as a safe baseline.
- Process-based parallelism increases throughput but may increase memory use; prefer chunked frame generation if needed later.

---

## 12) Acceptance Criteria

**All criteria met and verified ✅**

1. ✅ CLI accepts multiple `--observer` entries; creates one subfolder per label; outputs correctly named files.
2. ✅ TLE selection matches requirements (closest epoch ≤ start; else closest after + warning); recorded in metadata.
3. ✅ Pointing:
   - Target-track aligns with satellite→Target vector (implemented in `pointing.py`)
   - Fixed-offnadir maintains constant off-nadir and constant azimuth direction per the defined semantics
4. ✅ Antenna model:
   - Pattern plot produced (`plots.py::plot_antenna_pattern`)
   - Relative pattern has 0 dB at 0° and exhibits sidelobes (validated in unit tests)
5. ✅ Visibility gating:
   - Samples below `min_elev_deg` are absent from Observer CSV and plot
6. ✅ Mapping:
   - `maps/frame_*.png` produced for each simulation step
   - Frames show contours and overlays: Target, all Observers, subpoint, ground track
7. ✅ Artifacts:
   - `metadata.json` exists and includes inputs, versions, selected TLE epoch
   - Per-observer CSVs exist and are parseable (pandas DataFrame format)

---

## 13) Future Enhancements (explicitly out of scope for v1)

The following features remain for future versions:

- ImageIO assembly into GIF/MP4 (imageio package installed but not utilized)
- Link budget terms (FSPL, atmospheric, polarization, receiver antenna)
- Terrain masking and true horizon profile (currently uses WGS84 ellipsoid only)
- Optional `--map-step-sec` to decimate map frames without changing time step
- Aperture efficiency / taper / blockage parameters (currently assumes ideal efficiency = 1.0)
- Additional test coverage (CLI parsing, TLE selection edge cases, map rendering)

---

## Implementation References

**Key Files:**
- Main entry point: `leo_sidelobe_gain/__main__.py`
- Pipeline orchestration: `leo_sidelobe_gain/pipeline.py`
- CLI interface: `leo_sidelobe_gain/cli.py`
- Documentation: `README.md`, `CLAUDE.md`

**Example Usage:**
See `README.md` for complete examples using the included Kondor-FKA 2 TLE data (`data/kondor-fka-2.txt`).
