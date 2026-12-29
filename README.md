# sundial-press

Makes a paper sundial for wherever you are. Give it a latitude and it writes a
one-page SVG at true size: a dial, a fold-up gnomon (the part that casts the
shadow), assembly steps and a table for converting sundial time to clock time.

<img src="examples/edinburgh.svg" alt="Printable sundial page for Edinburgh" width="420">

## Requirements

Python 3.9 or newer. No packages to install.

```
git clone https://github.com/nisraa471/sundial-press.git
cd sundial-press
```

## Usage

A dial whose lines match your clock needs your longitude and UTC offset too:

```
python sundial_press.py --lat 55.95 --lon -3.19 --utc-offset 0 --title Edinburgh -o edinburgh.svg
```

Leave out `--lon` and `--utc-offset` for a traditional dial showing local solar
time, with 12 at solar noon:

```
python sundial_press.py --lat 55.95
```

Open the SVG in a browser, print it on thin card at **100% scale**, and check the
printed 50 mm ruler before cutting.

| Option | Meaning |
|---|---|
| `--lat` | Latitude in degrees, south negative (required) |
| `--lon` | Longitude in degrees, west negative |
| `--utc-offset` | Your clock's offset, such as `1`, `5.5` or `+5:30`. Write negative half hours as `--utc-offset=-3:30` |
| `--title` | Heading for the page |
| `--paper` | `a4` (default) or `letter` |
| `-o` | Output file, default `sundial.svg` |
| `--table` | Print the hour-line angles instead of writing a file |

For summer time, use the summer offset (one hour more).

## How it works

The gnomon's sloping edge is parallel to the Earth's axis, so its angle equals the
latitude and the shadow falls on the same line at a given hour all year. For an
hour angle `H` (15° per hour from solar noon) that line lies at

```
tan(angle) = sin(latitude) * tan(H)
```

South of the equator the dial faces the other way and the hours run
anticlockwise; see [`examples/sydney.svg`](examples/sydney.svg).

The sun also runs up to about 16 minutes fast or slow through the year. The table
on the page gives that correction, from an approximation good to about a minute.

## Limits

- Latitudes from 10° to 80°, north or south. Flat dials work poorly near the
  equator and the poles.
- The arrow must point to **true** north or south. A compass shows magnetic north,
  which can be several degrees off.

## Tests

```
python -m unittest
```

The hour-line formula is checked against an independent 3D projection of the
gnomon's shadow, across seasons and both hemispheres.

## License

MIT
