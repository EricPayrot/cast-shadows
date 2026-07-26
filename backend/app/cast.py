"""Cast hard shadows of extruded prisms onto the ground plane (z = ground_z)."""

from __future__ import annotations

from dataclasses import dataclass

from .extrude import Point3, Prism
from .geometry import Point, Polygon, convex_hull, polygon_area
from .scene import Light3D


@dataclass
class CastShadow:
    shape_id: str
    polygon: Polygon


def project_point_to_ground(
    point: Point3,
    light: Light3D,
    *,
    ground_z: float = 0.0,
) -> Point | None:
    """Project a 3D point through the light onto the ground plane.

    Ray: light → point → ground. Returns None if the ray never hits the plane
    in the forward direction (e.g. light at or below the point).
    """
    lx, ly, lz = light.as_tuple
    px, py, pz = point
    denom = pz - lz
    if abs(denom) < 1e-12:
        return None
    # lz + t*(pz - lz) = ground_z  →  t = (ground_z - lz) / (pz - lz)
    t = (ground_z - lz) / denom
    if t < 1e-9:
        # Intersection is behind the light or at the light
        return None
    return (lx + t * (px - lx), ly + t * (py - ly))


def cast_prism_shadow(
    prism: Prism,
    light: Light3D,
    *,
    ground_z: float = 0.0,
) -> CastShadow | None:
    """Hard cast shadow of a vertical prism onto the ground.

    Uses the convex hull of the footprint and the projected top face.
    Orthographic top view later draws this polygon in XY.
    """
    if light.z <= ground_z + 1e-9:
        return None

    projected: list[Point] = []
    for p3 in prism.top_vertices_3d():
        hit = project_point_to_ground(p3, light, ground_z=ground_z)
        if hit is not None:
            projected.append(hit)

    if len(projected) < 3:
        return None

    # Hull of base ∪ projected top covers the umbra for a vertical prism.
    hull = convex_hull(list(prism.footprint) + projected)
    if len(hull) < 3 or polygon_area(hull) <= 1e-6:
        return None
    return CastShadow(shape_id=prism.shape_id, polygon=hull)


def cast_shadows(
    prisms: list[Prism],
    light: Light3D,
    *,
    ground_z: float = 0.0,
) -> list[CastShadow]:
    out: list[CastShadow] = []
    for prism in prisms:
        shadow = cast_prism_shadow(prism, light, ground_z=ground_z)
        if shadow is not None:
            out.append(shadow)
    return out
