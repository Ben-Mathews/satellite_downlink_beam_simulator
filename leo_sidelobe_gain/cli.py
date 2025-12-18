"""Command-line interface and argument parsing."""

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from leo_sidelobe_gain.config import Config
from leo_sidelobe_gain.stations import parse_station_string


def parse_datetime_utc(s: str) -> datetime:
    """Parse datetime from YYYYMMDDHHMMSS format.

    Args:
        s: DateTime string

    Returns:
        datetime object in UTC

    Raises:
        ValueError: If format is invalid
    """
    if len(s) != 14:
        raise ValueError(
            f"Datetime must be in YYYYMMDDHHMMSS format (14 digits), got '{s}' ({len(s)} characters)"
        )

    try:
        year = int(s[0:4])
        month = int(s[4:6])
        day = int(s[6:8])
        hour = int(s[8:10])
        minute = int(s[10:12])
        second = int(s[12:14])
        return datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    except ValueError as e:
        raise ValueError(f"Invalid datetime string '{s}': {e}")


def parse_img_size(s: str) -> tuple[int, int]:
    """Parse image size from WIDTHxHEIGHT format.

    Args:
        s: Image size string

    Returns:
        Tuple of (width, height)

    Raises:
        ValueError: If format is invalid
    """
    parts = s.lower().split("x")
    if len(parts) != 2:
        raise ValueError(f"Image size must be in WIDTHxHEIGHT format, got '{s}'")

    try:
        width = int(parts[0])
        height = int(parts[1])
    except ValueError as e:
        raise ValueError(f"Invalid image size '{s}': {e}")

    if width <= 0 or height <= 0:
        raise ValueError(f"Image dimensions must be positive, got {width}x{height}")

    return (width, height)


def parse_float_list(s: str) -> list[float]:
    """Parse comma-separated float list.

    Args:
        s: Comma-separated floats (e.g., "0.3,0.5,1.0")

    Returns:
        List of floats

    Raises:
        ValueError: If format is invalid
    """
    parts = [p.strip() for p in s.split(',')]
    try:
        return [float(p) for p in parts if p]
    except ValueError as e:
        raise ValueError(f"Invalid float list '{s}': {e}")


