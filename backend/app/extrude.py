"""Extrude 2D footprints into vertical prisms (Z-up)."""

from __future__ import annotations

from dataclasses import dataclass

from .geometry import Point, Polygon
from .scene import Shape


Point3 = tuple[float, float, float]


@dataclass
class Prism:
    """Vertical prism: footprint on z=ground, top at z=ground+height."""

    shape_id: str
    footprint: Polygon
    height: float
    ground_z: float = 0.0

    @property
    def top_z(self) -> float:
        return self.ground_z + self.height

    def top_polygon(self) -> Polygon:
        return list(self.footprint)

    def top_vertices_3d(self) -> list[Point3]:
        z = self.top_z
        return [(x, y, z) for x, y in self.footprint]

    def base_vertices_3d(self) -> list[Point3]:
        z = self.ground_z
        return [(x, y, z) for x, y in self.footprint]


def extrude_shapes(shapes: list[Shape], *, ground_z: float = 0.0) -> list[Prism]:
    return [
        Prism(
            shape_id=s.id,
            footprint=list(s.polygon),
            height=max(1e-6, s.height),
            ground_z=ground_z,
        )
        for s in shapes
    ]
