"""Undo/redo command system for TSP Mapper."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from .model import Project


class Command(ABC):
    """Base class for all reversible commands."""
    
    @abstractmethod
    def do(self, project: Project) -> None:
        """Execute the command (mutate project)."""
        pass
    
    @abstractmethod
    def undo(self, project: Project) -> None:
        """Reverse the command (restore project state)."""
        pass


@dataclass
class UndoStack:
    """Manages command history and undo/redo operations."""
    
    max_depth: int = 100  # Maximum commands to keep
    _undo_stack: list[Command] = field(default_factory=list, init=False)
    _redo_stack: list[Command] = field(default_factory=list, init=False)
    
    def push_and_execute(self, command: Command, project: Project) -> None:
        """
        Execute a command and add it to the undo stack.
        
        Clears the redo stack (standard undo/redo behavior).
        
        Args:
            command: The command to execute.
            project: The project to mutate.
        """
        command.do(project)
        self._undo_stack.append(command)
        self._redo_stack.clear()
        
        # Trim undo stack if it exceeds max_depth
        if len(self._undo_stack) > self.max_depth:
            self._undo_stack = self._undo_stack[-self.max_depth:]
    
    def undo(self, project: Project) -> bool:
        """
        Undo the last command.
        
        Args:
            project: The project to restore.
        
        Returns:
            True if undo was performed, False if nothing to undo.
        """
        if not self._undo_stack:
            return False
        
        command = self._undo_stack.pop()
        command.undo(project)
        self._redo_stack.append(command)
        return True
    
    def redo(self, project: Project) -> bool:
        """
        Redo the last undone command.
        
        Args:
            project: The project to mutate.
        
        Returns:
            True if redo was performed, False if nothing to redo.
        """
        if not self._redo_stack:
            return False
        
        command = self._redo_stack.pop()
        command.do(project)
        self._undo_stack.append(command)
        return True
    
    def can_undo(self) -> bool:
        """Check if undo is available."""
        return len(self._undo_stack) > 0
    
    def can_redo(self) -> bool:
        """Check if redo is available."""
        return len(self._redo_stack) > 0
    
    def clear(self) -> None:
        """Clear all undo and redo history."""
        self._undo_stack.clear()
        self._redo_stack.clear()


# ============================================================================
# Polygon Commands
# ============================================================================

class AddPolygonCommand(Command):
    """Add a polygon to the project."""
    
    def __init__(self, polygon_index: int, polygon: Any) -> None:
        self.polygon_index = polygon_index
        self.polygon = polygon
    
    def do(self, project: Project) -> None:
        project.polygons.insert(self.polygon_index, self.polygon)
    
    def undo(self, project: Project) -> None:
        project.polygons.pop(self.polygon_index)


class DeletePolygonCommand(Command):
    """Delete a polygon from the project."""
    
    def __init__(self, polygon_index: int, polygon: Any) -> None:
        self.polygon_index = polygon_index
        self.polygon = polygon
    
    def do(self, project: Project) -> None:
        project.polygons.pop(self.polygon_index)
    
    def undo(self, project: Project) -> None:
        project.polygons.insert(self.polygon_index, self.polygon)


class MovePolygonCommand(Command):
    """Move a polygon to a different priority position."""
    
    def __init__(self, from_index: int, to_index: int) -> None:
        self.from_index = from_index
        self.to_index = to_index
    
    def do(self, project: Project) -> None:
        project.move_polygon_to(self.from_index, self.to_index)
    
    def undo(self, project: Project) -> None:
        project.move_polygon_to(self.to_index, self.from_index)


class InsertPolygonVertexCommand(Command):
    """Insert a vertex into a polygon."""
    
    def __init__(self, polygon_index: int, vertex_index: int, vertex: tuple[float, float]) -> None:
        self.polygon_index = polygon_index
        self.vertex_index = vertex_index
        self.vertex = vertex
    
    def do(self, project: Project) -> None:
        project.polygons[self.polygon_index].insert_vertex(self.vertex_index, self.vertex)
    
    def undo(self, project: Project) -> None:
        project.polygons[self.polygon_index].remove_vertex(self.vertex_index)


class MovePolygonVertexCommand(Command):
    """Move a vertex within a polygon."""
    
    def __init__(self, polygon_index: int, vertex_index: int, old_vertex: tuple[float, float], new_vertex: tuple[float, float]) -> None:
        self.polygon_index = polygon_index
        self.vertex_index = vertex_index
        self.old_vertex = old_vertex
        self.new_vertex = new_vertex
    
    def do(self, project: Project) -> None:
        project.polygons[self.polygon_index].move_vertex(self.vertex_index, self.new_vertex)
    
    def undo(self, project: Project) -> None:
        project.polygons[self.polygon_index].move_vertex(self.vertex_index, self.old_vertex)


class RemovePolygonVertexCommand(Command):
    """Remove a vertex from a polygon."""
    
    def __init__(self, polygon_index: int, vertex_index: int, vertex: tuple[float, float]) -> None:
        self.polygon_index = polygon_index
        self.vertex_index = vertex_index
        self.vertex = vertex
    
    def do(self, project: Project) -> None:
        project.polygons[self.polygon_index].remove_vertex(self.vertex_index)
    
    def undo(self, project: Project) -> None:
        project.polygons[self.polygon_index].insert_vertex(self.vertex_index, self.vertex)


# ============================================================================
# Line Commands
# ============================================================================

class AddLineCommand(Command):
    """Add a line to the project."""
    
    def __init__(self, line_index: int, line: Any) -> None:
        self.line_index = line_index
        self.line = line
    
    def do(self, project: Project) -> None:
        project.lines.insert(self.line_index, self.line)
    
    def undo(self, project: Project) -> None:
        project.lines.pop(self.line_index)


class DeleteLineCommand(Command):
    """Delete a line from the project."""
    
    def __init__(self, line_index: int, line: Any) -> None:
        self.line_index = line_index
        self.line = line
    
    def do(self, project: Project) -> None:
        project.lines.pop(self.line_index)
    
    def undo(self, project: Project) -> None:
        project.lines.insert(self.line_index, self.line)


class InsertLineVertexCommand(Command):
    """Insert a vertex into a line."""
    
    def __init__(self, line_index: int, vertex_index: int, vertex: tuple[float, float]) -> None:
        self.line_index = line_index
        self.vertex_index = vertex_index
        self.vertex = vertex
    
    def do(self, project: Project) -> None:
        project.lines[self.line_index].vertices.insert(self.vertex_index, self.vertex)
    
    def undo(self, project: Project) -> None:
        project.lines[self.line_index].vertices.pop(self.vertex_index)


class MoveLineVertexCommand(Command):
    """Move a vertex within a line."""
    
    def __init__(self, line_index: int, vertex_index: int, old_vertex: tuple[float, float], new_vertex: tuple[float, float]) -> None:
        self.line_index = line_index
        self.vertex_index = vertex_index
        self.old_vertex = old_vertex
        self.new_vertex = new_vertex
    
    def do(self, project: Project) -> None:
        project.lines[self.line_index].vertices[self.vertex_index] = self.new_vertex
    
    def undo(self, project: Project) -> None:
        project.lines[self.line_index].vertices[self.vertex_index] = self.old_vertex


class RemoveLineVertexCommand(Command):
    """Remove a vertex from a line."""
    
    def __init__(self, line_index: int, vertex_index: int, vertex: tuple[float, float]) -> None:
        self.line_index = line_index
        self.vertex_index = vertex_index
        self.vertex = vertex
    
    def do(self, project: Project) -> None:
        project.lines[self.line_index].vertices.pop(self.vertex_index)
    
    def undo(self, project: Project) -> None:
        project.lines[self.line_index].vertices.insert(self.vertex_index, self.vertex)


# ============================================================================
# Waypoint Commands
# ============================================================================

class AddWaypointCommand(Command):
    """Add a waypoint to the project."""
    
    def __init__(self, waypoint_index: int, waypoint: Any) -> None:
        self.waypoint_index = waypoint_index
        self.waypoint = waypoint
    
    def do(self, project: Project) -> None:
        project.waypoints.insert(self.waypoint_index, self.waypoint)
    
    def undo(self, project: Project) -> None:
        project.waypoints.pop(self.waypoint_index)


class DeleteWaypointCommand(Command):
    """Delete a waypoint from the project."""
    
    def __init__(self, waypoint_index: int, waypoint: Any) -> None:
        self.waypoint_index = waypoint_index
        self.waypoint = waypoint
    
    def do(self, project: Project) -> None:
        project.delete_waypoint(self.waypoint_index)
    
    def undo(self, project: Project) -> None:
        project.waypoints.insert(self.waypoint_index, self.waypoint)
        # Restore TSP indices if needed
        # (Note: TSP indices are clamped by delete_waypoint)


class RenamePolygonCommand(Command):
    """Rename a polygon."""

    def __init__(self, index: int, old_name: str, new_name: str) -> None:
        self.index = index
        self.old_name = old_name
        self.new_name = new_name

    def do(self, project: Project) -> None:
        project.polygons[self.index].name = self.new_name

    def undo(self, project: Project) -> None:
        project.polygons[self.index].name = self.old_name


class RenameLineCommand(Command):
    """Rename a line."""

    def __init__(self, index: int, old_name: str, new_name: str) -> None:
        self.index = index
        self.old_name = old_name
        self.new_name = new_name

    def do(self, project: Project) -> None:
        project.lines[self.index].name = self.new_name

    def undo(self, project: Project) -> None:
        project.lines[self.index].name = self.old_name


class RenameWaypointCommand(Command):
    """Rename a waypoint."""

    def __init__(self, index: int, old_name: str, new_name: str) -> None:
        self.index = index
        self.old_name = old_name
        self.new_name = new_name

    def do(self, project: Project) -> None:
        project.waypoints[self.index].name = self.new_name

    def undo(self, project: Project) -> None:
        project.waypoints[self.index].name = self.old_name


class MoveWaypointCommand(Command):
    """Move a waypoint to a new position."""
    
    def __init__(self, waypoint_index: int, old_x: float, old_y: float, new_x: float, new_y: float) -> None:
        self.waypoint_index = waypoint_index
        self.old_x = old_x
        self.old_y = old_y
        self.new_x = new_x
        self.new_y = new_y
    
    def do(self, project: Project) -> None:
        project.move_waypoint(self.waypoint_index, self.new_x, self.new_y)
    
    def undo(self, project: Project) -> None:
        project.move_waypoint(self.waypoint_index, self.old_x, self.old_y)


# ============================================================================
# Type Commands
# ============================================================================

class AddLandTypeCommand(Command):
    """Add a land type to the project."""
    
    def __init__(self, land_type: Any) -> None:
        self.land_type = land_type
    
    def do(self, project: Project) -> None:
        project.land_types.append(self.land_type)
    
    def undo(self, project: Project) -> None:
        project.land_types.remove(self.land_type)


class DeleteLandTypeCommand(Command):
    """Delete a land type from the project."""
    
    def __init__(self, land_type_id: str, land_type: Any, affected_polygons: dict) -> None:
        self.land_type_id = land_type_id
        self.land_type = land_type
        self.affected_polygons = affected_polygons  # {polygon_index: old_land_type_id}
    
    def do(self, project: Project) -> None:
        project.delete_land_type(self.land_type_id)
    
    def undo(self, project: Project) -> None:
        project.land_types.append(self.land_type)
        for polygon_index, old_land_type_id in self.affected_polygons.items():
            project.polygons[polygon_index].land_type_id = old_land_type_id


class AddLineTypeCommand(Command):
    """Add a line type to the project."""
    
    def __init__(self, line_type: Any) -> None:
        self.line_type = line_type
    
    def do(self, project: Project) -> None:
        project.line_types.append(self.line_type)
    
    def undo(self, project: Project) -> None:
        project.line_types.remove(self.line_type)


class UpdateLandTypeCommand(Command):
    """Update an existing land type in-place."""

    def __init__(self, land_type_id: str, old_values: dict[str, Any], new_values: dict[str, Any]) -> None:
        self.land_type_id = land_type_id
        self.old_values = old_values
        self.new_values = new_values

    def _apply(self, project: Project, values: dict[str, Any]) -> None:
        land_type = project.get_land_type(self.land_type_id)
        for key, value in values.items():
            setattr(land_type, key, value)

    def do(self, project: Project) -> None:
        self._apply(project, self.new_values)

    def undo(self, project: Project) -> None:
        self._apply(project, self.old_values)


class UpdateLineTypeCommand(Command):
    """Update an existing line type in-place."""

    def __init__(self, line_type_id: str, old_values: dict[str, Any], new_values: dict[str, Any]) -> None:
        self.line_type_id = line_type_id
        self.old_values = old_values
        self.new_values = new_values

    def _apply(self, project: Project, values: dict[str, Any]) -> None:
        line_type = project.get_line_type(self.line_type_id)
        if not line_type:
            return
        for key, value in values.items():
            setattr(line_type, key, value)

    def do(self, project: Project) -> None:
        self._apply(project, self.new_values)

    def undo(self, project: Project) -> None:
        self._apply(project, self.old_values)


class DeleteLineTypeCommand(Command):
    """Delete a line type from the project."""
    
    def __init__(self, line_type_id: str, line_type: Any, deleted_lines: dict) -> None:
        self.line_type_id = line_type_id
        self.line_type = line_type
        self.deleted_lines = deleted_lines  # {line_index: line}
    
    def do(self, project: Project) -> None:
        project.delete_line_type(self.line_type_id)
    
    def undo(self, project: Project) -> None:
        project.line_types.append(self.line_type)
        for line_index, line in sorted(self.deleted_lines.items()):
            project.lines.insert(line_index, line)


# ============================================================================
# Settings Commands
# ============================================================================

class SetCrossingToleranceCommand(Command):
    """Change the crossing tolerance setting."""
    
    def __init__(self, old_tolerance: float, new_tolerance: float) -> None:
        self.old_tolerance = old_tolerance
        self.new_tolerance = new_tolerance
    
    def do(self, project: Project) -> None:
        project.crossing_tolerance = self.new_tolerance
    
    def undo(self, project: Project) -> None:
        project.crossing_tolerance = self.old_tolerance
