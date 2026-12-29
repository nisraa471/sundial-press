#!/usr/bin/env python3
"""Make a printable cut-and-fold paper sundial (SVG) for a given place."""

import argparse
import datetime
import math
import re
import sys
from xml.sax.saxutils import escape

import sundial

PAPERS = {"a4": (210, 297), "letter": (215.9, 279.4)}  # millimetres
DIAL_Y, RADIUS = 101, 78
GNOMON_SIZE = 48  # longest of the gnomon's base and height
TAB = 8


def parse_offset(text):
    """Accept 2, -5, 5.5, +5:30 and return hours."""
    match = re.fullmatch(r"([+-]?)(\d{1,2})(?::([0-5]\d)|(\.\d+))?", text.strip())
    if not match:
        raise argparse.ArgumentTypeError(f"not a UTC offset: {text!r}")
    sign, hours, minutes, fraction = match.groups()
    value = int(hours) + int(minutes or 0) / 60 + float(fraction or 0)
    if value > 14:
        raise argparse.ArgumentTypeError("UTC offset must be within 14 hours")
    return -value if sign == "-" else value


def clock_corrections():
    """(date label, minutes to add to the dial) for the 1st and 15th of each month."""
    rows = []
    for month in range(1, 13):
        for day in (1, 15):
            date = datetime.date(2025, month, day)
            minutes = -sundial.equation_of_time(date.timetuple().tm_yday)
            rows.append((date.strftime("%b ") + str(day), round(minutes)))
    return rows


class Svg:
    """Just enough SVG writing for this page; one unit is one millimetre."""

    def __init__(self, width, height):
        self.size = (width, height)
        self.parts = []

    def line(self, a, b, width=0.25, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{a[0]:.3f}" y1="{a[1]:.3f}" x2="{b[0]:.3f}" y2="{b[1]:.3f}" '
            f'stroke="#222" stroke-width="{width}"{extra}/>'
        )

    def polygon(self, points, width=0.25):
        coords = " ".join(f"{x:.3f},{y:.3f}" for x, y in points)
        self.parts.append(
            f'<polygon points="{coords}" fill="none" stroke="#222" stroke-width="{width}"/>'
        )

    def circle(self, c, r, width=0.25, fill="none"):
        self.parts.append(
            f'<circle cx="{c[0]:.3f}" cy="{c[1]:.3f}" r="{r}" fill="{fill}" '
            f'stroke="#222" stroke-width="{width}"/>'
        )

    def text(self, at, content, size=3, anchor="middle", rotate=0, weight="normal"):
        turn = f' transform="rotate({rotate:.3f} {at[0]:.3f} {at[1]:.3f})"' if rotate else ""
        self.parts.append(
            f'<text x="{at[0]:.3f}" y="{at[1]:.3f}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}"{turn}>{escape(content)}</text>'
        )

    def render(self):
        w, h = self.size
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" '
            f'viewBox="0 0 {w} {h}" font-family="Georgia, serif" fill="#222">\n'
            f'<rect width="{w}" height="{h}" fill="#fff"/>\n'
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )


def polar(centre, radius, angle):
    """Point at a clockwise-from-up angle, in SVG coordinates (y grows down)."""
    a = math.radians(angle)
    return centre[0] + radius * math.sin(a), centre[1] - radius * math.cos(a)


