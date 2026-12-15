"""Crop regions in world XY (metres). Each region answers the same four questions for an element footprint."""

from typing import Optional, Sequence, Tuple

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.validation import explain_validity

Box = Tuple[float, float, float, float]


def _fmt(value: float) -> str:
    return f"{value:g}"


class Region:
    def point_mask(self, points: np.ndarray) -> np.ndarray:
        """Boolean array, True for each (x, y) row that lies in the region (boundary included)."""
        raise NotImplementedError

    def touches_box(self, bounds: Box) -> bool:
        raise NotImplementedError

    def contains_box(self, bounds: Box) -> bool:
        raise NotImplementedError

    def describe(self) -> str:
        raise NotImplementedError


class BoundsRegion(Region):
    """Axis-aligned region; any side may be open (None). Used by `rect` and `bounds`."""

    def __init__(self, xmin=None, ymin=None, xmax=None, ymax=None):
        for axis, low, high in (("x", xmin, xmax), ("y", ymin, ymax)):
            if low is not None and high is not None and low > high:
                raise ValueError(f"--{axis}min ({_fmt(low)}) must not exceed --{axis}max ({_fmt(high)})")
        self.xmin, self.ymin, self.xmax, self.ymax = xmin, ymin, xmax, ymax

    def point_mask(self, points):
        mask = np.ones(len(points), dtype=bool)
        for column, low, high in ((0, self.xmin, self.xmax), (1, self.ymin, self.ymax)):
            if low is not None:
                mask &= points[:, column] >= low
            if high is not None:
                mask &= points[:, column] <= high
        return mask

    def touches_box(self, bounds):
        x0, y0, x1, y1 = bounds
        return (
            (self.xmin is None or x1 >= self.xmin)
            and (self.xmax is None or x0 <= self.xmax)
            and (self.ymin is None or y1 >= self.ymin)
            and (self.ymax is None or y0 <= self.ymax)
        )

    def contains_box(self, bounds):
        x0, y0, x1, y1 = bounds
        return (
            (self.xmin is None or x0 >= self.xmin)
            and (self.xmax is None or x1 <= self.xmax)
            and (self.ymin is None or y0 >= self.ymin)
            and (self.ymax is None or y1 <= self.ymax)
        )

    def describe(self):
        def side(value):
            return "open" if value is None else _fmt(value)

        return f"x {side(self.xmin)}..{side(self.xmax)}, y {side(self.ymin)}..{side(self.ymax)}"


class ShapelyRegion(Region):
    def __init__(self, geometry):
        self.geometry = geometry
        shapely.prepare(self.geometry)

    def point_mask(self, points):
        if len(points) == 0:
            return np.zeros(0, dtype=bool)
        return np.asarray(shapely.covers(self.geometry, shapely.points(points)), dtype=bool)

    def touches_box(self, bounds):
        return bool(self.geometry.intersects(box(*bounds)))

    def contains_box(self, bounds):
        return bool(self.geometry.covers(box(*bounds)))

    def describe(self):
        return self.label


class RadiusRegion(ShapelyRegion):
    """Disc around (x, y). The circle is approximated by a 256-gon (error well below a millimetre per metre)."""

    def __init__(self, x: float, y: float, radius: float):
        if radius <= 0:
            raise ValueError(f"--radius ({_fmt(radius)}) must be greater than 0")
        super().__init__(Point(x, y).buffer(radius, quad_segs=64))
        self.label = f"radius {_fmt(radius)} around ({_fmt(x)}, {_fmt(y)})"


class PolygonRegion(ShapelyRegion):
    """Arbitrary simple polygon given by its corner points (convex or concave)."""

    def __init__(self, points: Sequence[Tuple[float, float]]):
        if len(points) < 3:
            raise ValueError(f"a polygon needs at least 3 points, got {len(points)}")
        polygon = Polygon(points)
        if polygon.convex_hull.area == 0:
            raise ValueError("the polygon has no area (all points are on one line or identical)")
        if not polygon.is_valid:
            raise ValueError(f"the polygon is invalid: {explain_validity(polygon)}")
        super().__init__(polygon)
        self.label = f"polygon with {len(points)} points"


def box_of(points: np.ndarray) -> Optional[Box]:
    if len(points) == 0:
        return None
    return (
        float(points[:, 0].min()),
        float(points[:, 1].min()),
        float(points[:, 0].max()),
        float(points[:, 1].max()),
    )
