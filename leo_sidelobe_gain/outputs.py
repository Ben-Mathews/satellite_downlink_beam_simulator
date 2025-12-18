"""Output generation: CSV, metadata.json, and directory management."""

import json
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd

from leo_sidelobe_gain.config import Config, TleRecord


def get_package_versions() -> dict[str, str]:
    """Get versions of key packages.

    Returns:
        Dictionary mapping package names to versions
    """
    import numpy
    import scipy
    import pandas
    import matplotlib
    import skyfield
    import cartopy

    return {
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "pandas": pandas.__version__,
        "matplotlib": matplotlib.__version__,
        "skyfield": skyfield.__version__,
        "cartopy": cartopy.__version__,
    }


def write_metadata(
    config: Config,
    selected_tle: TleRecord,
    output_file: Path,
    grid_shape: tuple[int, int],
    tle_warning: bool = False,
) -> None:
    """Write metadata.json with run configuration and derived info.

    Args:
        config: Configuration object
        selected_tle: Selected TLE record
        output_file: Path to metadata.json
        grid_shape: Grid shape as (Ny, Nx)
        tle_warning: Whether TLE fallback warning was issued
    """
    from leo_sidelobe_gain import __version__ as tool_version

    metadata = {
        "tool_version": tool_version,
        "python_version": sys.version,
        "run_timestamp_utc": datetime.utcnow().isoformat() + "Z",
        "package_versions": get_package_versions(),

        # Input configuration
        "inputs": {
            "tle_file": str(config.tle_file) if config.tle_file else None,
            "tle_lines": config.tle_lines,
            "norad": config.norad,
            "start_utc": config.start_dt_utc.isoformat(),
            "stop_utc": config.stop_dt_utc.isoformat(),
            "pointing_mode": config.pointing_mode,
            "dish_diameter_m": config.dish_diameter_m,
            "freq_hz": config.freq_hz,
            "time_step_sec": config.time_step_sec,
            "min_elev_deg": config.min_elev_deg,
            "off_nadir_deg": config.off_nadir_deg,
            "grid_res_deg": config.grid_res_deg,
            "bbox_margin_deg": config.bbox_margin_deg,
            "contour_max_db": config.contour_max_db,
            "contour_min_db": config.contour_min_db,
            "contour_step_db": config.contour_step_db,
            "num_workers": config.num_workers,
            "img_size_px": list(config.img_size_px),
            "target": {
                "label": config.target.label,
                "lat_deg": config.target.lat_deg,
                "lon_deg": config.target.lon_deg,
                "alt_m": config.target.alt_m,
            },
            "observers": [
                {
                    "label": obs.label,
                    "lat_deg": obs.lat_deg,
                    "lon_deg": obs.lon_deg,
                    "alt_m": obs.alt_m,
                }
                for obs in config.observers
            ],
            "output_dir": str(config.output_dir),
        },

        # Selected TLE
        "selected_tle": {
            "name": selected_tle.name,
            "norad": selected_tle.norad,
            "epoch_utc": selected_tle.epoch_dt_utc.isoformat(),
            "line1": selected_tle.line1,
            "line2": selected_tle.line2,
            "tle_fallback_warning": tle_warning,
        },

        # Derived run info
        "derived": {
            "n_steps": config.n_steps,
            "grid_ny": grid_shape[0],
            "grid_nx": grid_shape[1],
            "contour_levels_db": config.contour_levels_db.tolist(),
        },
    }

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w") as f:
        json.dump(metadata, f, indent=2)


def write_observer_csv(df: pd.DataFrame, output_path: Path) -> None:
    """Write observer timeseries CSV.

    Args:
        df: Observer timeseries DataFrame
        output_path: Output CSV file path
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, float_format="%.6f")


def setup_output_directories(config: Config) -> dict[str, Path]:
    """Create output directory structure.

    Args:
        config: Configuration object

    Returns:
        Dictionary of directory paths
    """
    base = config.output_dir
    base.mkdir(parents=True, exist_ok=True)

    dirs = {
        "base": base,
        "maps": base / "maps",
        "observers": base / "observers",
    }

    dirs["maps"].mkdir(exist_ok=True)

    # Clean up existing PNG files in maps directory
    for old_png in dirs["maps"].glob("*.png"):
        old_png.unlink()

    dirs["observers"].mkdir(exist_ok=True)

    # Create observer subdirectories
    for obs in config.observers:
        obs_dir = dirs["observers"] / obs.sanitized_label
        obs_dir.mkdir(exist_ok=True)
        dirs[f"observer_{obs.sanitized_label}"] = obs_dir

    return dirs
