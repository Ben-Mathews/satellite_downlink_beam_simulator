"""Plotting utilities for antenna patterns, timeseries, and maps."""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Force non-interactive backend for multiprocessing compatibility
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from pathlib import Path
import imageio.v3 as iio
from multiprocessing import Pool
from tqdm import tqdm

from leo_sidelobe_gain.config import Grid
from leo_sidelobe_gain.stations import Station
from leo_sidelobe_gain.antenna import antenna_gain


def plot_antenna_pattern(
    dish_diameter_m: float,
    freq_hz: float,
    output_path: Path,
    img_size_px: tuple[int, int] = (1600, 900),
) -> None:
    """Plot 1D antenna pattern (relative gain vs off-axis angle).

    Args:
        dish_diameter_m: Dish diameter in meters
        freq_hz: Frequency in Hz
        output_path: Output PNG file path
        img_size_px: Image size as (width, height)
    """
    # Generate off-axis angles from 0 to 10 degrees
    theta_deg = np.linspace(0, 10, 1000)
    theta_rad = np.deg2rad(theta_deg)

    # Compute gain
    _, gain_rel_db = antenna_gain(theta_rad, dish_diameter_m, freq_hz)

    # Create figure
    dpi = 100
    figsize = (img_size_px[0] / dpi, img_size_px[1] / dpi)
    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)

    ax.plot(theta_deg, gain_rel_db, 'b-', linewidth=2)
    ax.grid(True, alpha=0.3)
    ax.set_xlabel('Off-Axis Angle (degrees)', fontsize=12)
    ax.set_ylabel('Relative Gain (dB)', fontsize=12)
    ax.set_title(
        f'Ideal Circular Aperture Pattern\n'
        f'D={dish_diameter_m:.2f}m, f={freq_hz/1e9:.1f}GHz',
        fontsize=14
    )
    ax.set_ylim([-50, 5])

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=dpi, bbox_inches='tight')
    plt.close(fig)


def plot_observer_timeseries(
    df: pd.DataFrame,
    observer: Station,
    output_path: Path,
    img_size_px: tuple[int, int] = (1600, 900),
    t_min_sec: float = None,
    t_max_sec: float = None,
    min_elev_deg: float = None,
) -> None:
    """Plot observer gain timeseries.

    Args:
        df: Observer timeseries DataFrame (with 'visible' column)
        observer: Observer station
        output_path: Output PNG file path
        img_size_px: Image size as (width, height)
        t_min_sec: Minimum time for xlim (if None, use data range)
        t_max_sec: Maximum time for xlim (if None, use data range)
        min_elev_deg: Minimum elevation threshold for horizontal line
    """
    if df.empty:
        # Create empty plot with message
        dpi = 100
        figsize = (img_size_px[0] / dpi, img_size_px[1] / dpi)
        fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
        ax.text(
            0.5, 0.5, 'No data',
            ha='center', va='center', fontsize=20, transform=ax.transAxes
        )
        ax.set_title(f'Observer: {observer.label}', fontsize=14)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=dpi, bbox_inches='tight')
        plt.close(fig)
        return

    # Create figure with two subplots
    dpi = 100
    figsize = (img_size_px[0] / dpi, img_size_px[1] / dpi)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=figsize, dpi=dpi, sharex=True)

    # Convert time to minutes
    t_min = df['t_sec'].min() / 60
    t_max = df['t_sec'].max() / 60

    # Plot gain with visible/non-visible segments
    _plot_timeseries_with_visibility(
        ax1, df['t_sec'] / 60, df['gain_rel_db'], df['visible'],
        'Relative Gain (dB)', 'blue'
    )
    ax1.set_title(f'Observer: {observer.label}', fontsize=14)

    # Plot elevation with visible/non-visible segments
    _plot_timeseries_with_visibility(
        ax2, df['t_sec'] / 60, df['sat_elev_deg'], df['visible'],
        'Elevation (degrees)', 'green'
    )
    ax2.set_xlabel('Time (minutes from start)', fontsize=11)

    # Add horizontal line at minimum elevation threshold
    if min_elev_deg is not None:
        ax2.axhline(y=min_elev_deg, color='red', linestyle=':', linewidth=1,
                    alpha=0.7, label=f'Min Elev ({min_elev_deg}°)')
        ax2.legend(loc='best', fontsize=9)

    # Set xlim to exact simulation span
    if t_min_sec is not None and t_max_sec is not None:
        ax1.set_xlim([t_min_sec / 60, t_max_sec / 60])
        ax2.set_xlim([t_min_sec / 60, t_max_sec / 60])

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=dpi, bbox_inches='tight')
    plt.close(fig)


