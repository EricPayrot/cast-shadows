"""Parse SVG markup into scene dimensions and polygonal shapes."""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from .geometry import Point, Polygon, make_circle, polygon_area, polygon_bbox
from .scene import Shape


_SVG_NS = "http://www.w3.org/2000/svg"
_LENGTH_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(.*)$")


@dataclass
class ImportedSvg:
    width: float
    height: float
    shapes: list[Shape]


def _local(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1]
    return tag


def _parse_length(
    value: str | None,
    default: float = 0.0,
    *,
    percent_of: float | None = None,
) -> float:
    if value is None:
        return default
    text = value.strip()
    if not text:
        return default
    m = _LENGTH_RE.match(text)
    if not m:
        return default
    num = float(m.group(1))
    unit = (m.group(2) or "").strip().lower()
    if unit == "%" and percent_of is not None:
        return percent_of * num / 100.0
    if unit in ("", "px", "pt"):
        return num
    if unit == "in":
        return num * 96.0
    if unit == "cm":
        return num * 96.0 / 2.54
    if unit == "mm":
        return num * 96.0 / 25.4
    if unit == "%":
        # Without a reference, treat as literal (caller should pass percent_of)
        return num
    return num


def _parse_points(attr: str | None) -> list[Point]:
    if not attr:
        return []
    nums = [float(x) for x in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", attr)]
    pts: list[Point] = []
    for i in range(0, len(nums) - 1, 2):
        pts.append((nums[i], nums[i + 1]))
    return pts


def _identity() -> tuple[float, float, float, float, float, float]:
    return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _matmul(
    a: tuple[float, float, float, float, float, float],
    b: tuple[float, float, float, float, float, float],
) -> tuple[float, float, float, float, float, float]:
    a0, a1, a2, a3, a4, a5 = a
    b0, b1, b2, b3, b4, b5 = b
    return (
        a0 * b0 + a2 * b1,
        a1 * b0 + a3 * b1,
        a0 * b2 + a2 * b3,
        a1 * b2 + a3 * b3,
        a0 * b4 + a2 * b5 + a4,
        a1 * b4 + a3 * b5 + a5,
    )


def _parse_transform(transform: str | None) -> tuple[float, float, float, float, float, float]:
    if not transform:
        return _identity()
    matrix = _identity()
    for kind, args in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)", transform):
        nums = [float(x) for x in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", args)]
        kind = kind.lower()
        if kind == "matrix" and len(nums) >= 6:
            local = (nums[0], nums[1], nums[2], nums[3], nums[4], nums[5])
        elif kind == "translate":
            tx = nums[0] if nums else 0.0
            ty = nums[1] if len(nums) > 1 else 0.0
            local = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif kind == "scale":
            sx = nums[0] if nums else 1.0
            sy = nums[1] if len(nums) > 1 else sx
            local = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif kind == "rotate":
            ang = math.radians(nums[0] if nums else 0.0)
            cos_a, sin_a = math.cos(ang), math.sin(ang)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                local = _matmul(
                    (1.0, 0.0, 0.0, 1.0, cx, cy),
                    _matmul((cos_a, sin_a, -sin_a, cos_a, 0.0, 0.0), (1.0, 0.0, 0.0, 1.0, -cx, -cy)),
                )
            else:
                local = (cos_a, sin_a, -sin_a, cos_a, 0.0, 0.0)
        else:
            continue
        matrix = _matmul(matrix, local)
    return matrix


def _apply(matrix: tuple[float, float, float, float, float, float], p: Point) -> Point:
    a, b, c, d, e, f = matrix
    x, y = p
    return (a * x + c * y + e, b * x + d * y + f)


def _transform_poly(
    poly: Polygon, matrix: tuple[float, float, float, float, float, float]
) -> Polygon:
    return [_apply(matrix, p) for p in poly]


def _centroid(poly: Polygon) -> Point:
    if not poly:
        return (0.0, 0.0)
    return (
        sum(p[0] for p in poly) / len(poly),
        sum(p[1] for p in poly) / len(poly),
    )


def _path_to_polygon(d: str | None) -> Polygon:
    """Approximate SVG path `d` as a polygon (M/L/H/V/Z and simple C/Q samples)."""
    if not d:
        return []
    tokens = re.findall(
        r"[MmLlHhVvCcQqZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?",
        d.replace(",", " "),
    )
    if not tokens:
        return []

    pts: list[Point] = []
    i = 0
    cmd = "M"
    cx = cy = 0.0
    start_x = start_y = 0.0

    def read_num() -> float:
        nonlocal i
        val = float(tokens[i])
        i += 1
        return val

    while i < len(tokens):
        t = tokens[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                if pts and (pts[-1][0] != start_x or pts[-1][1] != start_y):
                    pts.append((start_x, start_y))
                cx, cy = start_x, start_y
            continue

        if cmd in "Mm":
            x, y = read_num(), read_num()
            if cmd == "m":
                x += cx
                y += cy
            cx, cy = x, y
            start_x, start_y = x, y
            pts.append((cx, cy))
            cmd = "l" if cmd == "m" else "L"
        elif cmd in "Ll":
            x, y = read_num(), read_num()
            if cmd == "l":
                x += cx
                y += cy
            cx, cy = x, y
            pts.append((cx, cy))
        elif cmd in "Hh":
            x = read_num()
            if cmd == "h":
                x += cx
            cx = x
            pts.append((cx, cy))
        elif cmd in "Vv":
            y = read_num()
            if cmd == "v":
                y += cy
            cy = y
            pts.append((cx, cy))
        elif cmd in "Cc":
            vals = [read_num() for _ in range(6)]
            if cmd == "c":
                vals = [
                    vals[0] + cx,
                    vals[1] + cy,
                    vals[2] + cx,
                    vals[3] + cy,
                    vals[4] + cx,
                    vals[5] + cy,
                ]
            x0, y0 = cx, cy
            x1, y1, x2, y2, x3, y3 = vals
            for s in range(1, 9):
                t = s / 8.0
                mt = 1.0 - t
                bx = (
                    mt**3 * x0
                    + 3 * mt**2 * t * x1
                    + 3 * mt * t**2 * x2
                    + t**3 * x3
                )
                by = (
                    mt**3 * y0
                    + 3 * mt**2 * t * y1
                    + 3 * mt * t**2 * y2
                    + t**3 * y3
                )
                pts.append((bx, by))
            cx, cy = x3, y3
        elif cmd in "Qq":
            vals = [read_num() for _ in range(4)]
            if cmd == "q":
                vals = [vals[0] + cx, vals[1] + cy, vals[2] + cx, vals[3] + cy]
            x0, y0 = cx, cy
            x1, y1, x2, y2 = vals
            for s in range(1, 7):
                t = s / 6.0
                mt = 1.0 - t
                bx = mt**2 * x0 + 2 * mt * t * x1 + t**2 * x2
                by = mt**2 * y0 + 2 * mt * t * y1 + t**2 * y2
                pts.append((bx, by))
            cx, cy = x2, y2
        else:
            # Unsupported command — skip one number if possible
            i += 1

    # Drop closing duplicate
    if len(pts) >= 2 and abs(pts[0][0] - pts[-1][0]) < 1e-9 and abs(pts[0][1] - pts[-1][1]) < 1e-9:
        pts = pts[:-1]
    return pts


def _svg_size(root: ET.Element) -> tuple[float, float]:
    view_box = root.get("viewBox") or root.get("viewbox")
    if view_box:
        parts = [float(x) for x in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", view_box)]
        if len(parts) >= 4:
            return max(parts[2], 1.0), max(parts[3], 1.0)

    width = _parse_length(root.get("width"), 0.0)
    height = _parse_length(root.get("height"), 0.0)
    if width > 0 and height > 0:
        return width, height
    return 800.0, 600.0


def _element_polygon(
    el: ET.Element,
    circle_segments: int,
    *,
    canvas_w: float = 0.0,
    canvas_h: float = 0.0,
) -> Polygon | None:
    tag = _local(el.tag).lower()
    if tag == "rect":
        x = _parse_length(el.get("x"), 0.0, percent_of=canvas_w)
        y = _parse_length(el.get("y"), 0.0, percent_of=canvas_h)
        w = _parse_length(el.get("width"), 0.0, percent_of=canvas_w)
        h = _parse_length(el.get("height"), 0.0, percent_of=canvas_h)
        if w <= 0 or h <= 0:
            return None
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if tag == "circle":
        cx = _parse_length(el.get("cx"), 0.0, percent_of=canvas_w)
        cy = _parse_length(el.get("cy"), 0.0, percent_of=canvas_h)
        r = _parse_length(el.get("r"), 0.0, percent_of=min(canvas_w, canvas_h))
        if r <= 0:
            return None
        return make_circle(cx, cy, r, circle_segments)
    if tag == "ellipse":
        cx = _parse_length(el.get("cx"), 0.0, percent_of=canvas_w)
        cy = _parse_length(el.get("cy"), 0.0, percent_of=canvas_h)
        rx = _parse_length(el.get("rx"), 0.0, percent_of=canvas_w)
        ry = _parse_length(el.get("ry"), 0.0, percent_of=canvas_h)
        if rx <= 0 or ry <= 0:
            return None
        segs = max(8, circle_segments)
        return [
            (cx + rx * math.cos(2 * math.pi * i / segs), cy + ry * math.sin(2 * math.pi * i / segs))
            for i in range(segs)
        ]
    if tag == "polygon":
        pts = _parse_points(el.get("points"))
        return pts if len(pts) >= 3 else None
    if tag == "polyline":
        pts = _parse_points(el.get("points"))
        return pts if len(pts) >= 3 else None
    if tag == "path":
        pts = _path_to_polygon(el.get("d"))
        return pts if len(pts) >= 3 else None
    if tag == "line":
        x1 = _parse_length(el.get("x1"), 0.0)
        y1 = _parse_length(el.get("y1"), 0.0)
        x2 = _parse_length(el.get("x2"), 0.0)
        y2 = _parse_length(el.get("y2"), 0.0)
        # Degenerate thin quad so it still participates as geometry
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        if L < 1e-6:
            return None
        nx, ny = -dy / L * 0.5, dx / L * 0.5
        return [
            (x1 + nx, y1 + ny),
            (x2 + nx, y2 + ny),
            (x2 - nx, y2 - ny),
            (x1 - nx, y1 - ny),
        ]
    return None


def _kind_for_tag(tag: str) -> str:
    tag = tag.lower()
    if tag == "rect":
        return "rect"
    if tag in ("circle", "ellipse"):
        return "circle"
    return "polygon"


def _is_scene_background(poly: Polygon, canvas_w: float, canvas_h: float) -> bool:
    """True for full-bleed / near-full-canvas shapes that are scene backdrop, not objects."""
    if canvas_w <= 0 or canvas_h <= 0 or len(poly) < 3:
        return False
    min_x, min_y, max_x, max_y = polygon_bbox(poly)
    bw = max_x - min_x
    bh = max_y - min_y
    canvas_area = canvas_w * canvas_h
    if canvas_area <= 0:
        return False

    # Covers nearly the full canvas extents
    covers_width = bw >= canvas_w * 0.92
    covers_height = bh >= canvas_h * 0.92
    starts_near_origin = min_x <= canvas_w * 0.05 and min_y <= canvas_h * 0.05
    area_ratio = polygon_area(poly) / canvas_area

    if covers_width and covers_height and area_ratio >= 0.85:
        return True
    if starts_near_origin and covers_width and covers_height and area_ratio >= 0.75:
        return True
    return False


def _looks_like_background_element(el: ET.Element) -> bool:
    """Heuristic from id/class/role attributes."""
    bits = " ".join(
        filter(
            None,
            [
                el.get("id"),
                el.get("class"),
                el.get("data-name"),
                el.get("{http://www.inkscape.org/namespaces/inkscape}label"),
            ],
        )
    ).lower()
    return any(
        key in bits
        for key in ("background", "backdrop", "canvas", "bg", "artboard")
    )


def parse_svg(svg_text: str, *, circle_segments: int = 24) -> ImportedSvg:
    text = svg_text.strip()
    if not text:
        raise ValueError("Empty SVG content")

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid SVG: {exc}") from exc

    if _local(root.tag).lower() != "svg":
        # Some files wrap svg; search
        svg_el = None
        for el in root.iter():
            if _local(el.tag).lower() == "svg":
                svg_el = el
                break
        if svg_el is None:
            raise ValueError("No <svg> root element found")
        root = svg_el

    width, height = _svg_size(root)
    shapes: list[Shape] = []
    idx = 0

    def walk(el: ET.Element, parent_matrix: tuple[float, float, float, float, float, float]) -> None:
        nonlocal idx
        tag = _local(el.tag).lower()
        matrix = _matmul(parent_matrix, _parse_transform(el.get("transform")))

        if tag in ("rect", "circle", "ellipse", "polygon", "polyline", "path", "line"):
            poly = _element_polygon(
                el, circle_segments, canvas_w=width, canvas_h=height
            )
            if poly and len(poly) >= 3:
                poly = _transform_poly(poly, matrix)
                # Skip full-scene backdrop geometry — it must not receive light
                # or act as an occluder for foreground objects.
                if _looks_like_background_element(el) or _is_scene_background(
                    poly, width, height
                ):
                    pass
                else:
                    center = _centroid(poly)
                    el_id = el.get("id") or f"s{idx}"
                    shapes.append(
                        Shape(
                            id=str(el_id),
                            kind=_kind_for_tag(tag),  # type: ignore[arg-type]
                            polygon=poly,
                            center=center,
                            meta={
                                "source": "svg",
                                "svg_tag": tag,
                                "svg_id": el.get("id"),
                            },
                        )
                    )
                    idx += 1

        if tag in ("svg", "g", "a"):
            for child in list(el):
                walk(child, matrix)

    walk(root, _identity())

    # Final pass: drop any remaining near-full-canvas shapes
    shapes = [
        s for s in shapes if not _is_scene_background(s.polygon, width, height)
    ]

    # Ensure unique ids
    seen: dict[str, int] = {}
    for shape in shapes:
        base = shape.id
        if base in seen:
            seen[base] += 1
            shape.id = f"{base}_{seen[base]}"
        else:
            seen[base] = 0

    if not shapes:
        raise ValueError(
            "No supported foreground shapes found in SVG "
            "(background-sized elements are ignored)"
        )

    return ImportedSvg(width=width, height=height, shapes=shapes)
