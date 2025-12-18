"""Configuration and data structures for the LEO sidelobe gain tool."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal
import numpy as np

from leo_sidelobe_gain.stations import Station


@dataclass
class TleRecord:
    """Parsed TLE record from input file.

    Attributes:
        name: Satellite name (from 3-line format), or None for 2-line format
        line1: First line of TLE (69 characters)
        line2: Second line of TLE (69 characters)
        norad: NORAD catalog number
        epoch_dt_utc: TLE epoch as UTC datetime
    """
    name: str | None
    line1: str
    line2: str
    norad: int
    epoch_dt_utc: datetime

    def to_skyfield(self, ts: "skyfield.api.Timescale") -> "skyfield.sgp4lib.EarthSatellite":
        """Construct Skyfield satellite from this TLE.

        Args:
            ts: Skyfield timescale object

        Returns:
            EarthSatellite initialized with this TLE
        """
        from skyfield.api import EarthSatellite
        return EarthSatellite(self.line1, self.line2, self.name or "", ts)


@dataclass
class BBox:
    """Geographic bounding box in degrees.

    Attributes:
        lat_min: Minimum latitude
        lat_max: Maximum latitude
        lon_min: Minimum longitude
        lon_max: Maximum longitude
    """
    lat_min: float
    lat_max: float
    lon_min: float
    lon_max: float

    def clamp(self) -> "BBox":
        """Return clamped bounding box with valid lat/lon ranges.

        Latitudes are clamped to [-90, 90].
        Longitudes are normalized to [-180, 180].

        Returns:
            New BBox with clamped coordinates
        """
        lat_min = max(-90.0, min(90.0, self.lat_min))
        lat_max = max(-90.0, min(90.0, self.lat_max))

        # Normalize longitudes
        lon_min = ((self.lon_min + 180) % 360) - 180
        lon_max = ((self.lon_max + 180) % 360) - 180

        return BBox(lat_min=lat_min, lat_max=lat_max, lon_min=lon_min, lon_max=lon_max)


@dataclass
class Grid:
    """Regular lat/lon grid with precomputed ECEF coordinates.

    Attributes:
        lats_deg: Latitude array, shape (Ny,)
        lons_deg: Longitude array, shape (Nx,)
        ecef_m: ECEF coordinates for each grid point, shape (Ny, Nx, 3)
    """
    lats_deg: np.ndarray
    lons_deg: np.ndarray
    ecef_m: np.ndarray

    @property
    def shape(self) -> tuple[int, int]:
        """Return grid shape as (Ny, Nx)."""
        return self.lats_deg.shape[0], self.lons_deg.shape[0]


@dataclass
class SatelliteState:
    """Precomputed satellite state arrays for entire timebase.

    Attributes:
        r_ecef_m: Satellite ECEF positions, shape (N, 3)
        subpoint_lat_deg: Subsatellite point latitudes, shape (N,)
        subpoint_lon_deg: Subsatellite point longitudes, shape (N,)
    """
    r_ecef_m: np.ndarray
    subpoint_lat_deg: np.ndarray
    subpoint_lon_deg: np.ndarray

    def subpoint_track(self) -> tuple[np.ndarray, np.ndarray]:
        """Return subsatellite track as (lats, lons) tuple."""
        return self.subpoint_lat_deg, self.subpoint_lon_deg


@dataclass
class Config:
    """Validated, normalized configuration from CLI arguments.

    Supports both single-run and batch-run modes:
    - Single mode: dish_diameter_m and target are set
    - Batch mode: dish_diameters_m and targets are set

    Attributes:
        tle_file: Path to TLE file (None if tle_lines is provided)
        tle_lines: TLE data as pipe-separated string (None if tle_file is provided)
        norad: NORAD catalog number
        start_dt_utc: Simulation start time (UTC)
        stop_dt_utc: Simulation stop time (UTC)
        pointing_mode: 'target-track' or 'fixed-offnadir'
        dish_diameter_m: Antenna dish diameter in meters (single mode, None in batch mode)
        dish_diameters_m: List of antenna diameters (batch mode, None in single mode)
        freq_hz: Frequency in Hz
        time_step_sec: Time step in seconds
        min_elev_deg: Minimum elevation for visibility gating
        off_nadir_deg: Off-nadir angle for fixed mode (None for target-track)
        grid_res_deg: Grid resolution in degrees
        bbox_margin_deg: Bounding box margin in degrees
        contour_max_db: Maximum contour level in dB
        contour_min_db: Minimum contour level in dB
        contour_step_db: Contour step in dB
        num_workers: Number of parallel workers
        img_size_px: Image size as (width, height)
        beam_contour_mode: Beam visualization mode ('iso-lines' or 'heatmap')
        animation_output: Path to animation file (.gif or .mp4), or None to skip
        target: Target station (single mode, None in batch mode)
        targets: List of target stations (batch mode, None in single mode)
        observers: List of observer stations
        output_dir: Output directory path
    """
    tle_file: Path | None
    tle_lines: str | None
    norad: int
    start_dt_utc: datetime
    stop_dt_utc: datetime
    pointing_mode: Literal["target-track", "fixed-offnadir"]
    dish_diameter_m: float | None
    dish_diameters_m: list[float] | None
    freq_hz: float
    time_step_sec: float
    min_elev_deg: float
    off_nadir_deg: float | None
    grid_res_deg: float
    bbox_margin_deg: float
    contour_max_db: float
    contour_min_db: float
    contour_step_db: float
    num_workers: int
    img_size_px: tuple[int, int]
    beam_contour_mode: Literal["iso-lines", "heatmap"]
    animation_output: Path | None
    target: Station | None
    targets: list[Station] | None
    observers: list[Station]
    output_dir: Path

    @property
    def is_batch_mode(self) -> bool:
        """Check if running in batch mode (multiple antennas or targets).

        Returns:
            True if batch mode, False if single mode
        """
        return self.dish_diameters_m is not None and self.targets is not None

    @property
    def batch_combinations(self) -> list[tuple[float, Station]]:
        """Generate all (antenna_size, target) combinations for batch mode.

        Returns:
            List of (dish_diameter_m, target) tuples in target-first order

        Raises:
            ValueError: If not in batch mode
        """
        if not self.is_batch_mode:
            raise ValueError("batch_combinations only available in batch mode")

        combinations = []
        for target in self.targets:  # TARGET OUTER LOOP (matches directory structure)
            for diameter in self.dish_diameters_m:  # ANTENNA INNER LOOP
                combinations.append((diameter, target))
        return combinations

    def validate(self) -> None:
        """Validate configuration consistency.

        Raises:
            ValueError: If configuration is invalid
        """
        # TLE input validation
        if self.tle_file is None and self.tle_lines is None:
            raise ValueError("Either tle_file or tle_lines must be provided")

        if self.tle_file is not None and self.tle_lines is not None:
            raise ValueError("Cannot specify both tle_file and tle_lines")

        # Mode consistency validation
        single_mode = self.dish_diameter_m is not None and self.target is not None
        batch_mode = self.dish_diameters_m is not None and self.targets is not None

        if not (single_mode or batch_mode):
            raise ValueError("Either single mode or batch mode fields must be set")

        if single_mode and batch_mode:
            raise ValueError("Cannot mix single mode and batch mode fields")

        # Time window validation
        if self.stop_dt_utc <= self.start_dt_utc:
            raise ValueError(
                f"Stop time ({self.stop_dt_utc}) must be after start time ({self.start_dt_utc})"
            )

        # Pointing mode validation
        if self.pointing_mode == "fixed-offnadir" and self.off_nadir_deg is None:
            raise ValueError("--off-nadir-deg is required when using fixed-offnadir pointing mode")

        if self.pointing_mode == "target-track" and self.off_nadir_deg is not None:
            raise ValueError("--off-nadir-deg should not be specified for target-track mode")

        # Observers validation
        if not self.observers:
            raise ValueError("At least one observer must be specified with --observer")

        # Numeric validation (single mode)
        if single_mode:
            if self.dish_diameter_m <= 0:
                raise ValueError(f"Dish diameter must be positive, got {self.dish_diameter_m}")

        # Numeric validation (batch mode)
        if batch_mode:
            if not self.dish_diameters_m:
                raise ValueError("At least one dish diameter must be specified in batch mode")

            if not self.targets:
                raise ValueError("At least one target must be specified in batch mode")

            for diameter in self.dish_diameters_m:
                if diameter <= 0:
                    raise ValueError(f"Dish diameter must be positive, got {diameter}")

        if self.freq_hz <= 0:
            raise ValueError(f"Frequency must be positive, got {self.freq_hz}")

        if self.time_step_sec <= 0:
            raise ValueError(f"Time step must be positive, got {self.time_step_sec}")

        if self.grid_res_deg <= 0:
            raise ValueError(f"Grid resolution must be positive, got {self.grid_res_deg}")

        if self.contour_step_db <= 0:
            raise ValueError(f"Contour step must be positive, got {self.contour_step_db}")

        if self.contour_max_db < self.contour_min_db:
            raise ValueError(
                f"Contour max ({self.contour_max_db}) must be >= min ({self.contour_min_db})"
            )

        if self.off_nadir_deg is not None:
            if not 0 <= self.off_nadir_deg <= 90:
                raise ValueError(
                    f"Off-nadir angle must be in [0, 90] degrees, got {self.off_nadir_deg}"
                )

        if self.num_workers < 1:
            raise ValueError(f"Number of workers must be >= 1, got {self.num_workers}")

        # Animation output validation
        if self.animation_output is not None:
            ext = self.animation_output.suffix.lower()
            if ext not in ['.gif', '.mp4']:
                raise ValueError(
                    f"Animation output must have .gif or .mp4 extension, got '{ext}'"
                )

    @property
    def n_steps(self) -> int:
        """Compute number of time steps in simulation."""
        duration_sec = (self.stop_dt_utc - self.start_dt_utc).total_seconds()
        return int(np.floor(duration_sec / self.time_step_sec)) + 1

    @property
    def contour_levels_db(self) -> np.ndarray:
        """Generate contour levels array in increasing order."""
        # Generate from min to max (matplotlib requires increasing order)
        levels = np.arange(self.contour_min_db, self.contour_max_db + self.contour_step_db / 2, self.contour_step_db)
        return levels
