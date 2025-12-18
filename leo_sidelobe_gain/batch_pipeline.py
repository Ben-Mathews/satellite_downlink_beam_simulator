"""Batch pipeline for multi-antenna, multi-target simulations."""

import logging
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from skyfield.api import load

from leo_sidelobe_gain.config import Config, SatelliteState
from leo_sidelobe_gain.tle import load_tle_file, parse_tle_from_string, select_tle
from leo_sidelobe_gain.timebase import build_timebase
from leo_sidelobe_gain.pipeline import compute_satellite_state
from leo_sidelobe_gain.pointing import compute_boresight
from leo_sidelobe_gain.visibility import compute_observer_timeseries
from leo_sidelobe_gain.maps import build_bbox, build_grid, compute_all_map_frames_parallel
from leo_sidelobe_gain.plots import (
    plot_antenna_pattern,
    plot_observer_timeseries,
    render_all_frames_parallel,
    create_animation,
)
from leo_sidelobe_gain.outputs import write_observer_csv, write_metadata


logger = logging.getLogger(__name__)


def sanitize_directory_name(label: str) -> str:
    """Create filesystem-safe directory name from label.

    Args:
        label: Human-readable label

    Returns:
        Sanitized string safe for directory names
    """
    safe = label.replace(" ", "_")
    safe = re.sub(r'[^\w\-.]', '', safe)
    return safe


def setup_batch_output_directories(
    base_output_dir: Path,
    target_label: str,
    dish_diameter_m: float,
    observers: list,
) -> dict[str, Path]:
    """Create output directory structure for one batch run.

    Directory structure:
        base_output_dir/
            target_{label}/
                antenna_{diameter}m/
                    maps/
                    observers/
                        {observer_label}/

    Args:
        base_output_dir: Base output directory
        target_label: Target station label
        dish_diameter_m: Antenna diameter in meters
        observers: List of observer stations

    Returns:
        Dictionary of directory paths
    """
    # Create nested structure: target first, then antenna
    target_dir_name = f"target_{sanitize_directory_name(target_label)}"
    antenna_dir_name = f"antenna_{dish_diameter_m:.1f}m"

    run_dir = base_output_dir / target_dir_name / antenna_dir_name
    run_dir.mkdir(parents=True, exist_ok=True)

    dirs = {
        "base": run_dir,
        "maps": run_dir / "maps",
        "observers": run_dir / "observers",
    }

    dirs["maps"].mkdir(exist_ok=True)

    # Clean up existing PNG files
    for old_png in dirs["maps"].glob("*.png"):
        old_png.unlink()

    dirs["observers"].mkdir(exist_ok=True)

    # Create observer subdirectories
    for obs in observers:
        obs_dir = dirs["observers"] / obs.sanitized_label
        obs_dir.mkdir(exist_ok=True)
        dirs[f"observer_{obs.sanitized_label}"] = obs_dir

    return dirs


