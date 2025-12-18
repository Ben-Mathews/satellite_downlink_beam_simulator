"""Tests for station dataclass."""

import pytest
from leo_sidelobe_gain.stations import Station, parse_station_string


def test_station_sanitized_label():
    """Test that station labels are sanitized for filesystem use."""
    station = Station(label="Test Station #1", lat_deg=40.0, lon_deg=-105.0, alt_m=1000)
    assert station.sanitized_label == "Test_Station_1"


def test_parse_station_string_valid():
    """Test parsing valid station string."""
    station = parse_station_string("Boulder,40.0,-105.0,1655.0")
    assert station.label == "Boulder"
    assert station.lat_deg == 40.0
    assert station.lon_deg == -105.0
    assert station.alt_m == 1655.0


def test_parse_station_string_invalid():
    """Test that invalid station strings raise ValueError."""
    with pytest.raises(ValueError):
        parse_station_string("Boulder,40.0,-105.0")  # Missing altitude

    with pytest.raises(ValueError):
        parse_station_string("Boulder,invalid,-105.0,1655.0")  # Invalid number


def test_station_latitude_validation():
    """Test that invalid latitudes raise errors during parsing."""
    with pytest.raises(ValueError, match="Latitude"):
        parse_station_string("Boulder,95.0,-105.0,1655.0")  # Latitude > 90
