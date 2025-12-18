"""Ground station definitions and utilities."""

from dataclasses import dataclass
import re
import numpy as np
from skyfield.api import wgs84


@dataclass
class Station:
    """Represents a Target or Observer ground station.

    Attributes:
        label: Human-readable station identifier
        lat_deg: Latitude in degrees (WGS84)
        lon_deg: Longitude in degrees (WGS84)
        alt_m: Altitude in meters above WGS84 ellipsoid
    """
    label: str
    lat_deg: float
    lon_deg: float
    alt_m: float

    @property
    def sanitized_label(self) -> str:
        """Return filesystem-safe version of label.

        Replaces spaces with underscores and removes unsafe characters.
        """
        # Replace spaces with underscores
        safe = self.label.replace(" ", "_")
        # Keep only alphanumeric, underscore, and hyphen
        safe = re.sub(r'[^\w\-]', '', safe)
        return safe

    def to_skyfield(self) -> "wgs84.Geoid":
        """Convert to Skyfield geographic position.

        Returns:
            Skyfield GeographicPosition on WGS84 ellipsoid
        """
        return wgs84.latlon(self.lat_deg, self.lon_deg, elevation_m=self.alt_m)

    def to_ecef_m(self) -> np.ndarray:
        """Convert to ECEF coordinates in meters.

        Returns:
            numpy array of shape (3,) containing [x, y, z] in ECEF meters
        """
        from leo_sidelobe_gain.geometry import geodetic_to_ecef
        return geodetic_to_ecef(self.lat_deg, self.lon_deg, self.alt_m)


def parse_station_string(s: str) -> Station:
    """Parse station from command-line string format.

    Args:
        s: Station string in format "label,lat_deg,lon_deg,alt_m"

    Returns:
        Station object

    Raises:
        ValueError: If string format is invalid

    Example:
        >>> parse_station_string("Boulder,40.0,-105.0,1655.0")
        Station(label='Boulder', lat_deg=40.0, lon_deg=-105.0, alt_m=1655.0)
    """
    parts = s.split(",")
    if len(parts) != 4:
        raise ValueError(
            f"Station string must have 4 comma-separated parts (label,lat,lon,alt), "
            f"got {len(parts)}: '{s}'"
        )

    label = parts[0].strip()
    if not label:
        raise ValueError("Station label cannot be empty")

    try:
        lat_deg = float(parts[1])
        lon_deg = float(parts[2])
        alt_m = float(parts[3])
    except ValueError as e:
        raise ValueError(f"Invalid numeric value in station string '{s}': {e}")

    if not -90 <= lat_deg <= 90:
        raise ValueError(f"Latitude must be in [-90, 90], got {lat_deg}")

    return Station(label=label, lat_deg=lat_deg, lon_deg=lon_deg, alt_m=alt_m)