def _plot_timeseries_with_visibility(
    ax, t_min, y_data, visible, ylabel, color
):
    """Helper to plot timeseries with solid/dashed lines for visible/non-visible.

    Args:
        ax: Matplotlib axis
        t_min: Time in minutes
        y_data: Y-axis data
        visible: Boolean array for visibility
        ylabel: Y-axis label
        color: Line color
    """
    # Plot all data with dashed lines first (non-visible baseline)
    ax.plot(t_min, y_data, linestyle='--', color=color, linewidth=1.5, alpha=0.5)

    # Overlay solid lines for visible segments
    # Find contiguous visible segments
    visible_arr = visible.values if hasattr(visible, 'values') else visible
    changes = np.diff(np.concatenate([[False], visible_arr, [False]]).astype(int))
    starts = np.where(changes == 1)[0]
    ends = np.where(changes == -1)[0]

    # Plot each visible segment with solid lines
    for start, end in zip(starts, ends):
        ax.plot(t_min[start:end], y_data[start:end], linestyle='-',
                color=color, linewidth=2)

    ax.grid(True, alpha=0.3)
    ax.set_ylabel(ylabel, fontsize=11)


def render_map_frame(
    gain_rel_db_2d: np.ndarray,
    elevation_deg_2d: np.ndarray,
    grid: Grid,
    contour_levels_db: np.ndarray,
    target: Station,
    observers: list[Station],
    subpoint_lat: float,
    subpoint_lon: float,
    ground_track_lat: np.ndarray,
    ground_track_lon: np.ndarray,
    t_sec: float,
    output_path: Path,
    img_size_px: tuple[int, int] = (1600, 900),
    beam_contour_mode: str = "iso-lines",
    min_elev_deg: float = None,
) -> None:
    """Render contour map for a single time step.

    Args:
        gain_rel_db_2d: Gain field, shape (Ny, Nx)
        elevation_deg_2d: Elevation angle field, shape (Ny, Nx)
        grid: Grid object
        contour_levels_db: Contour levels in dB
        target: Target station
        observers: List of observer stations
        subpoint_lat: Satellite subpoint latitude
        subpoint_lon: Satellite subpoint longitude
        ground_track_lat: Ground track latitudes up to current time
        ground_track_lon: Ground track longitudes up to current time
        t_sec: Time in seconds from start
        output_path: Output PNG file path
        img_size_px: Image size as (width, height)
        beam_contour_mode: Visualization mode ('iso-lines' or 'heatmap')
        min_elev_deg: Minimum elevation threshold for elevation mask horizon
    """
    import logging
    logger = logging.getLogger(__name__)

    # Validate inputs
    if elevation_deg_2d is None or gain_rel_db_2d is None:
        raise ValueError("elevation_deg_2d and gain_rel_db_2d must not be None")
    if elevation_deg_2d.shape != gain_rel_db_2d.shape:
        raise ValueError(f"Shape mismatch: elevation {elevation_deg_2d.shape} vs gain {gain_rel_db_2d.shape}")

    # Debug logging
    logger.info(f"Rendering frame t={t_sec:.1f}s")
    logger.info(f"  Elevation range: {np.nanmin(elevation_deg_2d):.2f}° to {np.nanmax(elevation_deg_2d):.2f}°")
    logger.info(f"  Gain range: {np.nanmin(gain_rel_db_2d):.2f} to {np.nanmax(gain_rel_db_2d):.2f} dB")

    dpi = 100
    figsize = (img_size_px[0] / dpi, img_size_px[1] / dpi)

    # Create figure with PlateCarree projection
    fig = plt.figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())

    # Set extent based on grid
    extent = [grid.lons_deg.min(), grid.lons_deg.max(),
              grid.lats_deg.min(), grid.lats_deg.max()]
    ax.set_extent(extent, crs=ccrs.PlateCarree())

    # Add features
    ax.add_feature(cfeature.LAND, facecolor='lightgray', alpha=0.5)
    ax.add_feature(cfeature.OCEAN, facecolor='lightblue', alpha=0.3)
    ax.add_feature(cfeature.COASTLINE, linewidth=0.5)
    ax.add_feature(cfeature.BORDERS, linewidth=0.5, linestyle=':')
    ax.gridlines(draw_labels=True, dms=True, x_inline=False, y_inline=False,
                 linewidth=0.5, alpha=0.5)

    # Create meshgrid for plotting
    lon_grid, lat_grid = np.meshgrid(grid.lons_deg, grid.lats_deg)

    # Mask gain field where satellite is below horizon (elevation < 0)
    gain_masked = np.where(elevation_deg_2d >= 0, gain_rel_db_2d, np.nan)

    # Check how much valid data we have
    n_valid = np.sum(~np.isnan(gain_masked))
    n_total = gain_masked.size
    pct_valid = 100 * n_valid / n_total
    logger.info(f"  Valid pixels (elev >= 0°): {n_valid}/{n_total} ({pct_valid:.1f}%)")

    # Determine effective contour levels based on actual data range
    if n_valid > 0:
        valid_gain_min = np.nanmin(gain_masked)
        valid_gain_max = np.nanmax(gain_masked)
        logger.info(f"  Valid gain range: {valid_gain_min:.2f} to {valid_gain_max:.2f} dB")

        # Check if requested contour levels overlap with valid data range
        levels_in_range = contour_levels_db[
            (contour_levels_db >= valid_gain_min) &
            (contour_levels_db <= valid_gain_max)
        ]

        if len(levels_in_range) == 0:
            # No requested levels in range - generate levels dynamically
            logger.warning(
                f"  Requested contour levels ({contour_levels_db.min():.0f} to "
                f"{contour_levels_db.max():.0f} dB) don't overlap with valid data range "
                f"({valid_gain_min:.1f} to {valid_gain_max:.1f} dB)"
            )
            # Generate 5-10 levels spanning the valid range
            n_levels = min(10, max(5, int((valid_gain_max - valid_gain_min) / 3)))
            effective_levels = np.linspace(valid_gain_min, valid_gain_max, n_levels)
            logger.info(f"  Using {len(effective_levels)} dynamic contour levels")
        else:
            effective_levels = levels_in_range
            logger.info(f"  Using {len(effective_levels)}/{len(contour_levels_db)} requested contour levels")
    else:
        effective_levels = contour_levels_db
        logger.warning(f"  No valid data above horizon - skipping gain contours")

    # Plot gain field (iso-lines or heatmap) only if we have valid data
    if n_valid > 0 and len(effective_levels) > 0:
        if beam_contour_mode == "heatmap":
            # Heatmap mode: translucent overlay with jet colormap
            im = ax.pcolormesh(
                lon_grid, lat_grid, gain_masked,
                cmap='jet',
                alpha=0.6,
                vmin=effective_levels.min(),
                vmax=effective_levels.max(),
                transform=ccrs.PlateCarree(),
                shading='auto'
            )
            # Add colorbar
            cbar = plt.colorbar(im, ax=ax, orientation='vertical', pad=0.05, shrink=0.8)
            cbar.set_label('Relative Gain (dB)', fontsize=10)
        else:
            # Iso-lines mode: contour lines (default)
            try:
                contours = ax.contour(
                    lon_grid, lat_grid, gain_masked,
                    levels=effective_levels,
                    colors='red',
                    linewidths=1.5,
                    transform=ccrs.PlateCarree()
                )
                if len(contours.levels) > 0:
                    ax.clabel(contours, inline=True, fontsize=8, fmt='%d dB')
                    logger.info(f"  Drew {len(contours.levels)} gain contour levels")
                else:
                    logger.warning(f"  No gain contours drawn")
            except Exception as e:
                logger.error(f"  Failed to draw gain contours: {e}")
    else:
        logger.warning(f"  Skipping gain contours: no valid data above horizon")

    # Plot 0° satellite horizon (thick solid black line)
    try:
        horizon_0 = ax.contour(
            lon_grid, lat_grid, elevation_deg_2d,
            levels=[0],
            colors='black',
            linewidths=3,
            linestyles='solid',
            transform=ccrs.PlateCarree()
        )
        if len(horizon_0.levels) > 0:
            logger.info(f"  Drew 0° horizon contour")
        else:
            logger.info(f"  0° horizon not in map (elev range: "
                       f"{np.nanmin(elevation_deg_2d):.1f}° to {np.nanmax(elevation_deg_2d):.1f}°)")
    except Exception as e:
        logger.error(f"  Failed to draw 0° horizon: {e}")

    # Plot elevation mask horizon (dashed black line)
    if min_elev_deg is not None and min_elev_deg > 0:
        try:
            horizon_mask = ax.contour(
                lon_grid, lat_grid, elevation_deg_2d,
                levels=[min_elev_deg],
                colors='black',
                linewidths=2,
                linestyles='dashed',
                transform=ccrs.PlateCarree()
            )
            if len(horizon_mask.levels) > 0:
                logger.info(f"  Drew {min_elev_deg}° elevation mask horizon")
            else:
                logger.info(f"  {min_elev_deg}° horizon not in map")
        except Exception as e:
            logger.error(f"  Failed to draw {min_elev_deg}° horizon: {e}")

    # Plot ground track
    if len(ground_track_lat) > 0:
        ax.plot(
            ground_track_lon, ground_track_lat, 'b-', linewidth=2,
            transform=ccrs.PlateCarree(), label='Ground Track'
        )

    # Plot satellite subpoint
    ax.plot(
        subpoint_lon, subpoint_lat, 'bo', markersize=10,
        transform=ccrs.PlateCarree(), label='Satellite', zorder=100
    )

    # Plot target
    target_label = f'Target ({target.label})'
    ax.plot(
        target.lon_deg, target.lat_deg, 'r^', markersize=12,
        transform=ccrs.PlateCarree(), label=target_label, zorder=100
    )

    # Plot observers
    for obs in observers:
        ax.plot(
            obs.lon_deg, obs.lat_deg, 'gs', markersize=10,
            transform=ccrs.PlateCarree(), zorder=100
        )
    # Add single legend entry for all observers with their labels
    observer_labels = ', '.join([obs.label for obs in observers])
    observers_legend = f'Observers ({observer_labels})'
    ax.plot([], [], 'gs', markersize=10, label=observers_legend)

    ax.legend(loc='upper right', fontsize=10)
    ax.set_title(f'Antenna Gain Contours (Relative dB)\nt = {t_sec:.1f} s', fontsize=14)

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # Save without bbox_inches='tight' to ensure consistent frame sizes for animation
    fig.savefig(output_path, dpi=dpi)
    plt.close(fig)


