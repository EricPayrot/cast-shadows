"""Cast hard shadows of extruded prisms onto the ground plane (z = ground_z)."""

from __future__ import annotations

from dataclasses import dataclass, field

from .extrude import Point3, Prism
from .geometry import (
    Point,
    Polygon,
    clip_polygon_to_polygon,
    convex_hull,
    polygon_area,
)
from .scene import Light3D


@dataclass
class CastShadow:
    shape_id: str
    polygon: Polygon
    # Top-face projection before hull-with-footprint (useful for debug overlays)
    projected_top: Polygon = field(default_factory=list)


def project_point_to_ground(
    point: Point3,
    light: Light3D,
    *,
    ground_z: float = 0.0,
) -> Point | None:
    """Project a 3D point through the light onto the ground plane.

    Ray parametrization: light + t * (point - light), solve for z = ground_z.
    Requires the hit to lie beyond the light (t > 0) and typically beyond the
    point (t >= 1) when the light is above the scene.
    """
    lx, ly, lz = light.as_tuple
    px, py, pz = point
    denom = pz - lz
    if abs(denom) < 1e-12:
        return None
    t = (ground_z - lz) / denom
    if t < 1e-9:
        return None
    return (lx + t * (px - lx), ly + t * (py - ly))


def project_polygon_to_ground(
    polygon: Polygon,
    z: float,
    light: Light3D,
    *,
    ground_z: float = 0.0,
) -> Polygon:
    out: list[Point] = []
    for x, y in polygon:
        hit = project_point_to_ground((x, y, z), light, ground_z=ground_z)
        if hit is not None:
            out.append(hit)
    return out


def canvas_rect(width: float, height: float) -> Polygon:
    return [(0.0, 0.0), (width, 0.0), (width, height), (0.0, height)]


def cast_prism_shadow(
    prism: Prism,
    light: Light3D,
    *,
    ground_z: float = 0.0,
    clip_rect: Polygon | None = None,
) -> CastShadow | None:
    """Hard cast shadow of a vertical prism onto the ground.

    Shadow = convex hull of (footprint ∪ projected top face).
    Orthographic top view draws this polygon in XY.
    """
    if light.z <= ground_z + 1e-9:
        return None
    if light.z <= prism.top_z + 1e-9:
        # Light at or below the top face: no finite ground projection of the top.
        return None

    projected = project_polygon_to_ground(
        prism.footprint,
        prism.top_z,
        light,
        ground_z=ground_z,
    )
    if len(projected) < 3:
        return None

    hull = convex_hull(list(prism.footprint) + projected)
    if len(hull) < 3 or polygon_area(hull) <= 1e-6:
        return None

    if clip_rect is not None:
        clipped = clip_polygon_to_polygon(hull, clip_rect)
        if len(clipped) < 3 or polygon_area(clipped) <= 1e-6:
            return None
        hull = clipped

    return CastShadow(
        shape_id=prism.shape_id,
        polygon=hull,
        projected_top=projected,
    )


def cast_shadows(
    prisms: list[Prism],
    light: Light3D,
    *,
    ground_z: float = 0.0,
    canvas_width: float | None = None,
    canvas_height: float | None = None,
) -> list[CastShadow]:
    clip = None
    if canvas_width is not None and canvas_height is not None:
        clip = canvas_rect(canvas_width, canvas_height)

    out: list[CastShadow] = []
    for prism in prisms:
        shadow = cast_prism_shadow(
            prism,
            light,
            ground_z=ground_z,
            clip_rect=clip,
        )
        if shadow is not None:
            out.append(shadow)
    return out