def draw_dial(svg, centre, lat, correction):
    svg.circle(centre, RADIUS, 0.4)
    svg.circle(centre, 62)
    for minutes, angle in sundial.hour_marks(lat, correction):
        if minutes % 60 == 0:
            svg.line(polar(centre, 12, angle), polar(centre, 66, angle), 0.45)
            svg.text(polar(centre, 69, angle), str(minutes // 60), 5, rotate=angle)
        else:
            inner = 56 if minutes % 30 == 0 else 59
            svg.line(polar(centre, inner, angle), polar(centre, 62, angle), 0.2)
    # The gnomon sits on the true meridian, which is only the 12 line when the
    # dial shows solar time.
    svg.line(centre, polar(centre, gnomon_shape(lat)[0], 0), 0.3, "1.5 1")
    svg.circle(centre, 0.7, fill="#222")
    pole = "NORTH" if lat > 0 else "SOUTH"
    svg.text((centre[0], centre[1] - RADIUS - 2), f"\u2191 true {pole.lower()}", 3.5)


def gnomon_shape(lat):
    """(base, height) of the gnomon triangle; its slope equals the latitude."""
    a = math.radians(abs(lat))
    scale = GNOMON_SIZE / max(math.sin(a), math.cos(a))
    return scale * math.cos(a), scale * math.sin(a)


def gnomon_points(lat, toe):
    """Corners of the unfolded gnomon: two mirrored triangles sharing the style.

    The style (the shadow-casting fold) runs horizontally right from the toe.
    Returns toe, tip, lower heel and upper heel.
    """
    base, height = gnomon_shape(lat)
    a = math.radians(abs(lat))
    dx, dy = base * math.cos(a), base * math.sin(a)
    x, y = toe
    return toe, (x + math.hypot(base, height), y), (x + dx, y + dy), (x + dx, y - dy)


def draw_gnomon(svg, lat, toe):
    toe, tip, lower, upper = gnomon_points(lat, toe)
    svg.line(toe, tip, 0.25, "2 1")
    a = math.radians(abs(lat))
    for heel, side in ((lower, 1), (upper, -1)):
        svg.line(tip, heel, 0.4)
        svg.line(toe, heel, 0.25, "2 1")
        # Glue tab: a trapezoid standing on the base edge, pointing outwards.
        along = (math.cos(a), side * math.sin(a))
        out = (-math.sin(a), side * math.cos(a))
        p = (toe[0] + along[0] * 7 + out[0] * TAB, toe[1] + along[1] * 7 + out[1] * TAB)
        q = (heel[0] - along[0] * 5 + out[0] * TAB, heel[1] - along[1] * 5 + out[1] * TAB)
        svg.line(toe, p, 0.4)
        svg.line(p, q, 0.4)
        svg.line(q, heel, 0.4)
    svg.text((toe[0] - 2, toe[1] + 1), "toe", 2.6, "end")


def draw_notes(svg, lat, clock_time, top):
    pole = "north" if lat > 0 else "south"
    steps = [
        "1. Print at 100% scale on card and check the ruler below.",
        "2. Cut out the dial and the gnomon (solid outlines).",
        "3. Fold the gnomon in half on its long dashed line; glue.",
        "4. Fold the tabs outwards. Glue them to the dial with the",
        "    toe on the centre dot and the base on the dashed line.",
        f"5. Lay it level in the sun, arrow to true {pole}.",
    ]
    for i, step in enumerate(steps):
        svg.text((14, top + i * 4), step, 2.7, "start")
    y = top + 27
    target = "clock time" if clock_time else "mean solar time"
    svg.text((14, y), f"Minutes to add to the dial for {target}", 2.7, "start", weight="bold")
    for i, (label, minutes) in enumerate(clock_corrections()):
        x, row = 14 + (i // 6) * 23, y + 4.5 + (i % 6) * 3.8
        svg.text((x, row), label, 2.6, "start")
        svg.text((x + 17, row), f"{minutes:+d}" if minutes else "0", 2.6, "end")
    # 50 mm ruler, to prove the printer did not rescale the page.
    y += 30
    svg.line((14, y), (64, y), 0.3)
    for mm in range(0, 51, 10):
        svg.line((14 + mm, y - 1.5), (14 + mm, y), 0.3)
    svg.text((66, y), "50 mm", 2.6, "start")


def build_page(lat, correction=None, title="", paper="a4"):
    """Return the whole page as SVG text. correction=None means solar time."""
    sundial.check_latitude(lat)
    width, height = PAPERS[paper]
    svg = Svg(width, height)
    place = f"{abs(lat):g}\u00b0 {'N' if lat > 0 else 'S'}"
    svg.text((width / 2, 11), title or f"Sundial for {place}", 6)
    kind = "local solar time" if correction is None else "clock time"
    svg.text((width / 2, 16), f"latitude {place}, hour lines show {kind}", 3)
    draw_dial(svg, (width / 2, DIAL_Y), lat, correction or 0.0)
    draw_notes(svg, lat, correction is not None, DIAL_Y + RADIUS + 10)
    draw_gnomon(svg, lat, (width - 86, 228))
    return svg.render()


def angle_table(lat, correction=0.0):
    lines = ["time   angle from noon shadow (clockwise +)"]
    for minutes, angle in sundial.hour_marks(lat, correction, 60):
        lines.append(f"{minutes // 60:02d}:00  {angle:+8.2f}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lat", type=float, required=True, help="latitude, south negative")
    parser.add_argument("--lon", type=float, help="longitude, west negative")
    parser.add_argument(
        "--utc-offset", type=parse_offset, metavar="H",
        help="your clock's offset from UTC, e.g. 1, 5.5 or +5:30",
    )
    parser.add_argument("--title", default="", help="heading printed on the page")
    parser.add_argument("--paper", choices=sorted(PAPERS), default="a4")
    parser.add_argument("-o", "--output", default="sundial.svg", help="SVG file to write")
    parser.add_argument("--table", action="store_true",
                        help="print the hour-line angles instead of writing a file")
    args = parser.parse_args(argv)

    if (args.lon is None) != (args.utc_offset is None):
        parser.error("give --lon and --utc-offset together, or neither for solar time")
    correction = None
    if args.lon is not None:
        if not -180 <= args.lon <= 180:
            parser.error("longitude must be between -180 and 180")
        correction = sundial.longitude_correction(args.lon, args.utc_offset)
        if abs(correction) > 60:
            parser.error("that UTC offset is over 4 hours from solar time at that "
                         "longitude; check the signs (west is negative)")
    try:
        if args.table:
            sundial.check_latitude(args.lat)
            print(angle_table(args.lat, correction or 0.0))
            return 0
        page = build_page(args.lat, correction, args.title, args.paper)
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(page)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
