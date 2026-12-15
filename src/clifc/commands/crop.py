import re
from pathlib import Path

import click

from clifc.services.crop_regions import BoundsRegion, PolygonRegion, RadiusRegion
from clifc.services.crop_service import FOOTPRINT_MODES, INCLUDE_MODES, CropService

VALUE_OPTIONS = {"-o", "--output_file", "--include", "--footprint"}
FLAG_OPTIONS = {"-v", "--verbose"}


def parse_xy(text: str, what: str) -> tuple:
    parts = [p for p in re.split(r"[,;\s]+", text.strip()) if p]
    try:
        if len(parts) != 2:
            raise ValueError
        return float(parts[0]), float(parts[1])
    except ValueError:
        raise click.UsageError(f'Invalid {what} "{text}": expected two numbers like "X,Y" or "X Y".') from None


class CropGroup(click.Group):
    """Keeps the deprecated `crop FILE "X1 Y1" "X2 Y2"` form working by routing it to `crop rect`."""

    def parse_args(self, ctx, args):
        if args and not args[0].startswith("-") and args[0] not in self.commands:
            args = self.legacy_to_rect(args)
        return super().parse_args(ctx, args)

    def legacy_to_rect(self, args):
        positionals, options = [], []
        tokens = iter(args)
        for token in tokens:
            if token in VALUE_OPTIONS:
                options += [token, next(tokens, "")]
            elif token in FLAG_OPTIONS or (token.startswith("--") and "=" in token):
                options.append(token)
            else:
                positionals.append(token)
        if len(positionals) != 3:
            return args
        input_file, p1, p2 = positionals
        (x1, y1), (x2, y2) = parse_xy(p1, "point P1"), parse_xy(p2, "point P2")
        click.echo('Deprecated: use "clifc crop rect FILE --xmin .. --ymin .. --xmax .. --ymax .."', err=True)
        return [
            "rect", input_file,
            f"--xmin={min(x1, x2)!r}", f"--ymin={min(y1, y2)!r}",
            f"--xmax={max(x1, x2)!r}", f"--ymax={max(y1, y2)!r}",
            *options,
        ]  # fmt: skip


def common_options(func):
    options = [
        click.argument("input_file"),
        click.option("-o", "--output_file", default=None, help="Output IFC file (default: <name>_cropped.ifc)."),
        click.option(
            "--include", type=click.Choice(INCLUDE_MODES), default="touching", show_default=True,
            help="touching: keep elements that touch the region. inside: keep only elements fully inside.",
        ),
        click.option(
            "--footprint", type=click.Choice(FOOTPRINT_MODES), default="bounds", show_default=True,
            help=(
                "bounds: judge each element by its full XY bounding rectangle. "
                "vertex: judge by its vertices (touching = any inside, inside = all inside); "
                "an element spanning the region without a vertex inside it is not touching."
            ),
        ),
        click.option("-v", "--verbose", is_flag=True, help="Enable verbose output."),
    ]  # fmt: skip
    for option in reversed(options):
        func = option(func)
    return func


def run(region_factory, input_file, output_file, include, footprint, verbose):
    try:
        region = region_factory()
    except ValueError as error:
        raise click.UsageError(str(error)) from None
    CropService().crop_file(
        input_file, region, output_file=output_file, include=include, footprint=footprint, verbose=verbose
    )


@click.group(cls=CropGroup)
def crop():
    """
    Crop an IFC file to a region. Elements outside the region are removed.

    Coordinates are world coordinates in metres (the map CRS when the model has an IfcMapConversion).
    Use a negative value as --xmin=-5 or --xmin -5.
    """


@crop.command()
@click.option("--xmin", type=float, required=True)
@click.option("--ymin", type=float, required=True)
@click.option("--xmax", type=float, required=True)
@click.option("--ymax", type=float, required=True)
@common_options
def rect(xmin, ymin, xmax, ymax, input_file, output_file, include, footprint, verbose):
    """Keep elements in the rectangle XMIN..XMAX, YMIN..YMAX."""
    run(lambda: BoundsRegion(xmin, ymin, xmax, ymax), input_file, output_file, include, footprint, verbose)


@crop.command()
@click.option("--xmin", type=float, default=None)
@click.option("--ymin", type=float, default=None)
@click.option("--xmax", type=float, default=None)
@click.option("--ymax", type=float, default=None)
@common_options
def bounds(xmin, ymin, xmax, ymax, input_file, output_file, include, footprint, verbose):
    """
    Like rect, but every bound is optional (at least one). Missing bounds are open.

        clifc crop bounds model.ifc --ymin 10000    # remove everything below y = 10000
    """
    if all(v is None for v in (xmin, ymin, xmax, ymax)):
        raise click.UsageError("Nothing to crop: give at least one of --xmin, --ymin, --xmax, --ymax.")
    run(lambda: BoundsRegion(xmin, ymin, xmax, ymax), input_file, output_file, include, footprint, verbose)


@crop.command()
@click.option("--x", type=float, required=True, help="Centre X.")
@click.option("--y", type=float, required=True, help="Centre Y.")
@click.option("--radius", type=float, required=True, help="Maximum distance from the centre.")
@common_options
def radius(x, y, radius, input_file, output_file, include, footprint, verbose):
    """Keep elements within RADIUS of the point X, Y."""
    run(lambda: RadiusRegion(x, y, radius), input_file, output_file, include, footprint, verbose)


def read_points_file(path: str) -> list:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [parse_xy(line, "point") for line in (ln.strip() for ln in lines) if line and not line.startswith("#")]


@crop.command()
@click.option("--point", "points", multiple=True, help='Polygon corner "X,Y". Repeat for each corner, in order.')
@click.option(
    "--points-file", type=click.Path(exists=True, dir_okay=False),
    help="Text file with one X,Y corner per line (blank lines and # comments ignored).",
)  # fmt: skip
@common_options
def polygon(points, points_file, input_file, output_file, include, footprint, verbose):
    """
    Keep elements within a polygon. The polygon closes automatically; concave shapes are allowed.

        clifc crop polygon model.ifc --point "0,0" --point "50,0" --point "25,40"
    """
    if points and points_file:
        raise click.UsageError("Use either --point or --points-file, not both.")
    if not points and not points_file:
        raise click.UsageError("Give the polygon corners with --point (at least 3) or --points-file.")
    corners = read_points_file(points_file) if points_file else [parse_xy(p, "--point") for p in points]
    run(lambda: PolygonRegion(corners), input_file, output_file, include, footprint, verbose)
