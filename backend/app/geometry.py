"""Pure-Python 2D geometry helpers for polygons and segments."""

from __future__ import annotations

import math
from typing import Iterable, Sequence

Point = tuple[float, float]
Polygon = list[Point]


def dist2(a: Point, b: Point) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return dx * dx + dy * dy


def polygon_bbox(polygon: Sequence[Point]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in polygon]
    ys = [p[1] for p in polygon]
    return min(xs), min(ys), max(xs), max(ys)


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Ray-cast point-in-polygon test (even-odd rule)."""
    x, y = point
    inside = False
    n = len(polygon)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def _orient(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Point, b: Point, c: Point, eps: float = 1e-9) -> bool:
    return (
        min(a[0], b[0]) - eps <= c[0] <= max(a[0], b[0]) + eps
        and min(a[1], b[1]) - eps <= c[1] <= max(a[1], b[1]) + eps
    )


def segments_intersect(
    a: Point, b: Point, c: Point, d: Point, eps: float = 1e-9
) -> Point | None:
    """Return intersection point of segments AB and CD, or None."""
    o1 = _orient(a, b, c)
    o2 = _orient(a, b, d)
    o3 = _orient(c, d, a)
    o4 = _orient(c, d, b)

    if abs(o1) < eps and _on_segment(a, b, c, eps):
        return c
    if abs(o2) < eps and _on_segment(a, b, d, eps):
        return d
    if abs(o3) < eps and _on_segment(c, d, a, eps):
        return a
    if abs(o4) < eps and _on_segment(c, d, b, eps):
        return b

    if (o1 * o2 < 0) and (o3 * o4 < 0):
        # Proper intersection via parametric form
        x1, y1 = a
        x2, y2 = b
        x3, y3 = c
        x4, y4 = d
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(denom) < eps:
            return None
        px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
        py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
        return (px, py)
    return None


def segment_hits_polygon(
    a: Point,
    b: Point,
    polygon: Sequence[Point],
    *,
    exclude_near_a: float = 1e-6,
) -> bool:
    """True if segment AB intersects any edge of the polygon (not at A)."""
    n = len(polygon)
    if n < 2:
        return False
    min_d2 = exclude_near_a * exclude_near_a
    for i in range(n):
        c = polygon[i]
        d = polygon[(i + 1) % n]
        hit = segments_intersect(a, b, c, d)
        if hit is None:
            continue
        if dist2(hit, a) <= min_d2:
            continue
        # Intersection must lie between A and B (strictly toward B)
        if dist2(hit, b) <= min_d2:
            continue
        return True
    return False


def aabb_intersects_segment(
    min_x: float,
    min_y: float,
    max_x: float,
    max_y: float,
    a: Point,
    b: Point,
) -> bool:
    """Cheap reject: does segment AB potentially hit the AABB?"""
    # Liang-Barsky style clip test
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    p = [-dx, dx, -dy, dy]
    q = [a[0] - min_x, max_x - a[0], a[1] - min_y, max_y - a[1]]
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-15:
            if qi < 0:
                return False
            continue
        t = qi / pi
        if pi < 0:
            if t > u2:
                return False
            if t > u1:
                u1 = t
        else:
            if t < u1:
                return False
            if t < u2:
                u2 = t
    return True


def make_rect(cx: float, cy: float, w: float, h: float) -> Polygon:
    hw, hh = w / 2.0, h / 2.0
    return [
        (cx - hw, cy - hh),
        (cx + hw, cy - hh),
        (cx + hw, cy + hh),
        (cx - hw, cy + hh),
    ]


def rotate_polygon(polygon: Sequence[Point], cx: float, cy: float, angle_rad: float) -> Polygon:
    """Rotate polygon vertices around (cx, cy) by angle_rad (CCW)."""
    if abs(angle_rad) < 1e-12:
        return [(float(x), float(y)) for x, y in polygon]
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    out: Polygon = []
    for x, y in polygon:
        dx, dy = x - cx, y - cy
        out.append((cx + dx * cos_a - dy * sin_a, cy + dx * sin_a + dy * cos_a))
    return out


def make_circle(cx: float, cy: float, r: float, segments: int = 24) -> Polygon:
    segs = max(8, segments)
    return [
        (
            cx + r * math.cos(2.0 * math.pi * i / segs),
            cy + r * math.sin(2.0 * math.pi * i / segs),
        )
        for i in range(segs)
    ]


def make_triangle(cx: float, cy: float, size: float) -> Polygon:
    # Equilateral-ish triangle centered at (cx, cy)
    h = size * math.sqrt(3) / 2.0
    return [
        (cx, cy - h * 2.0 / 3.0),
        (cx - size / 2.0, cy + h / 3.0),
        (cx + size / 2.0, cy + h / 3.0),
    ]


def convex_hull(points: Sequence[Point]) -> Polygon:
    """Andrew's monotone chain convex hull."""
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) <= 2:
        return list(pts)

    def cross(o: Point, a: Point, b: Point) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[Point] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)

    upper: list[Point] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)

    return lower[:-1] + upper[:-1]


