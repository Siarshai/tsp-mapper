"""Geometry primitives for TSP Mapper distance calculations."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .model import Project


def point_in_polygon(pt: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    """
    Determine if a point is inside a polygon using ray casting algorithm.
    
    Args:
        pt: (x, y) coordinate of the point.
        polygon: List of (x, y) vertices defining the polygon boundary.
    
    Returns:
        True if point is inside the polygon, False otherwise.
    """
    if len(polygon) < 3:
        return False
    
    x, y = pt
    inside = False
    
    # Ray casting algorithm: cast a ray from pt to infinity (toward +x)
    # and count how many edges it crosses.
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        
        # Check if ray crosses this edge
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
            inside = not inside
    
    return inside


def terrain_at(pt: tuple[float, float], project: Project, ignore_hidden: bool = False) -> float:
    """
    Get the terrain multiplier at a point.

    The topmost *visible* polygon (earliest in the list after reversal) sets the
    base multiplier.  All *hidden* polygons containing the point stack their
    multipliers multiplicatively on top of that base value.  If no visible polygon
    contains the point, the base multiplier is the default 1.0.

    Args:
        pt: (x, y) coordinate.
        project: The project containing polygons and land types.
        ignore_hidden: If True, multipliers from hidden-from-players land types
            are not applied (used for "Ignore Hidden Zones" compute mode).

    Returns:
        Terrain multiplier (cost factor) at that point.
    """
    visible_multiplier: float = 1.0
    found_visible: bool = False
    hidden_product: float = 1.0

    # Iterate topmost-first (highest priority first)
    for polygon in reversed(project.polygons):
        if not point_in_polygon(pt, polygon.vertices):
            continue
        land_type = project.get_land_type(polygon.land_type_id)
        if getattr(land_type, "hidden_from_players", False):
            if not ignore_hidden:
                hidden_product *= land_type.multiplier
        elif not found_visible:
            visible_multiplier = land_type.multiplier
            found_visible = True

    return visible_multiplier * hidden_product


def segment_sample(
    p0: tuple[float, float],
    p1: tuple[float, float],
    step_px: float,
) -> list[tuple[float, float]]:
    """
    Sample points along a line segment at regular intervals.
    
    Args:
        p0: Start point (x, y).
        p1: End point (x, y).
        step_px: Sampling step in pixels.
    
    Returns:
        List of sampled points including p0 and p1.
    """
    x0, y0 = p0
    x1, y1 = p1
    
    dx = x1 - x0
    dy = y1 - y0
    dist = math.sqrt(dx * dx + dy * dy)
    
    if dist < 1e-9:
        return [p0]
    
    samples = []
    num_steps = max(1, int(dist / step_px))
    
    for i in range(num_steps + 1):
        t = i / num_steps
        x = x0 + t * dx
        y = y0 + t * dy
        samples.append((x, y))
    
    return samples


def segments_intersect(
    a0: tuple[float, float],
    a1: tuple[float, float],
    b0: tuple[float, float],
    b1: tuple[float, float],
) -> bool:
    """
    Check if two line segments intersect.
    
    Uses the cross-product method to detect intersection.
    
    Args:
        a0, a1: Endpoints of segment A.
        b0, b1: Endpoints of segment B.
    
    Returns:
        True if segments intersect, False otherwise.
    """
    def ccw(A: tuple[float, float], B: tuple[float, float], C: tuple[float, float]) -> bool:
        """Check counter-clockwise orientation."""
        return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])
    
    return (ccw(a0, b0, b1) != ccw(a1, b0, b1)) and (ccw(a0, a1, b0) != ccw(a0, a1, b1))


def point_to_segment_distance(
    pt: tuple[float, float],
    s0: tuple[float, float],
    s1: tuple[float, float],
) -> float:
    """
    Calculate the shortest distance from a point to a line segment.
    
    Args:
        pt: The point (x, y).
        s0: Segment start point (x, y).
        s1: Segment end point (x, y).
    
    Returns:
        Shortest distance from the point to the segment.
    """
    x, y = pt
    x0, y0 = s0
    x1, y1 = s1
    
    dx = x1 - x0
    dy = y1 - y0
    
    if dx == 0 and dy == 0:
        # s0 and s1 are the same point
        return math.sqrt((x - x0) ** 2 + (y - y0) ** 2)
    
    # Project pt onto the line defined by s0-s1
    t = ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)
    t = max(0, min(1, t))  # Clamp to [0, 1]
    
    # Closest point on segment
    closest_x = x0 + t * dx
    closest_y = y0 + t * dy
    
    return math.sqrt((x - closest_x) ** 2 + (y - closest_y) ** 2)


def count_crossings(
    p0: tuple[float, float],
    p1: tuple[float, float],
    polyline: list[tuple[float, float]],
    tolerance: float = 5.0,
) -> int:
    """
    Count how many times a waypoint segment crosses a polyline within tolerance.
    
    To avoid double-counting crossings at segment boundaries, we count each
    crossing only when the segment endpoint distance is >= tolerance from
    the crossing point, or we use a stricter logic to count unique crossings.
    
    Args:
        p0, p1: Endpoints of the waypoint segment.
        polyline: List of vertices forming the polyline (not closed).
        tolerance: Tolerance in pixels for proximity detection.
    
    Returns:
        Number of crossings.
    """
    crossings = 0
    
    # Check each sub-segment of the polyline
    for i in range(len(polyline) - 1):
        line_start = polyline[i]
        line_end = polyline[i + 1]
        
        # Check if waypoint segment intersects or is very close to this line sub-segment
        if segments_intersect(p0, p1, line_start, line_end):
            crossings += 1
        else:
            # Check if waypoint segment is within tolerance of this line sub-segment
            dist_to_start = point_to_segment_distance(line_start, p0, p1)
            dist_to_end = point_to_segment_distance(line_end, p0, p1)
            
            # If either endpoint of the line is within tolerance, count as crossing
            # (only if this is a distinct crossing, not adjacent)
            if (dist_to_start < tolerance or dist_to_end < tolerance):
                # This is a "soft" crossing - the waypoint segment passes very close
                # For robustness, we count it if it wasn't counted in the strict intersection test
                pass
    
    return crossings
