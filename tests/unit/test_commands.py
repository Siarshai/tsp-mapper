"""Tests for undo/redo command system."""
import pytest
from copy import deepcopy
from dataclasses import dataclass, asdict

from tsp_mapper.core.commands import (
    UndoStack,
    AddPolygonCommand,
    DeletePolygonCommand,
    MovePolygonCommand,
    AddWaypointCommand,
    MoveWaypointCommand,
    DeleteWaypointCommand,
    AddLandTypeCommand,
    DeleteLandTypeCommand,
    SetCrossingToleranceCommand,
)
from tsp_mapper.core.model import (
    Project,
    MapSpec,
    Polygon,
    Waypoint,
    LandType,
    FillPattern,
    DEFAULT_LAND_TYPE_ID,
)


def project_snapshot(project: Project) -> dict:
    """Create a snapshot of a project for equality comparison."""
    return {
        "map_spec": asdict(project.map_spec),
        "polygons": [(p.vertices, p.land_type_id) for p in project.polygons],
        "lines": [(l.vertices, l.line_type_id) for l in project.lines],
        "waypoints": [(w.x, w.y) for w in project.waypoints],
        "land_types": [(lt.id, lt.name, lt.multiplier) for lt in project.land_types],
        "crossing_tolerance": project.crossing_tolerance,
    }


class TestUndoStack:
    """Tests for the UndoStack container."""
    
    def test_push_and_execute(self):
        """Push and execute a command."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        initial_snap = project_snapshot(project)
        
        # Add a waypoint
        wp = Waypoint(x=50, y=50)
        cmd = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        # Project should be modified
        modified_snap = project_snapshot(project)
        assert initial_snap != modified_snap
        assert len(project.waypoints) == 1
    
    def test_can_undo_redo(self):
        """Check can_undo and can_redo states."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        assert not stack.can_undo()
        assert not stack.can_redo()
        
        wp = Waypoint(x=50, y=50)
        cmd = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        assert stack.can_undo()
        assert not stack.can_redo()
        
        stack.undo(project)
        
        assert not stack.can_undo()
        assert stack.can_redo()
    
    def test_undo_restore_state(self):
        """Undo restores the previous state."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        initial_snap = project_snapshot(project)
        
        wp = Waypoint(x=50, y=50)
        cmd = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        assert len(project.waypoints) == 1
        
        result = stack.undo(project)
        assert result
        assert len(project.waypoints) == 0
        
        after_undo = project_snapshot(project)
        assert initial_snap == after_undo
    
    def test_redo_restores_change(self):
        """Redo restores the change."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        wp = Waypoint(x=50, y=50)
        cmd = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        modified_snap = project_snapshot(project)
        
        stack.undo(project)
        assert len(project.waypoints) == 0
        
        result = stack.redo(project)
        assert result
        
        after_redo = project_snapshot(project)
        assert modified_snap == after_redo
    
    def test_undo_empty_stack(self):
        """Undo on empty stack returns False."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        result = stack.undo(project)
        assert not result
    
    def test_redo_empty_stack(self):
        """Redo on empty stack returns False."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        result = stack.redo(project)
        assert not result
    
    def test_new_push_clears_redo(self):
        """Pushing a new command clears the redo stack."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        wp1 = Waypoint(x=50, y=50)
        cmd1 = AddWaypointCommand(0, wp1)
        stack.push_and_execute(cmd1, project)
        
        wp2 = Waypoint(x=60, y=60)
        cmd2 = AddWaypointCommand(1, wp2)
        stack.push_and_execute(cmd2, project)
        
        # Undo once
        stack.undo(project)
        assert stack.can_redo()
        
        # Push new command (should clear redo)
        wp3 = Waypoint(x=70, y=70)
        cmd3 = AddWaypointCommand(1, wp3)
        stack.push_and_execute(cmd3, project)
        
        assert not stack.can_redo()
        assert len(project.waypoints) == 2
    
    def test_max_depth_trim(self):
        """UndoStack respects max_depth."""
        stack = UndoStack(max_depth=3)
        project = Project(map_spec=MapSpec(100, 100))
        
        # Push 5 commands
        for i in range(5):
            wp = Waypoint(x=float(i), y=float(i))
            cmd = AddWaypointCommand(i, wp)
            stack.push_and_execute(cmd, project)
        
        assert len(project.waypoints) == 5
        
        # Undo multiple times; should only be able to undo 3 (max_depth)
        for _ in range(3):
            assert stack.undo(project)
        
        # Fourth undo should fail
        assert not stack.undo(project)
    
    def test_clear(self):
        """Clear wipes undo and redo stacks."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        wp = Waypoint(x=50, y=50)
        cmd = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        stack.undo(project)
        
        assert stack.can_undo() or stack.can_redo()
        
        stack.clear()
        
        assert not stack.can_undo()
        assert not stack.can_redo()


