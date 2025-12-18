"""TLE (Two-Line Element) file parsing and selection logic."""

from datetime import datetime, timezone
from pathlib import Path
import logging

from leo_sidelobe_gain.config import TleRecord


logger = logging.getLogger(__name__)


def parse_tle_epoch(line1: str) -> datetime:
    """Parse TLE epoch from Line 1.

    TLE epoch format in line 1, columns 18-32:
    YYDDD.DDDDDDDD where YY is year (00-99), DDD.DDD is day of year with fraction.

    Args:
        line1: First line of TLE

    Returns:
        Epoch as UTC datetime

    Raises:
        ValueError: If epoch format is invalid
    """
    epoch_str = line1[18:32].strip()

    try:
        # Parse year (2-digit)
        year_2digit = int(epoch_str[0:2])
        # Assume 1957-2056 range (TLE epoch convention)
        year = 2000 + year_2digit if year_2digit < 57 else 1900 + year_2digit

        # Parse day of year with fractional part
        day_of_year = float(epoch_str[2:])

        # Convert to datetime
        epoch = datetime(year, 1, 1, tzinfo=timezone.utc)
        # Add fractional days
        from datetime import timedelta
        epoch += timedelta(days=day_of_year - 1)  # Day 1 is Jan 1

        return epoch
    except (ValueError, IndexError) as e:
        raise ValueError(f"Invalid TLE epoch format in line1: '{epoch_str}': {e}")


def parse_norad_from_line1(line1: str) -> int:
    """Parse NORAD catalog number from Line 1.

    NORAD ID is in columns 2-7 of line 1.

    Args:
        line1: First line of TLE

    Returns:
        NORAD catalog number

    Raises:
        ValueError: If NORAD format is invalid
    """
    norad_str = line1[2:7].strip()
    try:
        return int(norad_str)
    except ValueError as e:
        raise ValueError(f"Invalid NORAD ID in line1: '{norad_str}': {e}")


def parse_tle_from_string(tle_string: str) -> list[TleRecord]:
    """Parse TLE from pipe-separated string.

    Supports both 2-line and 3-line formats:
    - 2-line: "LINE1|LINE2"
    - 3-line: "NAME|LINE1|LINE2"

    Args:
        tle_string: TLE data as pipe-separated string

    Returns:
        List containing single parsed TLE record

    Raises:
        ValueError: If string format is invalid
    """
    parts = tle_string.split("|")

    if len(parts) == 2:
        # 2-line format
        line1, line2 = parts
        name = None
    elif len(parts) == 3:
        # 3-line format
        name, line1, line2 = parts
    else:
        raise ValueError(
            f"TLE string must have 2 or 3 pipe-separated parts (got {len(parts)}). "
            'Format: "LINE1|LINE2" or "NAME|LINE1|LINE2"'
        )

    # Strip whitespace
    line1 = line1.strip()
    line2 = line2.strip()
    if name is not None:
        name = name.strip()

    # Validate line format
    if not line1.startswith("1 "):
        raise ValueError(f"Line 1 should start with '1 ', got: '{line1[:20]}'")
    if not line2.startswith("2 "):
        raise ValueError(f"Line 2 should start with '2 ', got: '{line2[:20]}'")

    # Parse NORAD and epoch
    norad = parse_norad_from_line1(line1)
    epoch = parse_tle_epoch(line1)

    record = TleRecord(
        name=name,
        line1=line1,
        line2=line2,
        norad=norad,
        epoch_dt_utc=epoch
    )

    logger.info(f"Parsed TLE from command line for NORAD {norad} with epoch {epoch}")
    return [record]


