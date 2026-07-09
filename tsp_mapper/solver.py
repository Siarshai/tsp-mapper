"""Pure-Python computation API — no GUI dependency.

Example usage::

    from tsp_mapper.solver import compute
    from tsp_mapper.core.persistence import load_project_json

    project = load_project_json("map.json")
    result = compute(project, mode="round_trip")
    print(result.greedy.route, result.greedy.total_distance)
    print(result.exhaustive.route, result.exhaustive.total_distance)
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Union

from tsp_mapper.core.model import Project
from tsp_mapper.core.persistence import load_project_json
from tsp_mapper.core.distance import distance_matrix
from tsp_mapper.core.tsp import (
    TSPResult,
    gather_exhaustive,
    gather_greedy,
    shortest_path_between,
    solve_tsp,
)

log = logging.getLogger(__name__)

#: All supported computation modes.
MODES = (
    "round_trip",
    "open",
    "open_fixed",
    "shortest_path",
    "gather_loop",
    "gather_path",
    "gather_fixed",
)


@dataclass
class ComputeResult:
    """Holds greedy and exhaustive TSP results for a single computation run."""

    mode: str
    greedy: TSPResult
    exhaustive: TSPResult
    waypoint_names: list[str]

    def route_labels(self, result: TSPResult) -> list[str]:
        """Return human-readable waypoint labels for *result*'s route."""
        labels = []
        for idx in result.route:
            name = self.waypoint_names[idx] if idx < len(self.waypoint_names) else ""
            labels.append(name if name else f"W{idx + 1}")
        return labels


def compute(
    project: Union[Project, str, Path],
    mode: str | None = None,
) -> ComputeResult:
    """Run both greedy and exhaustive solvers on *project*.

    Parameters
    ----------
    project:
        A :class:`~tsp_mapper.core.model.Project` instance, or a path to a
        ``.json`` project file that will be loaded automatically.
    mode:
        TSP mode string.  One of :data:`MODES`.  If *None*, the mode stored in
        ``project.tsp.mode`` is used.

    Returns
    -------
    ComputeResult
        Dataclass with ``greedy`` and ``exhaustive`` :class:`~tsp_mapper.core.tsp.TSPResult`
        attributes plus helper methods for formatting routes.

    Raises
    ------
    ValueError
        If *mode* is not a recognised mode string.
    RuntimeError
        If the project has fewer than 2 waypoints.
    """
    if isinstance(project, (str, Path)):
        log.info("Loading project from %s", project)
        project = load_project_json(project)

    if mode is None:
        mode = project.tsp.mode

    if mode not in MODES:
        raise ValueError(f"Unknown mode {mode!r}. Must be one of: {', '.join(MODES)}")

    wps = project.waypoints
    if len(wps) < 2:
        raise RuntimeError("Project must have at least 2 waypoints.")

    n = len(wps)
    log.info("Computing TSP: mode=%s, waypoints=%d", mode, n)
    matrix = distance_matrix(project)
    waypoint_names = [wp.name for wp in wps]

    # Gather-point modes
    if mode in ("gather_loop", "gather_path", "gather_fixed"):
        wp_points_map = project.tsp.waypoint_points or {}
        pts_list = [wp_points_map.get(i, 100.0) for i in range(n)]
        threshold = project.tsp.gather_threshold
        greedy_result = gather_greedy(matrix, pts_list, threshold, mode)
        exhaustive_result = gather_exhaustive(matrix, pts_list, threshold, mode)
        log.info(
            "Gather results — greedy: %.4f, exhaustive: %.4f",
            greedy_result.total_distance,
            exhaustive_result.total_distance,
        )
        return ComputeResult(
            mode=mode,
            greedy=greedy_result,
            exhaustive=exhaustive_result,
            waypoint_names=waypoint_names,
        )

    # Shortest-path (Dijkstra, no visit-all requirement)
    if mode == "shortest_path":
        start, end = 0, n - 1
        sp = shortest_path_between(matrix, start=start, end=end)
        log.info("Shortest path: %.4f", sp.total_distance)
        # Return the same result for both slots; there is only one algorithm here.
        return ComputeResult(
            mode=mode,
            greedy=sp,
            exhaustive=sp,
            waypoint_names=waypoint_names,
        )

    # Standard TSP modes: round_trip, open, open_fixed
    if mode == "open":
        start, end = 0, None
    elif mode == "open_fixed":
        start, end = 0, n - 1
    else:  # round_trip
        start, end = 0, None

    greedy_result = solve_tsp(matrix, mode=mode, start=start, end=end, method="greedy")
    exhaustive_result = solve_tsp(matrix, mode=mode, start=start, end=end, method="exhaustive")
    log.info(
        "TSP results — greedy: %.4f, exhaustive: %.4f",
        greedy_result.total_distance,
        exhaustive_result.total_distance,
    )

    return ComputeResult(
        mode=mode,
        greedy=greedy_result,
        exhaustive=exhaustive_result,
        waypoint_names=waypoint_names,
    )