class TestAddPolygonCommand:
    """Tests for adding polygons."""
    
    def test_add_polygon(self):
        """Add a polygon and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        poly = Polygon(vertices=[(0, 0), (10, 0), (10, 10)])
        cmd = AddPolygonCommand(0, poly)
        stack.push_and_execute(cmd, project)
        
        assert len(project.polygons) == 1
        assert project.polygons[0] is poly
        
        stack.undo(project)
        assert len(project.polygons) == 0


class TestDeletePolygonCommand:
    """Tests for deleting polygons."""
    
    def test_delete_polygon(self):
        """Delete a polygon and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        poly = Polygon(vertices=[(0, 0), (10, 0), (10, 10)])
        project.polygons.append(poly)
        
        cmd = DeletePolygonCommand(0, poly)
        stack.push_and_execute(cmd, project)
        
        assert len(project.polygons) == 0
        
        stack.undo(project)
        assert len(project.polygons) == 1
        assert project.polygons[0] is poly


class TestMovePolygonCommand:
    """Tests for moving polygons (reordering)."""
    
    def test_move_polygon_forward(self):
        """Move a polygon forward in priority."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        poly1 = Polygon(vertices=[(0, 0), (10, 0), (10, 10)])
        poly2 = Polygon(vertices=[(5, 5), (15, 5), (15, 15)])
        project.polygons.extend([poly1, poly2])
        
        cmd = MovePolygonCommand(0, 1)
        stack.push_and_execute(cmd, project)
        
        assert project.polygons == [poly2, poly1]
        
        stack.undo(project)
        assert project.polygons == [poly1, poly2]


class TestAddWaypointCommand:
    """Tests for adding waypoints."""
    
    def test_add_waypoint(self):
        """Add a waypoint and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        wp = Waypoint(x=50, y=50)
        cmd = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        assert len(project.waypoints) == 1
        assert project.waypoints[0] is wp
        
        stack.undo(project)
        assert len(project.waypoints) == 0


class TestMoveWaypointCommand:
    """Tests for moving waypoints."""
    
    def test_move_waypoint(self):
        """Move a waypoint and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        wp = Waypoint(x=50, y=50)
        project.waypoints.append(wp)
        
        cmd = MoveWaypointCommand(0, 50, 50, 75, 75)
        stack.push_and_execute(cmd, project)
        
        assert project.waypoints[0].x == 75
        assert project.waypoints[0].y == 75
        
        stack.undo(project)
        assert project.waypoints[0].x == 50
        assert project.waypoints[0].y == 50


class TestDeleteWaypointCommand:
    """Tests for deleting waypoints."""
    
    def test_delete_waypoint(self):
        """Delete a waypoint and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        wp = Waypoint(x=50, y=50)
        project.waypoints.append(wp)
        
        cmd = DeleteWaypointCommand(0, wp)
        stack.push_and_execute(cmd, project)
        
        assert len(project.waypoints) == 0
        
        stack.undo(project)
        assert len(project.waypoints) == 1