def create_animation(
    frame_dir: Path,
    output_path: Path,
    fps: int = 10,
) -> None:
    """Create animation (GIF or MP4) from PNG frames.

    Args:
        frame_dir: Directory containing frame_*.png files
        output_path: Output animation file path (.gif or .mp4)
        fps: Frames per second for the animation (default: 10)

    Raises:
        ValueError: If output format is not supported
        FileNotFoundError: If no frames are found
    """
    # Determine format from extension
    ext = output_path.suffix.lower()
    if ext not in ['.gif', '.mp4']:
        raise ValueError(f"Unsupported animation format: {ext}. Use .gif or .mp4")

    # Find all frame files
    frame_files = sorted(frame_dir.glob("frame_*.png"))
    if not frame_files:
        raise FileNotFoundError(f"No frame_*.png files found in {frame_dir}")

    # Read frames
    frames = []
    for frame_file in frame_files:
        frames.append(iio.imread(frame_file))

    # Ensure all frames have the same size (resize if needed)
    if len(frames) > 0:
        # Get target size from first frame
        target_height, target_width = frames[0].shape[:2]

        # Check if all frames have the same size
        all_same_size = all(
            frame.shape[:2] == (target_height, target_width)
            for frame in frames
        )

        if not all_same_size:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(
                f"Frames have inconsistent sizes. Resizing all to {target_width}x{target_height}"
            )

            from PIL import Image
            resized_frames = []
            for i, frame in enumerate(frames):
                if frame.shape[:2] != (target_height, target_width):
                    # Convert to PIL Image, resize, and convert back
                    img = Image.fromarray(frame)
                    img_resized = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
                    resized_frames.append(np.array(img_resized))
                else:
                    resized_frames.append(frame)
            frames = resized_frames

    # Write animation
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if ext == '.gif':
        # GIF format
        iio.imwrite(
            output_path,
            frames,
            duration=1000 / fps,  # milliseconds per frame
            loop=0  # infinite loop
        )
    else:
        # MP4 format (default)
        iio.imwrite(
            output_path,
            frames,
            fps=fps,
            codec='libx264',
            pixelformat='yuv420p',
            output_params=['-preset', 'medium', '-crf', '23']
        )


