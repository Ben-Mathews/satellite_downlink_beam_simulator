"""Time array generation for simulation."""

from datetime import datetime, timezone
import numpy as np
from skyfield.api import load, Time


def build_timebase(
    start_dt_utc: datetime, stop_dt_utc: datetime, step_sec: float
) -> tuple[Time, np.ndarray]:
    """Generate simulation timebase.

    Creates time samples [start, start+dt, ..., stop] where stop is included
    only if it falls exactly on a step boundary.

    Args:
        start_dt_utc: Start time (UTC)
        stop_dt_utc: Stop time (UTC)
        step_sec: Time step in seconds

    Returns:
        Tuple of (skyfield_time, t_sec):
            - skyfield_time: Skyfield Time object for ephemeris queries
            - t_sec: Seconds from start as numpy array, shape (N,)

    Example:
        >>> start = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        >>> stop = datetime(2024, 1, 1, 0, 0, 10, tzinfo=timezone.utc)
        >>> t_sf, t_sec = build_timebase(start, stop, 5.0)
        >>> t_sec
        array([0., 5., 10.])
    """
    # Ensure times are timezone-aware (UTC)
    if start_dt_utc.tzinfo is None:
        start_dt_utc = start_dt_utc.replace(tzinfo=timezone.utc)
    if stop_dt_utc.tzinfo is None:
        stop_dt_utc = stop_dt_utc.replace(tzinfo=timezone.utc)

    duration_sec = (stop_dt_utc - start_dt_utc).total_seconds()

    # Generate seconds array: [0, step, 2*step, ..., stop_inclusive]
    n_steps = int(np.floor(duration_sec / step_sec)) + 1
    t_sec = np.arange(n_steps) * step_sec

    # Load Skyfield timescale
    ts = load.timescale()

    # Convert to Skyfield Time
    # Create array of datetime objects
    from datetime import timedelta
    dt_array = [start_dt_utc + timedelta(seconds=float(t)) for t in t_sec]
    t_sf = ts.from_datetimes(dt_array)

    return t_sf, t_sec