class TestAddLandTypeCommand:
    """Tests for adding land types."""
    
    def test_add_land_type(self):
        """Add a land type and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        initial_count = len(project.land_types)  # Default land type
        
        lt = project.add_land_type("Forest", multiplier=2.0)
        # Remove it from project first
        project.land_types.pop()
        
        cmd = AddLandTypeCommand(lt)
        stack.push_and_execute(cmd, project)
        
        assert len(project.land_types) == initial_count + 1
        
        stack.undo(project)
        assert len(project.land_types) == initial_count


class TestDeleteLandTypeCommand:
    """Tests for deleting land types."""
    
    def test_delete_land_type_no_affected_polygons(self):
        """Delete a land type with no affected polygons."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        lt = project.add_land_type("Forest", multiplier=2.0)
        
        cmd = DeleteLandTypeCommand(lt.id, lt, {})
        stack.push_and_execute(cmd, project)
        
        # Default + deleted Forest = only default remains
        assert len(project.land_types) == 1
        
        stack.undo(project)
        assert len(project.land_types) == 2
    
    def test_delete_land_type_restores_affected_polygons(self):
        """Delete a land type and undo restores affected polygons."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        lt = project.add_land_type("Forest", multiplier=2.0)
        poly = Polygon(vertices=[(0, 0), (10, 0), (10, 10)], land_type_id=lt.id)
        project.polygons.append(poly)
        
        # Deleting land type sets polygon to default
        cmd = DeleteLandTypeCommand(lt.id, lt, {0: lt.id})
        stack.push_and_execute(cmd, project)
        
        # Polygon should have default land type
        assert project.polygons[0].land_type_id == DEFAULT_LAND_TYPE_ID
        
        stack.undo(project)
        # Polygon should be restored to forest
        assert project.polygons[0].land_type_id == lt.id


class TestSetCrossingToleranceCommand:
    """Tests for changing crossing tolerance."""
    
    def test_set_crossing_tolerance(self):
        """Change crossing tolerance and undo."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        initial_tol = project.crossing_tolerance
        
        cmd = SetCrossingToleranceCommand(initial_tol, 10.0)
        stack.push_and_execute(cmd, project)
        
        assert project.crossing_tolerance == 10.0
        
        stack.undo(project)
        assert project.crossing_tolerance == initial_tol


class TestFullUndoRedoSequence:
    """Integration tests for full undo/redo sequences."""
    
    def test_sequence_undo_redo_to_initial(self):
        """Execute multiple operations and undo back to initial state."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        initial_snap = project_snapshot(project)
        
        # Add polygon
        poly = Polygon(vertices=[(0, 0), (10, 0), (10, 10)])
        cmd1 = AddPolygonCommand(0, poly)
        stack.push_and_execute(cmd1, project)
        
        # Add waypoint
        wp = Waypoint(x=50, y=50)
        cmd2 = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd2, project)
        
        # Move waypoint
        cmd3 = MoveWaypointCommand(0, 50, 50, 75, 75)
        stack.push_and_execute(cmd3, project)
        
        # Now undo all
        assert stack.undo(project)
        assert stack.undo(project)
        assert stack.undo(project)
        assert not stack.undo(project)
        
        after_undo_all = project_snapshot(project)
        assert after_undo_all == initial_snap
    
    def test_full_redo_after_undo_all(self):
        """Redo all operations after undoing all."""
        stack = UndoStack()
        project = Project(map_spec=MapSpec(100, 100))
        
        poly = Polygon(vertices=[(0, 0), (10, 0), (10, 10)])
        cmd1 = AddPolygonCommand(0, poly)
        stack.push_and_execute(cmd1, project)
        
        wp = Waypoint(x=50, y=50)
        cmd2 = AddWaypointCommand(0, wp)
        stack.push_and_execute(cmd2, project)
        
        after_ops = project_snapshot(project)
        
        # Undo all
        stack.undo(project)
        stack.undo(project)
        
        # Redo all
        assert stack.redo(project)
        assert stack.redo(project)
        assert not stack.redo(project)
        
        after_redo_all = project_snapshot(project)
        assert after_redo_all == after_ops
