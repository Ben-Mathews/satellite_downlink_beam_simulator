"""Main pipeline orchestration."""

import logging
from pathlib import Path
import numpy as np
from skyfield.api import load
from skyfield.framelib import itrs

from leo_sidelobe_gain.config import Config, SatelliteState
from leo_sidelobe_gain.tle import load_tle_file, parse_tle_from_string, select_tle
from leo_sidelobe_gain.timebase import build_timebase
from leo_sidelobe_gain.pointing import compute_boresight
from leo_sidelobe_gain.visibility import (
    compute_observer_timeseries,
    compute_satellite_subpoints,
)
from leo_sidelobe_gain.maps import build_bbox, build_grid, compute_all_map_frames_parallel
from leo_sidelobe_gain.plots import (
    plot_antenna_pattern,
    plot_observer_timeseries,
    render_map_frame,
    create_animation,
    render_all_frames_parallel,
)
from leo_sidelobe_gain.outputs import setup_output_directories, write_observer_csv, write_metadata


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def compute_satellite_state(sat, t_sf) -> SatelliteState:
    """Compute satellite ECEF positions and subpoints.

    Args:
        sat: Skyfield EarthSatellite object
        t_sf: Skyfield Time array

    Returns:
        SatelliteState object
    """
    # Get satellite position
    geocentric = sat.at(t_sf)

    # Extract ECEF (ITRF) position vectors
    # IMPORTANT: Use frame_xyz(itrs) to get Earth-fixed coordinates (ITRF/ECEF)
    # NOT geocentric.position which returns inertial (GCRS) coordinates!
    r_ecef_xyz = geocentric.frame_xyz(itrs)  # Returns Distance object with .m attribute
    r_ecef_m_3xN = r_ecef_xyz.m  # Shape: (3, N) in meters

    # Transpose to (N, 3) for easier indexing by time step
    r_ecef_m = r_ecef_m_3xN.T  # Shape: (N, 3)

    # Get subpoints
    subpoint = geocentric.subpoint()
    subpoint_lat_deg = subpoint.latitude.degrees
    subpoint_lon_deg = subpoint.longitude.degrees

    return SatelliteState(
        r_ecef_m=r_ecef_m,
        subpoint_lat_deg=subpoint_lat_deg,
        subpoint_lon_deg=subpoint_lon_deg,
    )


