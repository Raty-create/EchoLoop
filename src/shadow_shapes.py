"""Render-only silhouettes for actors and raised scenery."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

from systems.collision import AABB, centered_bounds


Point = tuple[float, float]
Polygon = tuple[Point, ...]


def project_point(x: float, y: float, height: float,
                  source_x: float, source_y: float, source_height: float) -> Point:
    stretch = source_height / max(source_height / 1000, source_height - height)
    return source_x + (x - source_x) * stretch, source_y + (y - source_y) * stretch


@dataclass(frozen=True)
class ActorShadow:
    x: float
    y: float
    scale: float
    step: Point
    reaching: bool = False

    # A head with a short neck, then shoulders and a tapered coat.
    HEAD = ((-2.8, 23), (-5.6, 25), (-7.1, 29), (-6.3, 33), (-3.8, 35),
            (3.8, 35), (6.3, 33), (7.1, 29), (5.6, 25), (2.8, 23))
    BODY = ((-4.5, 10), (-6.0, 13), (-7.2, 20), (-5.5, 24), (5.5, 24),
            (7.2, 20), (6.0, 13), (4.5, 10))

    @property
    def bounds(self) -> AABB:
        radius = 11 * self.scale
        return centered_bounds(self.x, self.y, radius, radius)

    def shadow_polygons(self, source_x: float, source_y: float, source_height: float) -> tuple[Polygon, ...]:
        dx, dy = self.x - source_x, self.y - source_y
        length = hypot(dx, dy)
        side_x, side_y = (-dy / length, dx / length) if length else (1.0, 0.0)

        def project(outline: Polygon, foot_x: float = 0.0, foot_y: float = 0.0) -> Polygon:
            result = []
            for across, height in outline:
                lean = max(0, 1 - height / 13)
                x = self.x + across * side_x * self.scale + foot_x * lean
                y = self.y + across * side_y * self.scale + foot_y * lean
                result.append(project_point(x, y, height * self.scale, source_x, source_y, source_height))
            return tuple(result)

        polygons = [project(self.HEAD), project(self.BODY)]
        for side in (-1, 1):
            leg = ((side * 2.8 - 1.7, 0), (side * 2.8 + 1.7, 0),
                   (side * 2.1 + 2.15, 13), (side * 2.1 - 2.15, 13))
            polygons.append(project(leg, self.step[0] * side, self.step[1] * side))
        if self.reaching:
            polygons.append(project(((4, 18), (9.5, 16), (10.5, 18), (6.0, 21))))
        return tuple(polygons)


@dataclass(frozen=True)
class PlanarShadow:
    outlines: tuple[Polygon, ...]
    bounds: AABB
    height: float

    def shadow_polygons(self, source_x: float, source_y: float, source_height: float) -> tuple[Polygon, ...]:
        return tuple(
            tuple(project_point(x, y, self.height, source_x, source_y, source_height) for x, y in outline)
            for outline in self.outlines
        )
