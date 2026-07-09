"""Effective-distance engine for TSP Mapper."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from .geometry import segment_sample, terrain_at, count_crossings

if TYPE_CHECKING:
    from .model import Project


def effective_distance(
    p0: tuple[float, float],
    p1: tuple[float, float],
    project: Project,
    step_px: float = 1.0,
    ignore_hidden: bool = False,
) -> float:
    """
    Calculate effective distance between two points.
    
    Effective distance = line integral of terrain multiplier * ds + crossing overheads.
    
    The calculation works as follows:
    1. Sample points along the segment at step_px intervals.
    2. For each sample point, get the terrain multiplier.
    3. Integrate multiplier * ds (Euclidean distance between samples).
    4. Add per-crossing overhead for each line type crossed.
    
    Args:
        p0: Start point (x, y).
        p1: End point (x, y).
        project: Project containing terrain polygons and line crossings.
        step_px: Sampling step in pixels (default 1.0 for accuracy).
    
    Returns:
        Effective distance in terrain units.
    """
    # Sample points along the segment
    samples = segment_sample(p0, p1, step_px)
    
    # Integrate terrain * distance
    terrain_cost = 0.0
    for i in range(len(samples) - 1):
        s0 = samples[i]
        s1 = samples[i + 1]
        
        # Get terrain multiplier at midpoint of this sub-segment
        mid_x = (s0[0] + s1[0]) / 2
        mid_y = (s0[1] + s1[1]) / 2
        multiplier = terrain_at((mid_x, mid_y), project, ignore_hidden=ignore_hidden)
        
        # Euclidean distance of this sub-segment
        dx = s1[0] - s0[0]
        dy = s1[1] - s0[1]
        ds = math.sqrt(dx * dx + dy * dy)
        
        # Convert px to terrain units
        ds_units = project.map_spec.to_units(ds)
        
        terrain_cost += multiplier * ds_units
    
    # Add line-crossing overheads
    crossing_cost = 0.0
    for line in project.lines:
        line_type = project.get_line_type(line.line_type_id)
        if line_type is None:
            continue
        # Skip hidden line-type overheads when ignore_hidden is set
        if ignore_hidden and getattr(line_type, "hidden_from_players", False):
            continue
        # Count crossings of this line
        crossings = count_crossings(p0, p1, line.vertices, project.crossing_tolerance)
        crossing_cost += crossings * line_type.overhead
    
    return terrain_cost + crossing_cost


def distance_matrix(project: Project, step_px: float = 1.0, ignore_hidden: bool = False) -> list[list[float]]:
    """
    Compute the symmetric distance matrix for all waypoints.
    
    The matrix is:
    - Symmetric: dist[i][j] == dist[j][i]
    - Zero diagonal: dist[i][i] == 0.0
    - N x N where N = number of waypoints
    
    Args:
        project: Project containing waypoints and terrain.
        step_px: Sampling step in pixels for distance calculation.
    
    Returns:
        2D list (N x N) of effective distances.
    """
    n = len(project.waypoints)
    matrix = [[0.0] * n for _ in range(n)]
    
    overrides = getattr(project, "distance_overrides", {}) or {}

    for i in range(n):
        for j in range(i + 1, n):
            key = (i, j)
            if key in overrides:
                dist = overrides[key]
            else:
                wp_i = project.waypoints[i]
                wp_j = project.waypoints[j]
                p0 = (wp_i.x, wp_i.y)
                p1 = (wp_j.x, wp_j.y)
                dist = effective_distance(p0, p1, project, step_px, ignore_hidden=ignore_hidden)

            # Symmetric: both [i][j] and [j][i] get the same distance
            matrix[i][j] = dist
            matrix[j][i] = dist
    
    # Diagonal is already 0.0 (initialized)
    
    return matrix
