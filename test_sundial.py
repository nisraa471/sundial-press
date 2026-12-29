import argparse
import contextlib
import io
import math
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

import sundial
import sundial_press as press


def traced_shadow(lat, declination, hour_angle):
    """Find the shadow direction the long way: project the gnomon's tip in 3D.

    Returns None when the sun is down. Axes are x east, y north, z up.
    """
    p, d, h = (math.radians(v) for v in (lat, declination, hour_angle))
    sun = (
        -math.cos(d) * math.sin(h),
        math.sin(d) * math.cos(p) - math.cos(d) * math.cos(h) * math.sin(p),
        math.sin(d) * math.sin(p) + math.cos(d) * math.cos(h) * math.cos(p),
    )
    if sun[2] < 0.02:
        return None
    sign = 1 if lat > 0 else -1  # the style points at whichever pole is up
    tip = (0, sign * math.cos(p), sign * math.sin(p))
    k = tip[2] / sun[2]
    east, north = tip[0] - k * sun[0], tip[1] - k * sun[1]
    # Clockwise from the noon shadow: north, or south below the equator.
    return math.degrees(math.atan2(sign * east, sign * north))


class GeometryTests(unittest.TestCase):
    def test_matches_ray_traced_shadow_in_every_season(self):
        checked = 0
        for lat in (-65, -34, -12, 12, 40, 52, 70):
            for declination in (-23.4, -10, 0, 10, 23.4):
                for hour_angle in range(-170, 180, 10):
                    expected = traced_shadow(lat, declination, hour_angle)
                    if expected is None:
                        continue
                    actual = sundial.shadow_angle(lat, hour_angle)
                    gap = (actual - expected + 180) % 360 - 180
                    self.assertAlmostEqual(gap, 0, places=6)
                    checked += 1
        self.assertGreater(checked, 300)

    def test_hours_run_backwards_in_the_south(self):
        self.assertGreater(sundial.shadow_angle(40, 30), 0)
        self.assertLess(sundial.shadow_angle(-40, 30), 0)

    def test_longest_day(self):
        self.assertAlmostEqual(sundial.longest_half_day(51.5) / 7.5, 16.4, delta=0.1)
        self.assertEqual(sundial.longest_half_day(70), 180)

    def test_longitude_correction_moves_noon(self):
        # 7.5 degrees west of the clock's meridian: solar noon is at 12:30.
        angles = dict(sundial.hour_marks(45, sundial.longitude_correction(7.5, 1)))
        self.assertAlmostEqual(angles[12 * 60 + 30], 0)

    def test_midnight_sun_lists_each_mark_once(self):
        for correction in (0, 11.3):
            marks = [m for m, _ in sundial.hour_marks(75, correction)]
            self.assertEqual(sorted(marks), list(range(0, 1440, 15)))

    def test_equation_of_time_landmarks(self):
        self.assertAlmostEqual(sundial.equation_of_time(42), -14.2, delta=1)
        self.assertAlmostEqual(sundial.equation_of_time(307), 16.4, delta=1)

    def test_unusable_latitudes_rejected(self):
        for lat in (0, 5, -85, float("nan")):
            with self.assertRaises(ValueError):
                sundial.hour_marks(lat)


class PageTests(unittest.TestCase):
    def test_gnomon_slope_is_latitude_and_halves_match(self):
        for lat in (12, 45, -70):
            toe, tip, low, high = press.gnomon_points(lat, (0, 0))
            base, height = press.gnomon_shape(lat)
            self.assertAlmostEqual(math.degrees(math.atan2(height, base)), abs(lat))
            for heel in (low, high):
                self.assertAlmostEqual(math.dist(toe, heel), base)
                self.assertAlmostEqual(math.dist(tip, heel), height)

    def test_everything_fits_on_the_page(self):
        for paper, (width, height) in press.PAPERS.items():
            for lat in (10, 30, 45, 60, 80, -45):
                root = ET.fromstring(press.build_page(lat, 3.0, "A & B <dial>", paper))
                for el in root.iter():
                    for key, value in el.attrib.items():
                        if key in ("x1", "x2", "x"):
                            self.assertTrue(5 <= float(value) <= width - 5)
                        if key in ("y1", "y2", "y"):
                            self.assertTrue(5 <= float(value) <= height - 5)

    def test_offsets(self):
        for text, hours in (("2", 2), ("-5", -5), ("+5:30", 5.5), ("-3:30", -3.5), ("5.75", 5.75)):
            self.assertAlmostEqual(press.parse_offset(text), hours)
        for text in ("abc", "5:75", "15", ""):
            with self.assertRaises(argparse.ArgumentTypeError):
                press.parse_offset(text)


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = press.main(list(args))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def test_writes_svg(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "dial.svg")
            code, _, _ = self.run_cli("--lat", "-33.9", "-o", path)
            self.assertEqual(code, 0)
            self.assertTrue(ET.parse(path).getroot().tag.endswith("svg"))

    def test_table(self):
        code, out, _ = self.run_cli("--lat", "45", "--table")
        self.assertEqual(code, 0)
        self.assertIn("12:00     +0.00", out)

    def test_bad_input(self):
        self.assertEqual(self.run_cli("--lat", "2")[0], 1)
        self.assertEqual(self.run_cli("--lat", "45", "--lon", "9")[0], 2)
        self.assertEqual(self.run_cli("--lat", "40", "--lon", "74", "--utc-offset", "-5")[0], 2)


if __name__ == "__main__":
    unittest.main()