def clip_polygon_to_polygon(subject: Sequence[Point], clip: Sequence[Point]) -> Polygon:
    """Sutherland–Hodgman clip of subject against convex clip polygon.

    For non-convex clip shapes this is approximate; circles/rects/triangles
    used in v1 are convex after generation.
    """
    if len(subject) < 3 or len(clip) < 3:
        return []

    def inside(p: Point, a: Point, b: Point) -> bool:
        return _orient(a, b, p) >= -1e-9

    def intersection(p1: Point, p2: Point, a: Point, b: Point) -> Point:
        hit = segments_intersect(p1, p2, a, b)
        if hit is not None:
            return hit
        # Fallback parametric
        x1, y1 = p1
        x2, y2 = p2
        x3, y3 = a
        x4, y4 = b
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(denom) < 1e-15:
            return p2
        px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
        py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
        return (px, py)

    output = list(subject)
    n = len(clip)
    for i in range(n):
        if not output:
            break
        input_list = output
        output = []
        a = clip[i]
        b = clip[(i + 1) % n]
        s = input_list[-1]
        for e in input_list:
            if inside(e, a, b):
                if not inside(s, a, b):
                    output.append(intersection(s, e, a, b))
                output.append(e)
            elif inside(s, a, b):
                output.append(intersection(s, e, a, b))
            s = e
    return output


def polygon_area(polygon: Sequence[Point]) -> float:
    if len(polygon) < 3:
        return 0.0
    area = 0.0
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) * 0.5


def unique_points(points: Iterable[Point], eps: float = 1e-6) -> list[Point]:
    out: list[Point] = []
    for p in points:
        if all(dist2(p, q) > eps * eps for q in out):
            out.append(p)
    return out


def clip_polygon_to_halfplane(
    subject: Sequence[Point],
    origin: Point,
    direction: Point,
    *,
    keep_left: bool = True,
) -> Polygon:
    """Sutherland–Hodgman clip against the half-plane beside a directed line."""
    if len(subject) < 3:
        return []
    dx, dy = direction
    if abs(dx) < 1e-15 and abs(dy) < 1e-15:
        return list(subject)

    def side(p: Point) -> float:
        # cross(direction, p - origin)
        return dx * (p[1] - origin[1]) - dy * (p[0] - origin[0])

    def inside(p: Point) -> bool:
        s = side(p)
        return s >= -1e-9 if keep_left else s <= 1e-9

    def intersection(p1: Point, p2: Point) -> Point:
        # origin + t * dir = p1 + u * (p2 - p1)
        ox, oy = origin
        bx, by = dx, dy
        cx, cy = p1
        ex, ey = p2[0] - p1[0], p2[1] - p1[1]
        # | bx  -ex | |t|   | cx-ox |
        # | by  -ey | |u| = | cy-oy |
        denom = bx * (-ey) - (-ex) * by  # = ex*by - ey*bx
        if abs(denom) < 1e-15:
            return p2
        u = (bx * (cy - oy) - by * (cx - ox)) / denom
        return (cx + u * ex, cy + u * ey)

    output: list[Point] = []
    s = subject[-1]
    for e in subject:
        if inside(e):
            if not inside(s):
                output.append(intersection(s, e))
            output.append(e)
        elif inside(s):
            output.append(intersection(s, e))
        s = e
    return output


def normalize_angle(a: float) -> float:
    return math.atan2(math.sin(a), math.cos(a))


def angle_from(origin: Point, point: Point) -> float:
    return math.atan2(point[1] - origin[1], point[0] - origin[0])


def ccw_delta(a: float, b: float) -> float:
    """CCW angular delta from a to b in [0, 2π)."""
    return (b - a) % (2.0 * math.pi)


def angle_on_ccw_arc(phi: float, theta0: float, theta1: float, eps: float = 1e-9) -> bool:
    """True if phi lies on the CCW arc from theta0 to theta1."""
    span = ccw_delta(theta0, theta1)
    if span <= eps:
        return abs(normalize_angle(phi - theta0)) <= eps
    return ccw_delta(theta0, phi) <= span + eps


