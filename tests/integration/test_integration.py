"""Integration tests for TSP Mapper core logic.

Covers:
  ST11.2.1 — End-to-end: build project → commands → distance matrix → TSP solve
  ST11.2.2 — Save → load → recompute yields identical results
  ST11.2.3 — Undo/redo a full session returns to initial then final state
"""
from __future__ import annotations

import math
import pytest

from tsp_mapper.core.commands import (
    UndoStack,
    AddPolygonCommand,
    AddWaypointCommand,
    DeleteWaypointCommand,
    MoveWaypointCommand,
)
from tsp_mapper.core.distance import distance_matrix
from tsp_mapper.core.model import MapSpec, Polygon, Project, Waypoint
from tsp_mapper.core.persistence import load_project, projects_equal, save_project
from tsp_mapper.core.tsp import solve_tsp


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _snapshot(project: Project) -> dict:
    """Lightweight structural snapshot for equality checks."""
    return {
        "polygons": [(p.vertices, p.land_type_id) for p in project.polygons],
        "waypoints": [(w.x, w.y) for w in project.waypoints],
        "land_types": [lt.id for lt in project.land_types],
    }


# ---------------------------------------------------------------------------
# ST11.2.1 — End-to-end logic flow
# ---------------------------------------------------------------------------

class TestEndToEndFlow:
    """Build project → commands → distance matrix → solve TSP → assert."""

    def test_three_collinear_waypoints_round_trip(self):
        """Three collinear waypoints: greedy round-trip visits 0→1→2 (or 0→2→1)."""
        spec = MapSpec(width=500, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        stack = UndoStack()

        for i, (x, y) in enumerate([(0, 100), (200, 100), (400, 100)]):
            stack.push_and_execute(AddWaypointCommand(i, Waypoint(x=x, y=y)), project)

        assert len(project.waypoints) == 3

        matrix = distance_matrix(project, step_px=5.0)

        # Matrix must be 3×3, symmetric, zero-diagonal
        assert len(matrix) == 3
        for i in range(3):
            assert matrix[i][i] == 0.0
        for i in range(3):
            for j in range(3):
                assert abs(matrix[i][j] - matrix[j][i]) < 1e-9

        result = solve_tsp(matrix, mode="round_trip", start=0)

        # Route must visit all 3 nodes exactly once
        assert sorted(result.route) == [0, 1, 2]
        assert result.total_distance > 0

        # The optimal round-trip for 3 collinear nodes is 0→1→2→0 (distance 2× full span)
        # Greedy should produce that (total ≈ 2×40 units with step tolerance)
        assert result.total_distance < 200.0  # sanity upper bound

    def test_terrain_increases_effective_distance(self):
        """Adding high-cost terrain between waypoints increases the matrix entry."""
        spec = MapSpec(width=300, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        project.add_waypoint(0.0, 100.0)
        project.add_waypoint(300.0, 100.0)

        matrix_flat = distance_matrix(project, step_px=5.0)
        flat_dist = matrix_flat[0][1]

        lt = project.add_land_type("Mountain", multiplier=5.0)
        project.polygons.append(
            Polygon(
                vertices=[(100, 0), (200, 0), (200, 200), (100, 200)],
                land_type_id=lt.id,
            )
        )

        matrix_terrain = distance_matrix(project, step_px=5.0)
        terrain_dist = matrix_terrain[0][1]

        assert terrain_dist > flat_dist

    def test_open_mode_excludes_return_edge(self):
        """Open-path total distance ≤ round-trip total distance."""
        matrix = [
            [0.0, 10.0, 30.0],
            [10.0, 0.0, 10.0],
            [30.0, 10.0, 0.0],
        ]
        rt = solve_tsp(matrix, mode="round_trip", start=0)
        op = solve_tsp(matrix, mode="open", start=0)
        assert op.total_distance <= rt.total_distance

    def test_fixed_endpoints_mode(self):
        """open_fixed mode always starts at 0 and ends at the fixed endpoint."""
        matrix = [
            [0.0, 1.0, 5.0],
            [1.0, 0.0, 1.0],
            [5.0, 1.0, 0.0],
        ]
        result = solve_tsp(matrix, mode="open_fixed", start=0, end=2)
        assert result.route[0] == 0
        assert result.route[-1] == 2
        assert sorted(result.route) == [0, 1, 2]

    def test_commands_build_correct_project_state(self):
        """Project state after command sequence matches expectations."""
        spec = MapSpec(width=300, height=300)
        project = Project(map_spec=spec)
        stack = UndoStack()

        poly = Polygon(vertices=[(0, 0), (100, 0), (100, 100), (0, 100)])
        stack.push_and_execute(AddPolygonCommand(0, poly), project)

        for i, (x, y) in enumerate([(10, 10), (200, 10), (200, 200)]):
            stack.push_and_execute(AddWaypointCommand(i, Waypoint(x=x, y=y)), project)

        assert len(project.polygons) == 1
        assert len(project.waypoints) == 3
        assert project.waypoints[0].x == 10


# ---------------------------------------------------------------------------
# ST11.2.2 — Save → load → recompute yields identical results
# ---------------------------------------------------------------------------

class TestSaveLoadRecompute:

    def test_round_trip_equality(self, tmp_path, populated_project):
        """Saved and reloaded project passes projects_equal."""
        path = tmp_path / "project.pkl"
        save_project(populated_project, path)
        loaded = load_project(path)
        assert projects_equal(populated_project, loaded)

    def test_distance_matrix_unchanged_after_reload(self, tmp_path):
        """Distance matrices before and after save/load are element-wise equal."""
        spec = MapSpec(width=300, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        lt = project.add_land_type("Forest", multiplier=1.5)
        project.polygons.append(
            Polygon(
                vertices=[(0, 0), (150, 0), (150, 200), (0, 200)],
                land_type_id=lt.id,
            )
        )
        for x, y in [(50, 50), (250, 50), (250, 150)]:
            project.add_waypoint(float(x), float(y))

        matrix_before = distance_matrix(project, step_px=5.0)

        path = tmp_path / "project.pkl"
        save_project(project, path)
        loaded = load_project(path)

        matrix_after = distance_matrix(loaded, step_px=5.0)

        for i in range(3):
            for j in range(3):
                assert abs(matrix_before[i][j] - matrix_after[i][j]) < 1e-9

    def test_tsp_result_unchanged_after_reload(self, tmp_path):
        """TSP result (route + total distance) is identical after save/load/recompute."""
        spec = MapSpec(width=300, height=100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        for x, y in [(0, 50), (100, 50), (200, 50)]:
            project.add_waypoint(float(x), float(y))

        matrix_before = distance_matrix(project, step_px=5.0)
        result_before = solve_tsp(matrix_before, mode="round_trip", start=0)

        path = tmp_path / "project.pkl"
        save_project(project, path)
        loaded = load_project(path)

        matrix_after = distance_matrix(loaded, step_px=5.0)
        result_after = solve_tsp(matrix_after, mode="round_trip", start=0)

        assert result_before.route == result_after.route
        assert result_before.total_distance == pytest.approx(result_after.total_distance)


# ---------------------------------------------------------------------------
# ST11.2.3 — Undo/redo a full session
# ---------------------------------------------------------------------------

class TestUndoRedoSession:

    def test_undo_all_returns_to_initial(self):
        """Undo all commands in a session restores exact initial state."""
        spec = MapSpec(width=300, height=300)
        project = Project(map_spec=spec)
        stack = UndoStack()

        initial = _snapshot(project)

        # Build up state via commands
        poly = Polygon(vertices=[(0, 0), (100, 0), (100, 100)])
        stack.push_and_execute(AddPolygonCommand(0, poly), project)

        for i, (x, y) in enumerate([(10, 10), (200, 10), (200, 200)]):
            stack.push_and_execute(AddWaypointCommand(i, Waypoint(x=x, y=y)), project)

        stack.push_and_execute(MoveWaypointCommand(0, 10.0, 10.0, 50.0, 50.0), project)

        # Undo everything
        ops = 5
        for _ in range(ops):
            stack.undo(project)
        assert not stack.can_undo()

        assert _snapshot(project) == initial

    def test_redo_all_restores_final_state(self):
        """After undoing everything, redoing everything restores final state."""
        spec = MapSpec(width=300, height=300)
        project = Project(map_spec=spec)
        stack = UndoStack()

        for i, (x, y) in enumerate([(0, 0), (100, 0), (100, 100)]):
            stack.push_and_execute(AddWaypointCommand(i, Waypoint(x=x, y=y)), project)

        final = _snapshot(project)

        # Undo all
        while stack.can_undo():
            stack.undo(project)

        # Redo all
        while stack.can_redo():
            stack.redo(project)

        assert _snapshot(project) == final

    def test_delete_waypoint_undo_restores_order(self):
        """Deleting the middle waypoint then undoing preserves original order."""
        spec = MapSpec(width=300, height=200)
        project = Project(map_spec=spec)
        stack = UndoStack()

        coords = [(0.0, 0.0), (100.0, 0.0), (200.0, 0.0)]
        for i, (x, y) in enumerate(coords):
            stack.push_and_execute(AddWaypointCommand(i, Waypoint(x=x, y=y)), project)

        wp1 = project.waypoints[1]
        stack.push_and_execute(DeleteWaypointCommand(1, wp1), project)

        assert len(project.waypoints) == 2
        assert project.waypoints[0].x == 0.0
        assert project.waypoints[1].x == 200.0

        stack.undo(project)

        assert len(project.waypoints) == 3
        assert project.waypoints[1].x == 100.0

    def test_undo_redo_interleaved_with_tsp(self):
        """Undo/redo leaves distance matrix consistent with final project state."""
        spec = MapSpec(width=200, height=100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        stack = UndoStack()

        for i, (x, y) in enumerate([(0, 50), (100, 50)]):
            stack.push_and_execute(AddWaypointCommand(i, Waypoint(x=x, y=y)), project)

        stack.push_and_execute(
            AddWaypointCommand(2, Waypoint(x=200.0, y=50.0)), project
        )

        # Undo adding the third waypoint
        stack.undo(project)
        assert len(project.waypoints) == 2

        matrix_2 = distance_matrix(project, step_px=5.0)
        assert len(matrix_2) == 2

        # Redo
        stack.redo(project)
        assert len(project.waypoints) == 3

        matrix_3 = distance_matrix(project, step_px=5.0)
        assert len(matrix_3) == 3