def run_single_combination(
    config: Config,
    dish_diameter_m: float,
    target,
    sat_state: SatelliteState,
    sat,
    t_sf,
    t_sec: np.ndarray,
    selected_tle,
    tle_warning: bool,
) -> dict[str, Any]:
    """Run pipeline for a single (antenna_size, target) combination.

    Args:
        config: Base configuration
        dish_diameter_m: Antenna diameter for this run
        target: Target station for this run
        sat_state: Precomputed satellite state (reused across runs)
        sat: Skyfield satellite object
        t_sf: Skyfield time array
        t_sec: Time in seconds from start
        selected_tle: Selected TLE record
        tle_warning: TLE selection warning flag

    Returns:
        Dictionary containing results for this combination
    """
    logger.info(f"  Processing: Antenna {dish_diameter_m}m, Target {target.label}")

    # Setup directories for this combination
    dirs = setup_batch_output_directories(
        config.output_dir,
        target.label,
        dish_diameter_m,
        config.observers,
    )

    # Compute boresight for this target
    target_ecef = target.to_ecef_m()
    boresight_u = compute_boresight(
        config.pointing_mode,
        sat_state.r_ecef_m,
        target_ecef,
        config.off_nadir_deg,
    )

    # Process observers
    observer_dfs = {}
    for obs in config.observers:
        df = compute_observer_timeseries(
            t_sec,
            sat_state.r_ecef_m,
            boresight_u,
            obs,
            sat,
            t_sf,
            dish_diameter_m,
            config.freq_hz,
            config.min_elev_deg,
            sat_state.subpoint_lat_deg,
            sat_state.subpoint_lon_deg,
        )

        observer_dfs[obs.sanitized_label] = df

        # Write CSV
        csv_path = dirs["observers"] / obs.sanitized_label / "timeseries.csv"
        write_observer_csv(df, csv_path)
        logger.info(f"    Wrote CSV: {csv_path.relative_to(config.output_dir)}")

        # Plot timeseries
        plot_path = dirs["observers"] / obs.sanitized_label / "gain_timeseries.png"
        plot_observer_timeseries(
            df, obs, plot_path, config.img_size_px,
            t_sec[0], t_sec[-1], config.min_elev_deg
        )

    # Process target
    target_df = compute_observer_timeseries(
        t_sec,
        sat_state.r_ecef_m,
        boresight_u,
        target,
        sat,
        t_sf,
        dish_diameter_m,
        config.freq_hz,
        config.min_elev_deg,
        sat_state.subpoint_lat_deg,
        sat_state.subpoint_lon_deg,
    )

    # Write target CSV and plot
    target_csv_path = dirs["base"] / "target_timeseries.csv"
    write_observer_csv(target_df, target_csv_path)

    target_plot_path = dirs["base"] / "target_gain_timeseries.png"
    plot_observer_timeseries(
        target_df, target, target_plot_path, config.img_size_px,
        t_sec[0], t_sec[-1], config.min_elev_deg
    )

    # Plot antenna pattern
    pattern_path = dirs["base"] / "antenna_pattern.png"
    plot_antenna_pattern(
        dish_diameter_m,
        config.freq_hz,
        pattern_path,
        config.img_size_px,
    )

    # Build grid (specific to this target for optimal bbox)
    bbox = build_bbox(target, config.observers, config.bbox_margin_deg)
    grid = build_grid(bbox, config.grid_res_deg)

    # Compute and render maps
    logger.info(f"    Computing {len(t_sec)} map frames...")
    gain_maps, elevation_maps = compute_all_map_frames_parallel(
        sat_state.r_ecef_m,
        boresight_u,
        grid,
        dish_diameter_m,
        config.freq_hz,
        config.num_workers,
    )

    logger.info(f"    Rendering {len(gain_maps)} map frames...")
    render_all_frames_parallel(
        gain_maps,
        elevation_maps,
        grid,
        config.contour_levels_db,
        target,
        config.observers,
        sat_state.subpoint_lat_deg,
        sat_state.subpoint_lon_deg,
        t_sec,
        dirs["maps"],
        config.img_size_px,
        config.beam_contour_mode,
        config.min_elev_deg,
        config.num_workers,
    )

    # Generate animation if requested
    if config.animation_output is not None:
        # Create animation in the run directory with descriptive name
        anim_name = f"animation_{sanitize_directory_name(target.label)}_{dish_diameter_m:.1f}m{config.animation_output.suffix}"
        anim_path = dirs["base"] / anim_name
        create_animation(
            dirs["maps"],
            anim_path,
            fps=10,
        )
        logger.info(f"    Created animation: {anim_path.relative_to(config.output_dir)}")

    # Write metadata
    # Create a copy of config with this specific run's parameters
    from copy import copy
    run_config = copy(config)
    run_config.dish_diameter_m = dish_diameter_m
    run_config.dish_diameters_m = None
    run_config.target = target
    run_config.targets = None

    metadata_path = dirs["base"] / "metadata.json"
    write_metadata(run_config, selected_tle, metadata_path, grid.shape, tle_warning)

    return {
        "observer_dfs": observer_dfs,
        "target_df": target_df,
        "dirs": dirs,
        "dish_diameter_m": dish_diameter_m,
        "target_label": target.label,
    }