def run_pipeline(config: Config) -> int:
    """Run the complete gain characterization pipeline.

    Args:
        config: Validated configuration

    Returns:
        Exit code (0 for success, 1 for error)
    """
    try:
        logger.info("="*80)
        logger.info("LEO Sidelobe Gain Characterization Tool")
        logger.info("="*80)

        # Setup output directories
        logger.info("Setting up output directories...")
        dirs = setup_output_directories(config)

        # Load and select TLE
        if config.tle_file is not None:
            logger.info(f"Loading TLE file: {config.tle_file}")
            tle_records = load_tle_file(config.tle_file)
        else:
            logger.info("Parsing TLE from command line")
            tle_records = parse_tle_from_string(config.tle_lines)
        selected_tle = select_tle(tle_records, config.norad, config.start_dt_utc)

        # Check if fallback warning was issued (TLE after start)
        tle_warning = selected_tle.epoch_dt_utc > config.start_dt_utc

        # Build Skyfield satellite
        ts = load.timescale()
        sat = selected_tle.to_skyfield(ts)

        # Build timebase
        logger.info(
            f"Building timebase: {config.start_dt_utc} to {config.stop_dt_utc}, "
            f"step={config.time_step_sec}s"
        )
        t_sf, t_sec = build_timebase(config.start_dt_utc, config.stop_dt_utc, config.time_step_sec)
        logger.info(f"Timebase: {len(t_sec)} steps")

        # Compute satellite state
        logger.info("Computing satellite state...")
        sat_state = compute_satellite_state(sat, t_sf)

        # Compute boresight vectors
        logger.info(f"Computing boresight vectors (mode: {config.pointing_mode})...")
        target_ecef = config.target.to_ecef_m()
        boresight_u = compute_boresight(
            config.pointing_mode,
            sat_state.r_ecef_m,
            target_ecef,
            config.off_nadir_deg,
        )

        # Process each observer
        logger.info(f"Processing {len(config.observers)} observer(s)...")
        for obs in config.observers:
            logger.info(f"  Observer: {obs.label}")

            # Compute timeseries
            df = compute_observer_timeseries(
                t_sec,
                sat_state.r_ecef_m,
                boresight_u,
                obs,
                sat,
                t_sf,
                config.dish_diameter_m,
                config.freq_hz,
                config.min_elev_deg,
                sat_state.subpoint_lat_deg,
                sat_state.subpoint_lon_deg,
            )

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
            logger.info(f"    Wrote plot: {plot_path.relative_to(config.output_dir)}")

        # Process target station
        logger.info("Processing target...")
        target_df = compute_observer_timeseries(
            t_sec,
            sat_state.r_ecef_m,
            boresight_u,
            config.target,
            sat,
            t_sf,
            config.dish_diameter_m,
            config.freq_hz,
            config.min_elev_deg,
            sat_state.subpoint_lat_deg,
            sat_state.subpoint_lon_deg,
        )

        # Write target CSV
        target_csv_path = dirs["base"] / "target_timeseries.csv"
        write_observer_csv(target_df, target_csv_path)
        logger.info(f"  Wrote CSV: {target_csv_path.relative_to(config.output_dir)}")

        # Plot target timeseries
        target_plot_path = dirs["base"] / "target_gain_timeseries.png"
        plot_observer_timeseries(
            target_df, config.target, target_plot_path, config.img_size_px,
            t_sec[0], t_sec[-1], config.min_elev_deg
        )
        logger.info(f"  Wrote plot: {target_plot_path.relative_to(config.output_dir)}")

        # Plot antenna pattern
        logger.info("Generating antenna pattern plot...")
        pattern_path = dirs["base"] / "antenna_pattern.png"
        plot_antenna_pattern(
            config.dish_diameter_m,
            config.freq_hz,
            pattern_path,
            config.img_size_px,
        )
        logger.info(f"  Wrote: {pattern_path.relative_to(config.output_dir)}")

        # Build grid
        logger.info("Building map grid...")
        bbox = build_bbox(config.target, config.observers, config.bbox_margin_deg)
        grid = build_grid(bbox, config.grid_res_deg)
        logger.info(f"  Grid: {grid.shape[0]}x{grid.shape[1]} ({grid.shape[0]*grid.shape[1]} points)")

        # Compute gain and elevation maps in parallel
        logger.info(f"Computing {len(t_sec)} map frames (parallel, {config.num_workers} workers)...")
        gain_maps, elevation_maps = compute_all_map_frames_parallel(
            sat_state.r_ecef_m,
            boresight_u,
            grid,
            config.dish_diameter_m,
            config.freq_hz,
            config.num_workers,
        )
        logger.info(f"  Computed {len(gain_maps)} frames")

        # Render map frames in parallel
        logger.info(f"Rendering {len(gain_maps)} map frames (parallel, {config.num_workers} workers)...")
        render_all_frames_parallel(
            gain_maps,
            elevation_maps,
            grid,
            config.contour_levels_db,
            config.target,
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
        logger.info(f"  Rendered {len(gain_maps)} frames")

        # Generate animation if requested
        if config.animation_output is not None:
            logger.info(f"Generating animation: {config.animation_output.name}")
            create_animation(
                dirs["maps"],
                config.animation_output,
                fps=10,  # Default 10 fps
            )
            logger.info(f"  Wrote: {config.animation_output}")

        # Write metadata
        logger.info("Writing metadata...")
        metadata_path = dirs["base"] / "metadata.json"
        write_metadata(config, selected_tle, metadata_path, grid.shape, tle_warning)
        logger.info(f"  Wrote: {metadata_path.relative_to(config.output_dir)}")

        logger.info("="*80)
        logger.info(f"Pipeline complete. Outputs written to: {config.output_dir}")
        logger.info("="*80)

        return 0

    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        return 1
