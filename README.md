# LEO Downlink Sidelobe Gain Characterization Tool

A Python command-line tool for modeling **LEO satellite transmit antenna gain patterns** at ground observers. The tool simulates satellite-to-ground antenna patterns using high-fidelity Skyfield orbital propagation, ideal circular-aperture (Airy) sidelobe patterns, and produces time-series data, geographic contour maps, and animations.

This tool is designed for signal intelligence (SIGINT) analysis, spectrum monitoring, RF interference assessment, and satellite communications planning. It models **antenna gain only** (no link budget calculations) and supports both real-time satellite tracking modes and fixed pointing geometries.

## Features

- **Dual pointing modes**:
  - **Target-track**: Antenna boresight continuously tracks a ground target station
  - **Fixed off-nadir**: Antenna maintains constant off-nadir angle with fixed azimuth direction
- **Multiple observers**: Simultaneously track antenna gain at any number of ground stations with independent visibility gating and peak normalization
- **Ideal Airy pattern**: Physics-based circular aperture model using Bessel J₁ functions for accurate mainlobe and sidelobe modeling
- **Geographic contour maps**: High-quality Cartopy-based visualizations showing antenna gain patterns overlaid on world maps at each time step
- **Parallel processing**: Multicore rendering with multiprocessing pools and real-time tqdm progress tracking (e.g., `71%|███ 22/31 [00:05<00:01, 7.59frame/s]`)
- **Flexible TLE input**: Load TLE data from files or provide directly via command line for quick analysis
- **Comprehensive outputs**:
  - CSV timeseries with gain, elevation, azimuth, range, and satellite position
  - PNG plots for antenna patterns and per-observer timeseries
  - MP4/GIF animations of beam evolution
  - JSON metadata with complete run configuration and package versions
- **Visibility gating**: Automatic filtering based on minimum elevation angle with proper handling of below-horizon periods
- **Animation export**: Built-in support for creating MP4 (compressed) or GIF (universal) animations from map frame sequences

## Example Output

![Beam Gain Contour Map](doc/images/beam_plot.gif)

*Animated visualization of antenna gain contours as the satellite moves across the sky. Red contour lines show gain levels in dB relative to boresight peak.*

## Installation

### Prerequisites

- Python 3.10 or later
- System libraries for Cartopy (PROJ, GEOS) - see troubleshooting below if needed

### Installation Steps

```bash
# Clone the repository
git clone <repository-url>
cd downlink_antenna_gain_visualization

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# For development with tests
pip install -r requirements-dev.txt
```

### Cartopy Installation Troubleshooting

If you encounter Cartopy installation issues with pip, you may need to install system libraries first:

**Ubuntu/Debian:**
```bash
sudo apt-get install libgeos-dev libproj-dev
pip install -r requirements.txt
```

**macOS (with Homebrew):**
```bash
brew install proj geos
pip install -r requirements.txt
```