def generate_batch_xlsx(
    config: Config,
    batch_results: list[dict],
    t_sec: np.ndarray,
) -> None:
    """Generate XLSX summary files for batch run.

    Creates one XLSX file per observer in the base output directory.
    Each XLSX contains one sheet per observer with columns for all combinations.

    Args:
        config: Configuration object
        batch_results: List of result dictionaries from run_single_combination
        t_sec: Time array (seconds from start)
    """
    try:
        from openpyxl import Workbook
        from openpyxl.utils.dataframe import dataframe_to_rows
    except ImportError:
        logger.warning("openpyxl not installed, skipping XLSX generation")
        return

    logger.info("Generating XLSX summary files...")

    # Group results by observer
    for obs in config.observers:
        xlsx_path = config.output_dir / f"{obs.sanitized_label}_summary.xlsx"

        # Create workbook
        wb = Workbook()
        wb.remove(wb.active)  # Remove default sheet

        # Create sheet for this observer
        ws = wb.create_sheet(title=obs.label[:31])  # Excel limit: 31 chars

        # Build combined DataFrame
        # Start with time column
        combined_data = {"Time_sec": t_sec}

        # Add columns for each (antenna, target) combination
        for result in batch_results:
            obs_df = result["observer_dfs"][obs.sanitized_label]
            diameter = result["dish_diameter_m"]
            target_label = result["target_label"]

            # Column name: "Antenna_0.3m_Target_Moscow"
            col_name = f"Antenna_{diameter:.1f}m_Target_{sanitize_directory_name(target_label)}"

            # Use gain_rel_db as the metric (per user preference)
            combined_data[col_name] = obs_df["gain_rel_db"].values

        # Create DataFrame
        df = pd.DataFrame(combined_data)

        # Write to sheet
        for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), 1):
            for c_idx, value in enumerate(row, 1):
                ws.cell(row=r_idx, column=c_idx, value=value)

        # Save workbook
        wb.save(xlsx_path)
        logger.info(f"  Wrote XLSX: {xlsx_path.relative_to(config.output_dir)}")


def run_batch_pipeline(config: Config) -> int:
    """Run batch pipeline for multiple antennas and/or targets.

    Args:
        config: Validated batch configuration

    Returns:
        Exit code (0 for success, 1 for error)
    """
    try:
        logger.info("="*80)
        logger.info("LEO Sidelobe Gain Characterization Tool - BATCH MODE")
        logger.info("="*80)

        # Get combinations
        combinations = config.batch_combinations
        logger.info(f"Running {len(combinations)} combinations:")
        for diameter, target in combinations:
            logger.info(f"  - Antenna {diameter}m, Target {target.label}")

        # Create base output directory
        config.output_dir.mkdir(parents=True, exist_ok=True)

        # Load and select TLE (once)
        if config.tle_file is not None:
            logger.info(f"Loading TLE file: {config.tle_file}")
            tle_records = load_tle_file(config.tle_file)
        else:
            logger.info("Parsing TLE from command line")
            tle_records = parse_tle_from_string(config.tle_lines)
        selected_tle = select_tle(tle_records, config.norad, config.start_dt_utc)

        tle_warning = selected_tle.epoch_dt_utc > config.start_dt_utc

        # Build Skyfield satellite (once)
        ts = load.timescale()
        sat = selected_tle.to_skyfield(ts)

        # Build timebase (once)
        logger.info(
            f"Building timebase: {config.start_dt_utc} to {config.stop_dt_utc}, "
            f"step={config.time_step_sec}s"
        )
        t_sf, t_sec = build_timebase(
            config.start_dt_utc, config.stop_dt_utc, config.time_step_sec
        )
        logger.info(f"Timebase: {len(t_sec)} steps")

        # Compute satellite state (ONCE - most expensive operation!)
        logger.info("Computing satellite state (shared across all runs)...")
        sat_state = compute_satellite_state(sat, t_sf)

        # Run each combination
        batch_results = []
        for idx, (diameter, target) in enumerate(combinations, 1):
            logger.info(f"\n[{idx}/{len(combinations)}] Running combination:")
            result = run_single_combination(
                config,
                diameter,
                target,
                sat_state,
                sat,
                t_sf,
                t_sec,
                selected_tle,
                tle_warning,
            )
            batch_results.append(result)

        # Generate XLSX summaries
        logger.info("")
        generate_batch_xlsx(config, batch_results, t_sec)

        logger.info("\n" + "="*80)
        logger.info(f"Batch pipeline complete. Outputs written to: {config.output_dir}")
        logger.info("="*80)

        return 0

    except Exception as e:
        logger.error(f"Batch pipeline failed: {e}", exc_info=True)
        return 1
