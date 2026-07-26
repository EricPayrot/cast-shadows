"""Grid-based 2D scene generation (footprints for extrusion)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

from .geometry import (
    Point,
    Polygon,
    make_circle,
    make_rect,
    make_triangle,
    rotate_polygon,
)
from .schemas import RenderRequest, RotationMode, ShapeKind


@dataclass
class Shape:
    id: str
    kind: ShapeKind
    polygon: Polygon
    center: Point
    height: float = 40.0
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class Light3D:
    x: float
    y: float
    z: float

    @property
    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    @property
    def xy(self) -> Point:
        return (self.x, self.y)


@dataclass
class Scene:
    width: float
    height: float
    light: Light3D
    shapes: list[Shape]
    camera_mode: str = "ortho_top"
    ground_z: float = 0.0


def _fit_rect_in_cell(cell_w: float, cell_h: float, aspect: float) -> tuple[float, float]:
    aspect = max(0.05, aspect)
    w_from_width = cell_w
    h_from_width = w_from_width / aspect
    if h_from_width <= cell_h + 1e-9:
        return w_from_width, h_from_width
    h = cell_h
    w = h * aspect
    return w, h


def _rotation_radians(
    mode: RotationMode,
    *,
    fixed_deg: float,
    cx: float,
    cy: float,
    canvas_w: float,
    canvas_h: float,
    light_xy: Point,
    rng: random.Random,
) -> float:
    if mode == "fixed":
        return math.radians(fixed_deg)
    if mode == "random":
        return rng.random() * 2.0 * math.pi
    if mode == "radial_center":
        return math.atan2(cy - canvas_h * 0.5, cx - canvas_w * 0.5)
    return math.atan2(cy - light_xy[1], cx - light_xy[0])


def _shape_height(params: RenderRequest, rng: random.Random, override: float | None = None) -> float:
    if override is not None and override > 0:
        base = override
    else:
        base = params.default_height
    if params.height_jitter > 0:
        base *= 1.0 - params.height_jitter * rng.random()
    return max(1.0, base)


def generate_grid(params: RenderRequest) -> Scene:
    types = list(params.shape_types) or ["rect"]
    rng = random.Random(params.shape_seed)
    light_xy = (params.light_x, params.light_y)

    cell_w = params.canvas_width / params.cols
    cell_h = params.canvas_height / params.rows
    scale_base = max(0.01, min(1.0, params.cell_scale))

    shapes: list[Shape] = []
    idx = 0
    for row in range(params.rows):
        for col in range(params.cols):
            kind = types[idx % len(types)]
            if rng.random() < 0.35:
                kind = rng.choice(types)

            cx = (col + 0.5) * cell_w
            cy = (row + 0.5) * cell_h

            box_w = max(4.0, cell_w * scale_base)
            box_h = max(4.0, cell_h * scale_base)
            jitter = 1.0 - params.size_jitter * rng.random()
            box_w *= jitter
            box_h *= jitter

            if kind == "rect":
                w, h = _fit_rect_in_cell(box_w, box_h, params.rect_aspect)
                polygon = make_rect(cx, cy, w, h)
            elif kind == "circle":
                r = 0.5 * min(box_w, box_h)
                w = h = 2.0 * r
                polygon = make_circle(cx, cy, r, params.circle_segments)
            else:
                size = min(box_w, box_h)
                w = h = size
                polygon = make_triangle(cx, cy, size)

            angle = _rotation_radians(
                params.rotation_mode,
                fixed_deg=params.rotation_deg,
                cx=cx,
                cy=cy,
                canvas_w=params.canvas_width,
                canvas_h=params.canvas_height,
                light_xy=light_xy,
                rng=rng,
            )
            if kind != "circle":
                polygon = rotate_polygon(polygon, cx, cy, angle)

            height = _shape_height(params, rng)
            shapes.append(
                Shape(
                    id=f"s{idx}",
                    kind=kind,
                    polygon=polygon,
                    center=(cx, cy),
                    height=height,
                    meta={
                        "col": col,
                        "row": row,
                        "width": w,
                        "height": h,
                        "rotation_deg": math.degrees(angle),
                        "cell_scale": scale_base,
                        "rect_aspect": params.rect_aspect,
                        "extrude_z": height,
                    },
                )
            )
            idx += 1

    return Scene(
        width=params.canvas_width,
        height=params.canvas_height,
        light=Light3D(params.light_x, params.light_y, params.light_z),
        shapes=shapes,
        camera_mode=params.camera_mode,
    )


def scene_from_imported(params: RenderRequest) -> Scene:
    """Build a scene from client/imported polygonal footprints."""
    from .svg_import import _is_scene_background

    rng = random.Random(params.shape_seed)
    imported = params.imported_shapes or []
    shapes: list[Shape] = []
    for item in imported:
        poly = [(float(x), float(y)) for x, y in item.polygon]
        if len(poly) < 3:
            continue
        if _is_scene_background(poly, params.canvas_width, params.canvas_height):
            continue
        if item.center and len(item.center) >= 2:
            center = (float(item.center[0]), float(item.center[1]))
        else:
            center = (
                sum(p[0] for p in poly) / len(poly),
                sum(p[1] for p in poly) / len(poly),
            )
        kind: ShapeKind = (
            item.kind if item.kind in ("rect", "circle", "triangle", "polygon") else "polygon"
        )
        height = _shape_height(params, rng, item.height)
        meta = dict(item.meta or {})
        meta["extrude_z"] = height
        shapes.append(
            Shape(
                id=item.id,
                kind=kind,
                polygon=poly,
                center=center,
                height=height,
                meta=meta,
            )
        )
    return Scene(
        width=params.canvas_width,
        height=params.canvas_height,
        light=Light3D(params.light_x, params.light_y, params.light_z),
        shapes=shapes,
        camera_mode=params.camera_mode,
    )