**Windows:**
- Cartopy wheels are usually available on PyPI
- If installation fails, download prebuilt wheels from [Christoph Gohlke's page](https://www.lfd.uci.edu/~gohlke/pythonlibs/)

## Usage

### Basic Example (Target-Track Mode)

This example simulates Kondor-FKA 2 downlinking to Moscow and being observed from Helsinki and Stockholm:

```bash
python -m leo_sidelobe_gain \
  --tle-file data/kondor-fka-2.txt \
  --norad 62138 \
  --start-utc 20251214040000 \
  --stop-utc 20251214040500 \
  --pointing-mode target-track \
  --dish-diameter-m 0.3 \
  --freq-hz 9.6e9 \
  --time-step-sec 30 \
  --target "Moscow,55.75,37.62,150" \
  --observer "Helsinki,60.17,24.94,20" \
  --observer "Stockholm,59.33,18.07,10" \
  --output-dir output/kondor_test \
  --grid-res-deg 2.0 \
  --min-elev-deg 5.0
```

### Using TLE from Command Line

Instead of a file, you can provide TLE data directly via the command line using `--tle-lines`:

```bash
# 2-line format
python -m leo_sidelobe_gain \
  --tle-lines "1 62138U 24223A   25348.68507966  .00004678  00000+0  22170-3 0  9991|2 62138  97.4330 189.8256 0001876  84.4274 275.7175 15.19786061 57682" \
  --norad 62138 \
  --start-utc 20251214040000 \
  --stop-utc 20251214040500 \
  --pointing-mode target-track \
  --dish-diameter-m 0.3 \
  --target "Moscow,55.75,37.62,150" \
  --observer "Helsinki,60.17,24.94,20" \
  --output-dir output/from_cmdline

# 3-line format (with satellite name)
python -m leo_sidelobe_gain \
  --tle-lines "KONDOR-FKA NO. 2|1 62138U 24223A   25348.68507966  .00004678  00000+0  22170-3 0  9991|2 62138  97.4330 189.8256 0001876  84.4274 275.7175 15.19786061 57682" \
  --norad 62138 \
  ...
```

### Fixed Off-Nadir Mode Example

```bash
python -m leo_sidelobe_gain \
  --tle-file data/kondor-fka-2.txt \
  --norad 62138 \
  --start-utc 20251214040000 \
  --stop-utc 20251214041000 \
  --pointing-mode fixed-offnadir \
  --off-nadir-deg 25.0 \
  --dish-diameter-m 0.3 \
  --freq-hz 9.6e9 \
  --time-step-sec 30 \
  --target "Moscow,55.75,37.62,150" \
  --observer "Helsinki,60.17,24.94,20" \
  --output-dir output/kondor_fixed \
  --grid-res-deg 2.0
```

## Command-Line Arguments

### Required Arguments

| Argument | Description |
|----------|-------------|
| `--tle-file PATH` | Path to TLE file (2-line or 3-line format) - **mutually exclusive with `--tle-lines`** |
| `--tle-lines STRING` | TLE data as pipe-separated string: `"LINE1\|LINE2"` (2-line) or `"NAME\|LINE1\|LINE2"` (3-line) - **mutually exclusive with `--tle-file`** |
| `--norad INT` | NORAD catalog number |
| `--start-utc YYYYMMDDHHMMSS` | Simulation start time (UTC) |
| `--stop-utc YYYYMMDDHHMMSS` | Simulation stop time (UTC) |
| `--pointing-mode {target-track,fixed-offnadir}` | Antenna pointing mode |
| `--dish-diameter-m FLOAT` | Dish diameter in meters |
| `--target "label,lat,lon,alt"` | Target station (deg, deg, meters) |
| `--observer "label,lat,lon,alt"` | Observer station (repeatable) |
| `--output-dir PATH` | Output directory |

### Optional Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--freq-hz FLOAT` | `8e9` | Frequency in Hz |
| `--time-step-sec FLOAT` | `1.0` | Time step in seconds |
| `--min-elev-deg FLOAT` | `10.0` | Minimum elevation for visibility |
| `--off-nadir-deg FLOAT` | - | Off-nadir angle (required for fixed mode) |
| `--grid-res-deg FLOAT` | `1.0` | Map grid resolution in degrees |
| `--bbox-margin-deg FLOAT` | `5.0` | Bounding box margin in degrees |
| `--contour-max-db FLOAT` | `0.0` | Maximum contour level |
| `--contour-min-db FLOAT` | `-40.0` | Minimum contour level |
| `--contour-step-db FLOAT` | `3.0` | Contour step size |
| `--num-workers INT` | CPU count | Number of parallel workers |
| `--img-size-px WIDTHxHEIGHT` | `1600x900` | Image size |
| `--beam-contour-mode {iso-lines,heatmap}` | `iso-lines` | Beam visualization mode |
| `--animation-output PATH` | - | Generate animation from frames (.gif or .mp4) |

## Output Directory Structure

```
output_dir/
  metadata.json              # Complete run configuration and metadata
  antenna_pattern.png        # 1D antenna pattern plot
  maps/
    frame_000000.png         # Contour map at t=0
    frame_000001.png         # Contour map at t=1
    ...
  observers/
    Observer1/
      timeseries.csv         # Gain timeseries data
      gain_timeseries.png    # Gain and elevation plot
    Observer2/
      ...
```

### Observer CSV Format

Each observer's `timeseries.csv` contains:

| Column | Description |
|--------|-------------|
| `t_sec` | Seconds from start (gaps for below-horizon) |
| `gain_dbi` | Absolute antenna gain in dBi |
| `gain_rel_db` | Relative gain (0 dB at peak for this observer) |
| `sat_elev_deg` | Satellite elevation angle |
| `sat_az_deg` | Satellite azimuth angle |
| `sat_range_m` | Slant range to satellite |
| `sat_lat_deg` | Satellite subpoint latitude |
| `sat_lon_deg` | Satellite subpoint longitude |

## Antenna Model

The tool uses an **ideal circular aperture** (Airy pattern):

- **Power pattern**: P(θ) = [2·J₁(x)/x]², where x = (π·D/λ)·sin(θ)
- **Peak directivity**: D₀ = (π·D/λ)² (aperture efficiency = 1.0)
- **Absolute gain**: G_dBi(θ) = 10·log₁₀(D₀·P(θ))
- **Relative gain**: G_rel_dB(θ) = 10·log₁₀(P(θ))

## Pointing Modes

### Target-Track

Boresight continuously points from satellite toward Target station.

### Fixed Off-Nadir

Boresight maintains:
- Constant off-nadir angle (measured from nadir)
- Constant azimuth direction (initialized toward Target at start time)
- Azimuth direction held constant in local tangent frame

## Beam Visualization Modes

The tool supports two visualization modes for antenna gain patterns on geographic maps:

### iso-lines (default)

Displays antenna gain as **red dashed contour lines** with labeled dB levels. This mode is ideal for:
- Precise identification of specific gain levels
- Technical analysis and measurement
- Publication-quality figures
- Clear distinction between different gain regions

### heatmap

Displays antenna gain as a **translucent color overlay** using the jet colormap (red = high gain, blue = low gain). This mode is ideal for:
- Intuitive visualization of gain distribution
- Presentations and demonstrations
- Quick identification of beam coverage areas
- Enhanced visual appeal

Example usage:
```bash
# Heatmap mode
python -m leo_sidelobe_gain --beam-contour-mode heatmap ...

# Iso-lines mode (default)
python -m leo_sidelobe_gain --beam-contour-mode iso-lines ...
```

## Animation Output

The tool can automatically generate animated visualizations from the map frame sequence:

### Supported Formats

**GIF (.gif)**
- Widely compatible, works in all browsers and viewers
- Larger file sizes for long sequences
- Good for quick previews and web embedding

**MP4 (.mp4)**
- Smaller file sizes (better compression)
- Requires video player
- Preferred for longer animations
- Default framerate: 10 fps

### Usage

```bash
# Generate MP4 animation (recommended)
python -m leo_sidelobe_gain \
  --animation-output output/kondor_test/beam_animation.mp4 \
  ...

# Generate GIF animation
python -m leo_sidelobe_gain \
  --animation-output output/kondor_test/beam_animation.gif \
  ...
```

**Note**: Animation generation requires `imageio-ffmpeg` (installed automatically with requirements.txt). Individual PNG frames are always generated regardless of whether animation is requested.

## TLE Selection Logic

The tool selects the TLE whose epoch is **closest to but not after** the simulation start time:

1. Filter TLEs by NORAD ID
2. Select TLE with epoch ≤ start (closest)
3. If none exist ≤ start, select closest after start with **warning**

This selection is logged and recorded in `metadata.json`.

## Performance Notes

- **Map frames**: Generating one PNG per time step can produce large output volumes
  - Example: 1 hour at 1 Hz = 3600 PNG files
  - Use coarser time steps or grid resolution for faster execution
- **Grid resolution**: Default 1° is a safe baseline; finer resolution increases computation time
- **Parallel workers**: Defaults to CPU count; adjust with `--num-workers`
- **Progress tracking**: Real-time progress bar shows rendering status
  - Example: `Rendering frames: 71%|███ 22/31 [00:05<00:01, 7.59frame/s]`
  - Shows completion percentage, frames rendered, time elapsed/remaining, and render speed

## Development

### Running Tests

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run pytest
pytest

# With coverage
pytest --cov=leo_sidelobe_gain
```

### Code Quality

```bash
# Format code
black leo_sidelobe_gain/ tests/

# Lint
ruff check leo_sidelobe_gain/ tests/

# Type checking (optional)
mypy leo_sidelobe_gain/
```

## Example: Kondor-FKA 2 LEO Satellite

Using the included Kondor-FKA 2 TLE data (`data/kondor-fka-2.txt`):

**Scenario:** Russian Earth observation satellite downlinking to Moscow, observed from Nordic countries.

```bash
python -m leo_sidelobe_gain \
  --tle-file data/kondor-fka-2.txt \
  --norad 62138 \
  --start-utc 20251214040000 \
  --stop-utc 20251214040500 \
  --pointing-mode target-track \
  --dish-diameter-m 0.3 \
  --freq-hz 9.6e9 \
  --time-step-sec 30 \
  --target "Moscow,55.75,37.62,150" \
  --observer "Helsinki,60.17,24.94,20" \
  --observer "Stockholm,59.33,18.07,10" \
  --output-dir output/kondor_test \
  --grid-res-deg 2.0 \
  --min-elev-deg 5.0 \
  --num-workers 2
```

**Notes:**
- NORAD 62138: Kondor-FKA 2 (Russian SAR satellite)
- Simulation time: December 14, 2025, 04:00-04:05 UTC (satellite passes over Moscow)
- Target: Moscow area (~150m elevation)
- Observers: Helsinki and Stockholm (outside Russia)
- X-band frequency: 9.6 GHz (typical for SAR downlink)

## Troubleshooting

### Beam Gain Contours Not Showing on Maps

**Symptoms:** Maps show satellite position and ground track but no gain contours (heatmap or iso-lines), logs show "0% valid pixels" or "all elevations negative".

**Cause:** This was a critical bug in v0.1.0 where satellite positions were extracted in the wrong coordinate frame (GCRS/inertial instead of ITRF/ECEF), causing 8000+ km position errors.

**Solution:** Update to v0.1.1 or later. The fix is in `leo_sidelobe_gain/pipeline.py:compute_satellite_state()`.

**Verification:** Check logs for messages like:
- `Valid pixels (elev >= 0°): 73.7%` ✓ (good)
- `Valid pixels (elev >= 0°): 0.0%` ✗ (bad - update needed)

### "Cannot compile Python.h"

Install Python development headers:
```bash
# Ubuntu/Debian
sudo apt-get install python3-dev

# Fedora/RHEL
sudo dnf install python3-devel
```

### Cartopy Import Errors

Use conda for easiest installation:
```bash
conda install -c conda-forge cartopy
```

### "No TLE found for NORAD ID"

- Verify NORAD ID is correct
- Check TLE file contains the satellite
- Ensure TLE file format is valid (2-line or 3-line)

### Memory Issues with Large Simulations

- Reduce `--grid-res-deg` (use coarser grid)
- Increase `--time-step-sec` (fewer time steps)
- Reduce `--num-workers` if running out of memory
