"""Geometry of a horizontal sundial. No drawing happens in this module.

Angles going in and out are degrees. The hour angle H is 0 at solar noon,
negative in the morning, positive in the afternoon, and moves 15 degrees an hour.
"""

import math

OBLIQUITY = 23.44  # tilt of the Earth's axis, degrees
MIN_LATITUDE = 10  # nearer the equator the hour lines bunch up and are unusable
MAX_LATITUDE = 80


def check_latitude(lat):
    if not MIN_LATITUDE <= abs(lat) <= MAX_LATITUDE:
        raise ValueError(
            f"latitude must be between {MIN_LATITUDE} and {MAX_LATITUDE} degrees "
            "north or south; a horizontal dial works poorly elsewhere"
        )


def longitude_correction(lon, utc_offset):
    """Degrees the sun is ahead of (+) or behind (-) the clock's own meridian."""
    return lon - 15 * utc_offset


def shadow_angle(lat, hour_angle):
    """Direction of the shadow, clockwise from the direction of the noon shadow.

    Noon shadows point north in the northern hemisphere and south in the
    southern one, where the hours therefore run anticlockwise (negative angles).
    """
    h = math.radians(hour_angle)
    angle = math.degrees(
        math.atan2(math.sin(math.radians(abs(lat))) * math.sin(h), math.cos(h))
    )
    return angle if lat > 0 else -angle


def longest_half_day(lat):
    """Hour angle of sunset on the longest day of the year (180 = never sets)."""
    x = math.tan(math.radians(abs(lat))) * math.tan(math.radians(OBLIQUITY))
    return 180.0 if x >= 1 else math.degrees(math.acos(-x))


def hour_marks(lat, correction=0.0, step_minutes=15):
    """List (minutes after midnight, shadow angle) for all marks that can see sun."""
    check_latitude(lat)
    limit = longest_half_day(lat)
    marks = []
    # Search a day either side, since the correction can push marks past midnight.
    for minutes in range(-1440, 2880, step_minutes):
        hour_angle = (minutes - 720) / 4 + correction
        if -limit <= hour_angle <= limit and hour_angle > -180:
            marks.append((minutes % 1440, shadow_angle(lat, hour_angle)))
    return marks


def equation_of_time(day_of_year):
    """Minutes a sundial runs ahead of a clock (common approximation, ~1 min)."""
    b = math.radians(360 / 365 * (day_of_year - 81))
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