def parse_args(argv: list[str] | None = None) -> Config:
    """Parse command-line arguments.

    Args:
        argv: Command-line arguments (defaults to sys.argv[1:])

    Returns:
        Validated Config object

    Raises:
        ValueError: If arguments are invalid
        SystemExit: If --help is requested or required args are missing
    """
    parser = argparse.ArgumentParser(
        description="LEO satellite transmit antenna gain characterization tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Required arguments
    required = parser.add_argument_group("required arguments")
    tle_group = required.add_mutually_exclusive_group(required=True)
    tle_group.add_argument(
        "--tle-file", type=Path,
        help="Path to TLE file"
    )
    tle_group.add_argument(
        "--tle-lines", type=str,
        help='TLE data as string. Format: "LINE1|LINE2" (2-line) or "NAME|LINE1|LINE2" (3-line), pipe-separated'
    )
    required.add_argument(
        "--norad", type=int, required=True,
        help="NORAD catalog number"
    )
    required.add_argument(
        "--start-utc", type=parse_datetime_utc, required=True,
        help="Start time in UTC (YYYYMMDDHHMMSS)"
    )
    required.add_argument(
        "--stop-utc", type=parse_datetime_utc, required=True,
        help="Stop time in UTC (YYYYMMDDHHMMSS)"
    )
    required.add_argument(
        "--target", type=parse_station_string, action="append", required=True,
        dest="targets",
        help='Target station as "label,lat_deg,lon_deg,alt_m" (repeatable for multiple targets)'
    )
    required.add_argument(
        "--observer", type=parse_station_string, action="append", required=True,
        dest="observers",
        help='Observer station as "label,lat_deg,lon_deg,alt_m" (repeatable)'
    )
    required.add_argument(
        "--output-dir", type=Path, required=True,
        help="Output directory"
    )

    # Core modeling
    modeling = parser.add_argument_group("modeling parameters")
    modeling.add_argument(
        "--pointing-mode", choices=["target-track", "fixed-offnadir"], required=True,
        help="Antenna pointing mode"
    )
    modeling.add_argument(
        "--dish-diameter-m", type=str, required=True,
        help="Dish diameter(s) in meters: single value or comma-separated (e.g., '0.3,0.5,1.0')"
    )
    modeling.add_argument(
        "--freq-hz", type=float, default=8e9,
        help="Frequency in Hz (default: 8e9 = 8 GHz)"
    )
    modeling.add_argument(
        "--time-step-sec", type=float, default=1.0,
        help="Time step in seconds (default: 1.0)"
    )
    modeling.add_argument(
        "--min-elev-deg", type=float, default=10.0,
        help="Minimum elevation for visibility (default: 10.0 deg)"
    )
    modeling.add_argument(
        "--off-nadir-deg", type=float, default=None,
        help="Off-nadir angle in degrees (required for fixed-offnadir mode)"
    )

    # Mapping / grid
    mapping = parser.add_argument_group("mapping parameters")
    mapping.add_argument(
        "--grid-res-deg", type=float, default=1.0,
        help="Grid resolution in degrees (default: 1.0)"
    )
    mapping.add_argument(
        "--bbox-margin-deg", type=float, default=5.0,
        help="Bounding box margin in degrees (default: 5.0)"
    )
    mapping.add_argument(
        "--contour-max-db", type=float, default=0.0,
        help="Maximum contour level in dB (default: 0.0)"
    )
    mapping.add_argument(
        "--contour-min-db", type=float, default=-40.0,
        help="Minimum contour level in dB (default: -40.0)"
    )
    mapping.add_argument(
        "--contour-step-db", type=float, default=3.0,
        help="Contour step in dB (default: 3.0)"
    )
    mapping.add_argument(
        "--num-workers", type=int, default=os.cpu_count(),
        help=f"Number of parallel workers (default: {os.cpu_count()})"
    )

    # Plotting
    plotting = parser.add_argument_group("plotting parameters")
    plotting.add_argument(
        "--img-size-px", type=parse_img_size, default=(1600, 900),
        help="Image size as WIDTHxHEIGHT (default: 1600x900)"
    )
    plotting.add_argument(
        "--beam-contour-mode", choices=["iso-lines", "heatmap"], default="iso-lines",
        help="Beam visualization mode: iso-lines (contour lines) or heatmap (translucent overlay) (default: iso-lines)"
    )
    plotting.add_argument(
        "--animation-output", type=Path, default=None,
        help="Generate animation from map frames (.gif or .mp4). If not specified, no animation is created."
    )

    args = parser.parse_args(argv)

    # Parse dish diameters (comma-separated or single value)
    dish_str = args.dish_diameter_m
    if ',' in dish_str:
        dish_diameters = parse_float_list(dish_str)
    else:
        dish_diameters = [float(dish_str)]

    # Get targets list (already parsed by action="append")
    targets = args.targets

    # Determine if batch mode
    is_batch = len(dish_diameters) > 1 or len(targets) > 1

    # Build Config object
    config = Config(
        tle_file=args.tle_file.resolve() if args.tle_file else None,
        tle_lines=args.tle_lines if hasattr(args, 'tle_lines') else None,
        norad=args.norad,
        start_dt_utc=args.start_utc,
        stop_dt_utc=args.stop_utc,
        pointing_mode=args.pointing_mode,
        dish_diameter_m=None if is_batch else dish_diameters[0],
        dish_diameters_m=dish_diameters if is_batch else None,
        freq_hz=args.freq_hz,
        time_step_sec=args.time_step_sec,
        min_elev_deg=args.min_elev_deg,
        off_nadir_deg=args.off_nadir_deg,
        grid_res_deg=args.grid_res_deg,
        bbox_margin_deg=args.bbox_margin_deg,
        contour_max_db=args.contour_max_db,
        contour_min_db=args.contour_min_db,
        contour_step_db=args.contour_step_db,
        num_workers=args.num_workers,
        img_size_px=args.img_size_px,
        beam_contour_mode=args.beam_contour_mode,
        animation_output=args.animation_output.resolve() if args.animation_output else None,
        target=None if is_batch else targets[0],
        targets=targets if is_batch else None,
        observers=args.observers,
        output_dir=args.output_dir.resolve(),
    )

    # Validate configuration
    config.validate()

    return config


def main():
    """Main entry point for command-line execution."""
    try:
        config = parse_args()

        # Route to appropriate pipeline
        if config.is_batch_mode:
            from leo_sidelobe_gain.batch_pipeline import run_batch_pipeline
            return run_batch_pipeline(config)
        else:
            from leo_sidelobe_gain.pipeline import run_pipeline
            return run_pipeline(config)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