def clip_polygon_to_wedge(
    subject: Sequence[Point],
    apex: Point,
    theta0: float,
    theta1: float,
    ref_angle: float,
) -> Polygon:
    """Clip polygon to the angular wedge from apex that contains ref_angle.

    Edges are the rays at theta0 and theta1. Uses half-plane clips when the
    containing arc span is ≤ π; otherwise clips the complementary small wedge
    away via an angle-predicate pass.
    """
    if len(subject) < 3:
        return []

    # Orient so CCW arc theta0→theta1 contains ref_angle
    if not angle_on_ccw_arc(ref_angle, theta0, theta1):
        theta0, theta1 = theta1, theta0
    span = ccw_delta(theta0, theta1)
    if span < 1e-6 or span > 2.0 * math.pi - 1e-6:
        return list(subject)

    d0 = (math.cos(theta0), math.sin(theta0))
    d1 = (math.cos(theta1), math.sin(theta1))

    if span <= math.pi + 1e-6:
        out = clip_polygon_to_halfplane(subject, apex, d0, keep_left=True)
        out = clip_polygon_to_halfplane(out, apex, d1, keep_left=False)
        return out

    # Large wedge (>π): keep the complement of the small opposite wedge
    # Small dark wedge is CCW from theta1 to theta0 (span < π).
    small0, small1 = theta1, theta0
    sd0 = (math.cos(small0), math.sin(small0))
    sd1 = (math.cos(small1), math.sin(small1))
    # Points inside the small wedge would be removed; clip subject to NOT that
    # by keeping left-of-small1 OR right-of-small0 — use angle predicate.
    return _clip_polygon_by_angle_arc(subject, apex, theta0, theta1)


def intersect_ray_with_segment(
    apex: Point, theta: float, a: Point, b: Point
) -> Point | None:
    dx, dy = math.cos(theta), math.sin(theta)
    ex, ey = b[0] - a[0], b[1] - a[1]
    # apex + t * d = a + u * (b-a), t >= 0, u in [0,1]
    denom = dx * ey - dy * ex
    if abs(denom) < 1e-12:
        return None
    ax, ay = a[0] - apex[0], a[1] - apex[1]
    t = (ax * ey - ay * ex) / denom
    u = (ax * dy - ay * dx) / denom
    if t < -1e-9 or u < -1e-9 or u > 1.0 + 1e-9:
        return None
    return (apex[0] + t * dx, apex[1] + t * dy)


def _clip_polygon_by_angle_arc(
    subject: Sequence[Point],
    apex: Point,
    theta0: float,
    theta1: float,
) -> Polygon:
    """Clip polygon to CCW arc [theta0, theta1] using ray crossings."""

    def inside(p: Point) -> bool:
        return angle_on_ccw_arc(angle_from(apex, p), theta0, theta1)

    def crossings(a: Point, b: Point) -> list[tuple[float, Point]]:
        hits: list[tuple[float, Point]] = []
        for theta in (theta0, theta1):
            hit = intersect_ray_with_segment(apex, theta, a, b)
            if hit is None:
                continue
            hits.append((math.sqrt(dist2(a, hit)), hit))
        hits.sort(key=lambda item: item[0])
        # Dedup
        out: list[tuple[float, Point]] = []
        for dist, hit in hits:
            if not out or dist2(hit, out[-1][1]) > 1e-12:
                out.append((dist, hit))
        return out

    if not subject:
        return []

    output: list[Point] = []
    s = subject[-1]
    for e in subject:
        s_in = inside(s)
        e_in = inside(e)
        hits = crossings(s, e)
        if s_in and e_in:
            # May exit and re-enter for large arcs; emit crossings then e
            for _, hit in hits:
                output.append(hit)
            output.append(e)
        elif s_in and not e_in:
            if hits:
                output.append(hits[0][1])
            else:
                output.append(e)
        elif not s_in and e_in:
            if hits:
                output.append(hits[-1][1])
            output.append(e)
        else:
            # both outside: keep interior segment if the edge crosses the arc
            if len(hits) >= 2:
                output.append(hits[0][1])
                output.append(hits[1][1])
            elif len(hits) == 1:
                # Ambiguous grazing — test midpoint
                mid = ((s[0] + e[0]) * 0.5, (s[1] + e[1]) * 0.5)
                if inside(mid):
                    output.append(hits[0][1])
        s = e

    return unique_points(output, eps=1e-9) if len(output) >= 3 else output