def _render_frame_worker(args):
    """Worker function for parallel frame rendering.

    Args:
        args: Tuple of (i, gain_map, elevation_map, grid, contour_levels_db, target, observers,
                        subpoint_lat, subpoint_lon, ground_track_lat, ground_track_lon,
                        t_sec, frame_path, img_size_px, beam_contour_mode, min_elev_deg, verbose)
    """
    (i, gain_map, elevation_map, grid, contour_levels_db, target, observers,
     subpoint_lat, subpoint_lon, ground_track_lat, ground_track_lon,
     t_sec, frame_path, img_size_px, beam_contour_mode, min_elev_deg, verbose) = args

    # Suppress worker logging unless verbose mode is enabled
    if not verbose:
        import logging
        logging.getLogger('leo_sidelobe_gain.plots').setLevel(logging.WARNING)

    render_map_frame(
        gain_map,
        elevation_map,
        grid,
        contour_levels_db,
        target,
        observers,
        subpoint_lat,
        subpoint_lon,
        ground_track_lat,
        ground_track_lon,
        t_sec,
        frame_path,
        img_size_px,
        beam_contour_mode,
        min_elev_deg,
    )
    return i


def render_all_frames_parallel(
    gain_maps: list[np.ndarray],
    elevation_maps: list[np.ndarray],
    grid: Grid,
    contour_levels_db: np.ndarray,
    target: Station,
    observers: list[Station],
    subpoint_lats: np.ndarray,
    subpoint_lons: np.ndarray,
    t_sec: np.ndarray,
    maps_dir: Path,
    img_size_px: tuple[int, int],
    beam_contour_mode: str,
    min_elev_deg: float,
    num_workers: int,
    verbose: bool = False,
) -> None:
    """Render all map frames in parallel with progress tracking.

    Args:
        gain_maps: List of gain field arrays, one per time step
        elevation_maps: List of elevation field arrays, one per time step
        grid: Grid object
        contour_levels_db: Contour levels in dB
        target: Target station
        observers: List of observer stations
        subpoint_lats: Satellite subpoint latitudes for all time steps
        subpoint_lons: Satellite subpoint longitudes for all time steps
        t_sec: Time in seconds from start for all time steps
        maps_dir: Directory to write frame PNG files
        img_size_px: Image size as (width, height)
        beam_contour_mode: Visualization mode ('iso-lines' or 'heatmap')
        min_elev_deg: Minimum elevation threshold
        num_workers: Number of parallel workers
        verbose: Show detailed logging from workers (default: False for cleaner output)
    """
    # Prepare arguments for each frame
    frame_args = []
    for i, (gain_map, elevation_map) in enumerate(zip(gain_maps, elevation_maps)):
        # Ground track up to current time
        gt_lat = subpoint_lats[:i+1]
        gt_lon = subpoint_lons[:i+1]

        frame_path = maps_dir / f"frame_{i:06d}.png"

        args = (
            i, gain_map, elevation_map, grid, contour_levels_db, target, observers,
            subpoint_lats[i], subpoint_lons[i], gt_lat, gt_lon,
            t_sec[i], frame_path, img_size_px, beam_contour_mode, min_elev_deg, verbose
        )
        frame_args.append(args)

    # Render frames in parallel with progress bar
    with Pool(num_workers) as pool:
        # Use imap_unordered for better progress tracking
        list(tqdm(
            pool.imap_unordered(_render_frame_worker, frame_args),
            total=len(frame_args),
            desc="Rendering frames",
            unit="frame",
            ncols=80
        ))