def load_tle_file(tle_file: Path) -> list[TleRecord]:
    """Load and parse TLE file.

    Supports both 2-line and 3-line TLE formats.
    When ambiguous, assumes 3-line format (name + 2 lines).

    Args:
        tle_file: Path to TLE file

    Returns:
        List of parsed TLE records

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file format is invalid
    """
    if not tle_file.exists():
        raise FileNotFoundError(f"TLE file not found: {tle_file}")

    with open(tle_file, "r") as f:
        lines = [line.rstrip() for line in f.readlines()]

    # Remove empty lines
    lines = [line for line in lines if line.strip()]

    records = []
    i = 0

    while i < len(lines):
        # Check if current line is a TLE line 1 (starts with "1 ")
        if i < len(lines) and lines[i].startswith("1 "):
            # 2-line format
            if i + 1 >= len(lines):
                raise ValueError(f"Incomplete TLE at line {i+1}: missing line 2")

            line1 = lines[i]
            line2 = lines[i + 1]

            if not line2.startswith("2 "):
                raise ValueError(f"Line {i+2} should be TLE line 2, got: '{line2[:20]}'")

            norad = parse_norad_from_line1(line1)
            epoch = parse_tle_epoch(line1)

            records.append(TleRecord(
                name=None,
                line1=line1,
                line2=line2,
                norad=norad,
                epoch_dt_utc=epoch
            ))
            i += 2

        # Otherwise assume 3-line format: name, line1, line2
        else:
            if i + 2 >= len(lines):
                raise ValueError(f"Incomplete TLE at line {i+1}: expected name + 2 lines")

            name = lines[i].strip()
            line1 = lines[i + 1]
            line2 = lines[i + 2]

            if not line1.startswith("1 "):
                raise ValueError(f"Line {i+2} should be TLE line 1, got: '{line1[:20]}'")
            if not line2.startswith("2 "):
                raise ValueError(f"Line {i+3} should be TLE line 2, got: '{line2[:20]}'")

            norad = parse_norad_from_line1(line1)
            epoch = parse_tle_epoch(line1)

            records.append(TleRecord(
                name=name,
                line1=line1,
                line2=line2,
                norad=norad,
                epoch_dt_utc=epoch
            ))
            i += 3

    if not records:
        raise ValueError(f"No TLE records found in file: {tle_file}")

    logger.info(f"Loaded {len(records)} TLE record(s) from {tle_file}")
    return records


def select_tle(records: list[TleRecord], norad: int, start_dt_utc: datetime) -> TleRecord:
    """Select appropriate TLE for simulation.

    Selects TLE whose epoch is closest to but not after start_dt_utc.
    If no TLE exists at or before start, selects closest after and logs warning.

    Args:
        records: List of parsed TLE records
        norad: Target NORAD catalog number
        start_dt_utc: Simulation start time (UTC)

    Returns:
        Selected TLE record

    Raises:
        ValueError: If no TLE with specified NORAD ID is found
    """
    # Filter by NORAD ID
    matching = [r for r in records if r.norad == norad]

    if not matching:
        raise ValueError(
            f"No TLE found for NORAD ID {norad}. "
            f"Available NORAD IDs: {sorted(set(r.norad for r in records))}"
        )

    # Separate into before/at and after start time
    before_or_at = [r for r in matching if r.epoch_dt_utc <= start_dt_utc]
    after = [r for r in matching if r.epoch_dt_utc > start_dt_utc]

    if before_or_at:
        # Select closest epoch not after start
        selected = max(before_or_at, key=lambda r: r.epoch_dt_utc)
        logger.info(
            f"Selected TLE for NORAD {norad} with epoch {selected.epoch_dt_utc} "
            f"({(start_dt_utc - selected.epoch_dt_utc).total_seconds() / 86400:.2f} days before start)"
        )
    else:
        # Fallback: select closest epoch after start with warning
        selected = min(after, key=lambda r: r.epoch_dt_utc)
        days_after = (selected.epoch_dt_utc - start_dt_utc).total_seconds() / 86400
        logger.warning(
            f"WARNING: No TLE found at or before start time for NORAD {norad}. "
            f"Using TLE with epoch {selected.epoch_dt_utc} "
            f"({days_after:.2f} days AFTER start). "
            f"Propagation accuracy may be degraded."
        )

    return selected
