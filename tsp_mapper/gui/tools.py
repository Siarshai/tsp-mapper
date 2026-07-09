"""Drawing tools for map editing."""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Optional, List, Tuple, TYPE_CHECKING

from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMessageBox

from tsp_mapper.core.commands import (
    AddPolygonCommand,
    DeletePolygonCommand,
    AddLineCommand,
    DeleteLineCommand,
    InsertPolygonVertexCommand,
    MovePolygonVertexCommand,
    RemovePolygonVertexCommand,
    InsertLineVertexCommand,
    MoveLineVertexCommand,
    RemoveLineVertexCommand,
    AddWaypointCommand,
    DeleteWaypointCommand,
    MoveWaypointCommand,
)
from tsp_mapper.core.model import Polygon, Line, Waypoint

if TYPE_CHECKING:
    from tsp_mapper.gui.canvas import MapCanvas


class Tool(ABC):
    """Base class for drawing tools."""
    
    def __init__(self, undo_stack, project):
        self.undo_stack = undo_stack
        self.project = project
    
    @abstractmethod
    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        pass
    
    @abstractmethod
    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        pass
    
    @abstractmethod
    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass
    
    def on_key_press(self, event, canvas: MapCanvas) -> None:
        pass
    
    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        pass
    
    def hit_test_polygon(self, map_x: float, map_y: float, tolerance: float = 5.0) -> Optional[int]:
        """Check which polygon contains or is near the point."""
        from tsp_mapper.core.geometry import point_in_polygon, point_to_segment_distance
        
        for idx, polygon in enumerate(self.project.polygons):
            # Check if point is inside
            if point_in_polygon((map_x, map_y), polygon.vertices):
                return idx
            
            # Check if point is near edge
            for i in range(len(polygon.vertices)):
                v0 = polygon.vertices[i]
                v1 = polygon.vertices[(i + 1) % len(polygon.vertices)]
                dist = point_to_segment_distance((map_x, map_y), v0, v1)
                if dist < tolerance:
                    return idx
        
        return None
    
    def hit_test_line(self, map_x: float, map_y: float, tolerance: float = 5.0) -> Optional[int]:
        """Check which line is near the point."""
        from tsp_mapper.core.geometry import point_to_segment_distance
        
        for idx, line in enumerate(self.project.lines):
            for i in range(len(line.vertices) - 1):
                v0 = line.vertices[i]
                v1 = line.vertices[i + 1]
                dist = point_to_segment_distance((map_x, map_y), v0, v1)
                if dist < tolerance:
                    return idx
        
        return None


class AddPolygonTool(Tool):
    """Tool to add a new polygon by clicking vertices."""
    
    def __init__(self, undo_stack, project, land_type_id):
        super().__init__(undo_stack, project)
        self.vertices: List[Tuple[float, float]] = []
        self._land_type_id = land_type_id

    @property
    def land_type_id(self) -> str:
        """Evaluate at use-time so panel selection changes are picked up."""
        if callable(self._land_type_id):
            return self._land_type_id()
        return self._land_type_id
    
    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
        
        if event.button() == Qt.MouseButton.LeftButton:
            self.vertices.append((map_x, map_y))
        elif event.button() == Qt.MouseButton.RightButton:
            self.finish_polygon(canvas)
    
    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        canvas.update()
    
    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass
    
    def on_key_press(self, event, canvas: MapCanvas) -> None:
        if event.key() == Qt.Key.Key_Return:
            self.finish_polygon(canvas)
        elif event.key() == Qt.Key.Key_Backspace and self.vertices:
            self.vertices.pop()
            canvas.update()
    
    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        if not self.vertices:
            return
        
        # Draw existing vertices
        pen = QPen(QColor(0, 0, 255), 3)
        painter.setPen(pen)
        for x, y in self.vertices:
            sx, sy = canvas.map_to_screen(x, y)
            painter.drawEllipse(int(sx) - 3, int(sy) - 3, 6, 6)
        
        # Draw edges
        pen = QPen(QColor(0, 0, 255), 1)
        painter.setPen(pen)
        for i in range(len(self.vertices) - 1):
            x0, y0 = self.vertices[i]
            x1, y1 = self.vertices[i + 1]
            sx0, sy0 = canvas.map_to_screen(x0, y0)
            sx1, sy1 = canvas.map_to_screen(x1, y1)
            painter.drawLine(int(sx0), int(sy0), int(sx1), int(sy1))
        
        # Draw preview line to cursor
        if canvas.hover_point and len(self.vertices) > 0:
            x0, y0 = self.vertices[-1]
            x1, y1 = canvas.hover_point
            sx0, sy0 = canvas.map_to_screen(x0, y0)
            sx1, sy1 = canvas.map_to_screen(x1, y1)
            pen = QPen(QColor(100, 100, 255), 1)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawLine(int(sx0), int(sy0), int(sx1), int(sy1))
    
    def finish_polygon(self, canvas: MapCanvas) -> None:
        if len(self.vertices) < 3:
            QMessageBox.warning(canvas, "Invalid Polygon", "A polygon needs at least 3 vertices.")
            return
        
        poly = Polygon(vertices=list(self.vertices), land_type_id=self.land_type_id)
        cmd = AddPolygonCommand(len(self.project.polygons), poly)
        self.undo_stack.push_and_execute(cmd, self.project)
        
        # Reset
        self.vertices.clear()
        canvas.current_tool = None
        canvas.project_changed.emit()
        canvas.update()


class AddLineTool(Tool):
    """Tool to add a new polyline by clicking points."""
    
    def __init__(self, undo_stack, project, line_type_id):
        super().__init__(undo_stack, project)
        self.vertices: List[Tuple[float, float]] = []
        self._line_type_id = line_type_id

    @property
    def line_type_id(self) -> str:
        """Evaluate at use-time so panel selection changes are picked up."""
        if callable(self._line_type_id):
            return self._line_type_id()
        return self._line_type_id
    
    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
        
        if event.button() == Qt.MouseButton.LeftButton:
            self.vertices.append((map_x, map_y))
        elif event.button() == Qt.MouseButton.RightButton:
            self.finish_line(canvas)
    
    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        canvas.update()
    
    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass
    
    def on_key_press(self, event, canvas: MapCanvas) -> None:
        if event.key() == Qt.Key.Key_Return:
            self.finish_line(canvas)
        elif event.key() == Qt.Key.Key_Backspace and self.vertices:
            self.vertices.pop()
            canvas.update()
    
    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        if not self.vertices:
            return
        
        # Draw vertices
        pen = QPen(QColor(255, 0, 0), 3)
        painter.setPen(pen)
        for x, y in self.vertices:
            sx, sy = canvas.map_to_screen(x, y)
            painter.drawEllipse(int(sx) - 3, int(sy) - 3, 6, 6)
        
        # Draw edges
        pen = QPen(QColor(255, 0, 0), 2)
        painter.setPen(pen)
        for i in range(len(self.vertices) - 1):
            x0, y0 = self.vertices[i]
            x1, y1 = self.vertices[i + 1]
            sx0, sy0 = canvas.map_to_screen(x0, y0)
            sx1, sy1 = canvas.map_to_screen(x1, y1)
            painter.drawLine(int(sx0), int(sy0), int(sx1), int(sy1))
        
        # Draw preview line to cursor
        if canvas.hover_point and len(self.vertices) > 0:
            x0, y0 = self.vertices[-1]
            x1, y1 = canvas.hover_point
            sx0, sy0 = canvas.map_to_screen(x0, y0)
            sx1, sy1 = canvas.map_to_screen(x1, y1)
            pen = QPen(QColor(255, 100, 100), 1)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawLine(int(sx0), int(sy0), int(sx1), int(sy1))
    
    def finish_line(self, canvas: MapCanvas) -> None:
        if len(self.vertices) < 2:
            QMessageBox.warning(canvas, "Invalid Line", "A line needs at least 2 vertices.")
            return
        
        line = Line(vertices=list(self.vertices), line_type_id=self.line_type_id)
        cmd = AddLineCommand(len(self.project.lines), line)
        self.undo_stack.push_and_execute(cmd, self.project)
        
        # Reset
        self.vertices.clear()
        canvas.current_tool = None
        canvas.project_changed.emit()
        canvas.update()


class VertexEditTool(Tool):
    """Tool to edit vertices of polygons or lines.

    Args:
        target_type: ``'polygon'`` or ``'line'``.
        target_idx:  Index of the shape to restrict editing to.
                     ``None`` (default) means all shapes of that type.
    """

    def __init__(self, undo_stack, project, target_type: str, target_idx: Optional[int] = None):
        super().__init__(undo_stack, project)
        self.target_type = target_type   # 'polygon' | 'line'
        self.target_idx = target_idx     # None → all shapes
        self.dragging = False
        self.dragging_shape_idx: Optional[int] = None
        self.dragging_vertex_idx: Optional[int] = None
        self.drag_start: Optional[Tuple[float, float]] = None
        self._hover_shape_idx: Optional[int] = None
        self._hover_vertex_idx: Optional[int] = None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _iter_shapes(self):
        """Yield (shape_idx, vertices) for all targeted shapes."""
        if self.target_type == 'polygon':
            shapes = self.project.polygons
        else:
            shapes = self.project.lines
        if self.target_idx is not None:
            if self.target_idx < len(shapes):
                yield self.target_idx, shapes[self.target_idx].vertices
        else:
            for i, shape in enumerate(shapes):
                yield i, shape.vertices

    def _hit_tolerance_map(self, canvas: MapCanvas) -> float:
        """Return hit radius in map coordinates (maps to ~8 screen pixels)."""
        scale = canvas._view_transform()[0]
        return 8.0 / scale if scale > 0 else 8.0

    # ------------------------------------------------------------------
    # Mouse events
    # ------------------------------------------------------------------

    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
        tol = self._hit_tolerance_map(canvas)
        for shape_idx, vertices in self._iter_shapes():
            for vert_idx, (vx, vy) in enumerate(vertices):
                if math.sqrt((map_x - vx) ** 2 + (map_y - vy) ** 2) < tol:
                    self.dragging = True
                    self.dragging_shape_idx = shape_idx
                    self.dragging_vertex_idx = vert_idx
                    self.drag_start = (vx, vy)
                    canvas.update()
                    return

    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
        if not self.dragging:
            tol = self._hit_tolerance_map(canvas)
            self._hover_shape_idx = None
            self._hover_vertex_idx = None
            for shape_idx, vertices in self._iter_shapes():
                for vert_idx, (vx, vy) in enumerate(vertices):
                    if math.sqrt((map_x - vx) ** 2 + (map_y - vy) ** 2) < tol:
                        self._hover_shape_idx = shape_idx
                        self._hover_vertex_idx = vert_idx
                        break
                if self._hover_shape_idx is not None:
                    break
        canvas.update()

    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        if self.dragging and self.dragging_shape_idx is not None and self.drag_start is not None:
            map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
            if self.target_type == 'polygon':
                cmd = MovePolygonVertexCommand(
                    self.dragging_shape_idx, self.dragging_vertex_idx,
                    self.drag_start, (map_x, map_y),
                )
            else:
                cmd = MoveLineVertexCommand(
                    self.dragging_shape_idx, self.dragging_vertex_idx,
                    self.drag_start, (map_x, map_y),
                )
            self.undo_stack.push_and_execute(cmd, self.project)
            canvas.project_changed.emit()
            canvas.update()
        self.dragging = False
        self.dragging_shape_idx = None
        self.dragging_vertex_idx = None
        self.drag_start = None

    # ------------------------------------------------------------------
    # Visual feedback
    # ------------------------------------------------------------------

    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        from PyQt6.QtGui import QBrush
        for shape_idx, vertices in self._iter_shapes():
            if not vertices:
                continue
            for vert_idx, (vx, vy) in enumerate(vertices):
                sx, sy = canvas.map_to_screen(vx, vy)
                is_active = (
                    (self.dragging
                     and shape_idx == self.dragging_shape_idx
                     and vert_idx == self.dragging_vertex_idx)
                    or (not self.dragging
                        and shape_idx == self._hover_shape_idx
                        and vert_idx == self._hover_vertex_idx)
                )
                if is_active:
                    painter.setPen(QPen(QColor(255, 80, 0), 2))
                    painter.setBrush(QBrush(QColor(255, 200, 0, 230)))
                    painter.drawEllipse(int(sx) - 7, int(sy) - 7, 14, 14)
                else:
                    painter.setPen(QPen(QColor(0, 100, 200), 1))
                    painter.setBrush(QBrush(QColor(150, 200, 255, 180)))
                    painter.drawEllipse(int(sx) - 5, int(sy) - 5, 10, 10)

        # Drag preview: dashed line + cursor circle
        if self.dragging and self.dragging_shape_idx is not None and canvas.hover_point:
            shapes = self.project.polygons if self.target_type == 'polygon' else self.project.lines
            if self.dragging_shape_idx < len(shapes):
                verts = shapes[self.dragging_shape_idx].vertices
                if self.dragging_vertex_idx < len(verts):
                    vx, vy = verts[self.dragging_vertex_idx]
                    sx0, sy0 = canvas.map_to_screen(vx, vy)
                    sx1, sy1 = canvas.map_to_screen(*canvas.hover_point)
                    pen = QPen(QColor(255, 80, 0), 2, Qt.PenStyle.DashLine)
                    painter.setPen(pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawLine(int(sx0), int(sy0), int(sx1), int(sy1))
                    painter.setPen(QPen(QColor(255, 80, 0), 2))
                    painter.setBrush(QBrush(QColor(255, 150, 0, 200)))
                    painter.drawEllipse(int(sx1) - 5, int(sy1) - 5, 10, 10)


# ============================================================================
# Waypoint Tools (E9)
# ============================================================================

_WAYPOINT_HIT_RADIUS_PX = 12.0  # screen-space hit radius in pixels


class AddWaypointTool(Tool):
    """Click to place a new waypoint at the end of the list."""

    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
        wp = Waypoint(x=map_x, y=map_y)
        cmd = AddWaypointCommand(len(self.project.waypoints), wp)
        self.undo_stack.push_and_execute(cmd, self.project)
        canvas.project_changed.emit()
        canvas.update()

    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        canvas.update()

    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass

    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        if canvas.hover_point:
            sx, sy = canvas.map_to_screen(*canvas.hover_point)
            pen = QPen(QColor(255, 200, 0, 180), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(int(sx) - 10, int(sy) - 10, 20, 20)


def _hit_waypoint(project, screen_x: float, screen_y: float, canvas: MapCanvas) -> Optional[int]:
    """Return index of nearest waypoint within screen hit radius, or None."""
    for i, wp in enumerate(project.waypoints):
        sx, sy = canvas.map_to_screen(wp.x, wp.y)
        dist = math.sqrt((screen_x - sx) ** 2 + (screen_y - sy) ** 2)
        if dist <= _WAYPOINT_HIT_RADIUS_PX:
            return i
    return None


class MoveWaypointTool(Tool):
    """Drag a waypoint to reposition it; creates one coalesced undo entry per drag.

    Args:
        target_idx: When set, only that waypoint can be dragged.
    """

    def __init__(self, undo_stack, project, target_idx: Optional[int] = None):
        super().__init__(undo_stack, project)
        self.target_idx = target_idx
        self.dragging_idx: Optional[int] = None
        self.drag_origin: Optional[Tuple[float, float]] = None

    def _resolve_hit(self, event, canvas: MapCanvas) -> Optional[int]:
        """Return the waypoint index to drag, respecting target_idx constraint."""
        if self.target_idx is not None:
            if self.target_idx >= len(self.project.waypoints):
                return None
            wp = self.project.waypoints[self.target_idx]
            sx, sy = canvas.map_to_screen(wp.x, wp.y)
            dist = math.sqrt((event.pos().x() - sx) ** 2 + (event.pos().y() - sy) ** 2)
            return self.target_idx if dist <= _WAYPOINT_HIT_RADIUS_PX else None
        return _hit_waypoint(self.project, event.pos().x(), event.pos().y(), canvas)

    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        idx = self._resolve_hit(event, canvas)
        if idx is not None:
            wp = self.project.waypoints[idx]
            self.dragging_idx = idx
            self.drag_origin = (wp.x, wp.y)

    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        if self.dragging_idx is not None:
            map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
            wp = self.project.waypoints[self.dragging_idx]
            wp.x = map_x
            wp.y = map_y
        canvas.update()

    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        if self.dragging_idx is not None and self.drag_origin is not None:
            map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
            ox, oy = self.drag_origin
            if (map_x, map_y) != (ox, oy):
                # Restore origin so command.do() sets the final position cleanly
                wp = self.project.waypoints[self.dragging_idx]
                wp.x, wp.y = ox, oy
                cmd = MoveWaypointCommand(self.dragging_idx, ox, oy, map_x, map_y)
                self.undo_stack.push_and_execute(cmd, self.project)
                canvas.project_changed.emit()
        self.dragging_idx = None
        self.drag_origin = None
        canvas.update()

    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        from PyQt6.QtGui import QBrush
        # Always highlight the target waypoint (or hovered when unrestricted)
        highlight_idx: Optional[int] = None
        if self.target_idx is not None:
            highlight_idx = self.target_idx
        elif canvas.hover_point and self.dragging_idx is None:
            highlight_idx = _hit_waypoint(
                self.project, *canvas.map_to_screen(*canvas.hover_point), canvas
            )
        if highlight_idx is not None and highlight_idx < len(self.project.waypoints):
            wp = self.project.waypoints[highlight_idx]
            sx, sy = canvas.map_to_screen(wp.x, wp.y)
            painter.setPen(QPen(QColor(0, 200, 0, 220), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(int(sx) - 13, int(sy) - 13, 26, 26)


# ============================================================================
# Unified delete tool
# ============================================================================

class UnifiedDeleteTool(Tool):
    """Delete the topmost element under the cursor.

    Priority order on left-click:
    1. Waypoint (screen-space radius 12 px)
    2. Line (screen-space radius 10 px)
    3. Polygon (map-space tolerance 5 units, or inside polygon)
    """

    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        sx, sy = event.pos().x(), event.pos().y()
        map_x, map_y = canvas.screen_to_map(sx, sy)

        # 1. Waypoint
        wp_idx = _hit_waypoint(self.project, sx, sy, canvas)
        if wp_idx is not None:
            wp = self.project.waypoints[wp_idx]
            cmd = DeleteWaypointCommand(wp_idx, wp)
            self.undo_stack.push_and_execute(cmd, self.project)
            canvas.project_changed.emit()
            canvas.update()
            return

        # 2. Line (10 px screen-space → map-space tolerance)
        scale, _, _ = canvas._view_transform()
        line_tol = 10.0 / scale if scale > 0 else 10.0
        line_idx = self.hit_test_line(map_x, map_y, tolerance=line_tol)
        if line_idx is not None:
            line = self.project.lines[line_idx]
            cmd = DeleteLineCommand(line_idx, line)
            self.undo_stack.push_and_execute(cmd, self.project)
            canvas.project_changed.emit()
            canvas.update()
            return

        # 3. Polygon
        poly_idx = self.hit_test_polygon(map_x, map_y)
        if poly_idx is not None:
            poly = self.project.polygons[poly_idx]
            cmd = DeletePolygonCommand(poly_idx, poly)
            self.undo_stack.push_and_execute(cmd, self.project)
            canvas.project_changed.emit()
            canvas.update()

    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        canvas.update()

    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass

    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        if not canvas.hover_point:
            return

        sx, sy = canvas.map_to_screen(*canvas.hover_point)

        # Highlight waypoint
        wp_idx = _hit_waypoint(self.project, sx, sy, canvas)
        if wp_idx is not None:
            wp = self.project.waypoints[wp_idx]
            wsx, wsy = canvas.map_to_screen(wp.x, wp.y)
            painter.setPen(QPen(QColor(200, 0, 0, 200), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(int(wsx) - 13, int(wsy) - 13, 26, 26)
            return

        # Highlight line
        map_x, map_y = canvas.hover_point
        scale, _, _ = canvas._view_transform()
        line_tol = 10.0 / scale if scale > 0 else 10.0
        line_idx = self.hit_test_line(map_x, map_y, tolerance=line_tol)
        if line_idx is not None:
            line = self.project.lines[line_idx]
            pen = QPen(QColor(200, 0, 0, 180), 4)
            painter.setPen(pen)
            for i in range(len(line.vertices) - 1):
                x0, y0 = canvas.map_to_screen(*line.vertices[i])
                x1, y1 = canvas.map_to_screen(*line.vertices[i + 1])
                painter.drawLine(int(x0), int(y0), int(x1), int(y1))
            return

        # Highlight polygon border
        poly_idx = self.hit_test_polygon(map_x, map_y)
        if poly_idx is not None:
            poly = self.project.polygons[poly_idx]
            pen = QPen(QColor(200, 0, 0, 180), 3)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            verts = poly.vertices
            for i in range(len(verts)):
                x0, y0 = canvas.map_to_screen(*verts[i])
                x1, y1 = canvas.map_to_screen(*verts[(i + 1) % len(verts)])
                painter.drawLine(int(x0), int(y0), int(x1), int(y1))


# ============================================================================
# Ruler tools
# ============================================================================

_RULER_COLOR_LINE     = QColor(255, 120,  20)
_RULER_COLOR_NODE     = QColor(255, 200,  60, 230)
_RULER_COLOR_LABEL_BG = QColor(  0,   0,   0, 210)
_RULER_COLOR_LABEL_FG = QColor(255, 255, 200)
_RULER_STEP_PX        = 4.0
_RULER_HIT_PX         = 10.0


def draw_ruler_overlay(
    painter: QPainter,
    canvas,
    vertices: list,
    hover_end: Optional[Tuple[float, float]] = None,
) -> None:
    """Draw a ruler polyline with a distance label.

    *vertices* is a list of map-space (x, y) tuples.
    If *hover_end* is provided a dashed preview segment from the last
    vertex to that point is drawn and included in the distance.
    """
    from PyQt6.QtGui import QBrush, QFont
    from tsp_mapper.core.distance import effective_distance

    if not vertices:
        return

    # --- committed segments ---
    pen = QPen(_RULER_COLOR_LINE, 2)
    painter.setPen(pen)
    for i in range(len(vertices) - 1):
        sx0, sy0 = canvas.map_to_screen(*vertices[i])
        sx1, sy1 = canvas.map_to_screen(*vertices[i + 1])
        painter.drawLine(int(sx0), int(sy0), int(sx1), int(sy1))

    # --- dashed preview to cursor ---
    if hover_end is not None:
        pen2 = QPen(_RULER_COLOR_LINE, 1, Qt.PenStyle.DashLine)
        painter.setPen(pen2)
        lx, ly = canvas.map_to_screen(*vertices[-1])
        hx, hy = canvas.map_to_screen(*hover_end)
        painter.drawLine(int(lx), int(ly), int(hx), int(hy))

    # --- vertex nodes ---
    painter.setBrush(QBrush(_RULER_COLOR_NODE))
    painter.setPen(QPen(_RULER_COLOR_LINE, 1))
    for vx, vy in vertices:
        sx, sy = canvas.map_to_screen(vx, vy)
        painter.drawEllipse(int(sx) - 5, int(sy) - 5, 10, 10)

    # --- per-leg and total distances ---
    all_verts = list(vertices) + [hover_end] if hover_end is not None else vertices
    if len(all_verts) < 2:
        return
    leg_dists = [
        effective_distance(all_verts[i], all_verts[i + 1], canvas.project, step_px=_RULER_STEP_PX)
        for i in range(len(all_verts) - 1)
    ]
    total = sum(leg_dists)
    text = f"{total:.3f} units"

    # Per-leg labels (small, no background)
    leg_font = QFont()
    leg_font.setPointSizeF(7.5)
    leg_font.setBold(False)
    painter.setFont(leg_font)
    painter.setPen(QPen(_RULER_COLOR_LABEL_BG))
    for i, leg_d in enumerate(leg_dists):
        mx, my = canvas.map_to_screen(
            (all_verts[i][0] + all_verts[i + 1][0]) / 2.0,
            (all_verts[i][1] + all_verts[i + 1][1]) / 2.0,
        )
        leg_text = f"{leg_d:.2f}"
        lfm = painter.fontMetrics()
        ltw = lfm.horizontalAdvance(leg_text)
        painter.drawText(int(mx - ltw / 2), int(my - 4), leg_text)

    # Position: just above the topmost screen point
    screen_pts = [canvas.map_to_screen(*v) for v in all_verts]
    xs = [p[0] for p in screen_pts]
    ys = [p[1] for p in screen_pts]
    lbl_x = (min(xs) + max(xs)) / 2.0
    lbl_y = min(ys) - 18.0

    lbl_font = QFont()
    lbl_font.setBold(True)
    lbl_font.setPointSize(10)
    painter.setFont(lbl_font)
    fm = painter.fontMetrics()
    tw = fm.horizontalAdvance(text)
    th = fm.height()
    pad = 5

    painter.setBrush(QBrush(_RULER_COLOR_LABEL_BG))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(int(lbl_x - tw / 2 - pad), int(lbl_y - th / 2 - pad),
                            tw + pad * 2, th + pad * 2, 5, 5)
    painter.setPen(QPen(_RULER_COLOR_LABEL_FG))
    painter.drawText(int(lbl_x - tw / 2), int(lbl_y + fm.ascent() // 2), text)


class RulerLineTool(Tool):
    """Add a ruler polyline.

    * First left-click: discard any previous ruler, start a new one.
    * Subsequent left-clicks: add vertices.
    * Right-click or Enter: commit the line to ``canvas.ruler_vertices``.
    * Backspace: remove the last added vertex.
    * ESC (handled by canvas): deactivate without committing.
    """

    def __init__(self, undo_stack, project) -> None:
        super().__init__(undo_stack, project)
        self.vertices: List[Tuple[float, float]] = []
        self._started = False

    def on_mouse_press(self, event, canvas) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
            if not self._started:
                canvas.ruler_vertices = None   # discard old ruler on first click
                self._started = True
            self.vertices.append((map_x, map_y))
            canvas.update()
        elif event.button() == Qt.MouseButton.RightButton:
            self._finish(canvas)

    def on_mouse_move(self, event, canvas) -> None:
        canvas.update()

    def on_mouse_release(self, event, canvas) -> None:
        pass

    def on_key_press(self, event, canvas) -> None:
        if event.key() == Qt.Key.Key_Return:
            self._finish(canvas)
        elif event.key() == Qt.Key.Key_Backspace and self.vertices:
            self.vertices.pop()
            if not self.vertices:
                self._started = False
            canvas.update()

    def _finish(self, canvas) -> None:
        if len(self.vertices) >= 2:
            canvas.ruler_vertices = list(self.vertices)
        canvas.current_tool = None

    def draw_preview(self, painter: QPainter, canvas) -> None:
        if not self.vertices:
            return
        hover = canvas.hover_point if canvas.hover_point else None
        draw_ruler_overlay(painter, canvas, self.vertices, hover_end=hover)


class RulerLineEditTool(Tool):
    """Drag vertices of the canvas ruler line to adjust the measurement."""

    def __init__(self, undo_stack, project) -> None:
        super().__init__(undo_stack, project)
        self._drag_idx: Optional[int] = None

    def on_mouse_press(self, event, canvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if not canvas.ruler_vertices:
            return
        sx, sy = event.pos().x(), event.pos().y()
        for i, (vx, vy) in enumerate(canvas.ruler_vertices):
            wx, wy = canvas.map_to_screen(vx, vy)
            if math.sqrt((sx - wx) ** 2 + (sy - wy) ** 2) <= _RULER_HIT_PX:
                self._drag_idx = i
                return

    def on_mouse_move(self, event, canvas) -> None:
        if self._drag_idx is not None:
            map_x, map_y = canvas.screen_to_map(event.pos().x(), event.pos().y())
            canvas.ruler_vertices[self._drag_idx] = (map_x, map_y)
        canvas.update()

    def on_mouse_release(self, event, canvas) -> None:
        self._drag_idx = None

    def draw_preview(self, painter: QPainter, canvas) -> None:
        # The permanent ruler is drawn by canvas.paintEvent before this.
        # Highlight the vertex being dragged.
        if self._drag_idx is not None and canvas.ruler_vertices:
            vx, vy = canvas.ruler_vertices[self._drag_idx]
            sx, sy = canvas.map_to_screen(vx, vy)
            painter.setPen(QPen(QColor(255, 220, 0), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(int(sx) - 9, int(sy) - 9, 18, 18)


class RulerTool:
    """Legacy stub — kept only so old pickled data remains importable.

    The ruler functionality has been replaced by :class:`RulerLineTool` and
    :class:`RulerLineEditTool`.  This class does nothing.
    """


# ---------------------------------------------------------------------------
# Add / Remove Vertex tools
# ---------------------------------------------------------------------------

_VERTEX_TOOL_HIT_PX = 10.0  # screen-space hit radius for vertices / edges


def _closest_t_on_segment_screen(
    px: float, py: float,
    sx0: float, sy0: float,
    sx1: float, sy1: float,
) -> tuple:
    """Return (t, dist) where t ∈ [0,1] is the parameter on the screen-space segment
    and dist is the perpendicular screen distance from (px, py) to the segment."""
    dx, dy = sx1 - sx0, sy1 - sy0
    if dx == 0 and dy == 0:
        return 0.0, math.sqrt((px - sx0) ** 2 + (py - sy0) ** 2)
    t = ((px - sx0) * dx + (py - sy0) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx, cy = sx0 + t * dx, sy0 + t * dy
    dist = math.sqrt((px - cx) ** 2 + (py - cy) ** 2)
    return t, dist


def _hit_edge_for_insert(project, screen_x: float, screen_y: float, canvas) -> Optional[tuple]:
    """Return (kind, shape_idx, insert_idx, map_point) for the closest edge within hit radius.

    *kind* is ``'line'`` or ``'polygon'``.  Lines have priority over polygons.
    *insert_idx* is the vertex list position at which the new vertex should be inserted.
    *map_point* is the projected insertion point in map coordinates.
    """
    best_dist = _VERTEX_TOOL_HIT_PX
    result = None

    # Lines first (higher priority)
    for shape_idx, line in enumerate(project.lines):
        verts = line.vertices
        for i in range(len(verts) - 1):
            sx0, sy0 = canvas.map_to_screen(*verts[i])
            sx1, sy1 = canvas.map_to_screen(*verts[i + 1])
            t, dist = _closest_t_on_segment_screen(screen_x, screen_y, sx0, sy0, sx1, sy1)
            if dist < best_dist:
                best_dist = dist
                mx = verts[i][0] + t * (verts[i + 1][0] - verts[i][0])
                my = verts[i][1] + t * (verts[i + 1][1] - verts[i][1])
                result = ('line', shape_idx, i + 1, (mx, my))

    if result is not None:
        return result

    # Polygons second
    best_dist = _VERTEX_TOOL_HIT_PX
    for shape_idx, poly in enumerate(project.polygons):
        verts = poly.vertices
        n = len(verts)
        for i in range(n):
            j = (i + 1) % n
            sx0, sy0 = canvas.map_to_screen(*verts[i])
            sx1, sy1 = canvas.map_to_screen(*verts[j])
            t, dist = _closest_t_on_segment_screen(screen_x, screen_y, sx0, sy0, sx1, sy1)
            if dist < best_dist:
                best_dist = dist
                mx = verts[i][0] + t * (verts[j][0] - verts[i][0])
                my = verts[i][1] + t * (verts[j][1] - verts[i][1])
                # For the wrap edge (n-1 → 0), insert at index n (append to end)
                insert_idx = j if j != 0 else n
                result = ('polygon', shape_idx, insert_idx, (mx, my))

    return result


def _hit_vertex_for_remove(project, screen_x: float, screen_y: float, canvas) -> Optional[tuple]:
    """Return (kind, shape_idx, vertex_idx, vertex) for the nearest vertex within hit radius.

    *kind* is ``'line'`` or ``'polygon'``.  Lines have priority over polygons.
    """
    best_dist = _VERTEX_TOOL_HIT_PX
    result = None

    # Lines first (higher priority)
    for shape_idx, line in enumerate(project.lines):
        for vert_idx, (vx, vy) in enumerate(line.vertices):
            sx, sy = canvas.map_to_screen(vx, vy)
            dist = math.sqrt((screen_x - sx) ** 2 + (screen_y - sy) ** 2)
            if dist < best_dist:
                best_dist = dist
                result = ('line', shape_idx, vert_idx, (vx, vy))

    if result is not None:
        return result

    # Polygons second
    best_dist = _VERTEX_TOOL_HIT_PX
    for shape_idx, poly in enumerate(project.polygons):
        for vert_idx, (vx, vy) in enumerate(poly.vertices):
            sx, sy = canvas.map_to_screen(vx, vy)
            dist = math.sqrt((screen_x - sx) ** 2 + (screen_y - sy) ** 2)
            if dist < best_dist:
                best_dist = dist
                result = ('polygon', shape_idx, vert_idx, (vx, vy))

    return result


def _draw_all_vertices(painter: QPainter, project, canvas) -> None:
    """Draw all polygon and line vertices as small coloured dots."""
    from PyQt6.QtGui import QBrush
    for poly in project.polygons:
        painter.setPen(QPen(QColor(0, 80, 200), 1))
        painter.setBrush(QBrush(QColor(80, 140, 255, 200)))
        for vx, vy in poly.vertices:
            sx, sy = canvas.map_to_screen(vx, vy)
            painter.drawEllipse(int(sx) - 4, int(sy) - 4, 8, 8)
    for line in project.lines:
        painter.setPen(QPen(QColor(200, 60, 0), 1))
        painter.setBrush(QBrush(QColor(255, 120, 60, 200)))
        for vx, vy in line.vertices:
            sx, sy = canvas.map_to_screen(vx, vy)
            painter.drawEllipse(int(sx) - 4, int(sy) - 4, 8, 8)


class AddVerticeTool(Tool):
    """Click on a polygon or line edge to insert a single vertex at the click point.

    All existing vertices are shown as visual feedback.
    Lines have priority over polygons when edges overlap.
    """

    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        sx, sy = event.pos().x(), event.pos().y()
        hit = _hit_edge_for_insert(self.project, sx, sy, canvas)
        if hit is None:
            return
        kind, shape_idx, insert_idx, (mx, my) = hit
        if kind == 'line':
            cmd = InsertLineVertexCommand(shape_idx, insert_idx, (mx, my))
        else:
            cmd = InsertPolygonVertexCommand(shape_idx, insert_idx, (mx, my))
        self.undo_stack.push_and_execute(cmd, self.project)
        canvas.project_changed.emit()
        canvas.update()

    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        canvas.update()

    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass

    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        from PyQt6.QtGui import QBrush
        _draw_all_vertices(painter, self.project, canvas)
        if canvas.hover_point:
            sx, sy = canvas.map_to_screen(*canvas.hover_point)
            hit = _hit_edge_for_insert(self.project, sx, sy, canvas)
            if hit is not None:
                _, _, _, (mx, my) = hit
                px, py = canvas.map_to_screen(mx, my)
                painter.setPen(QPen(QColor(0, 200, 80), 2))
                painter.setBrush(QBrush(QColor(0, 230, 80, 220)))
                painter.drawEllipse(int(px) - 6, int(py) - 6, 12, 12)


class RemoveVerticeTool(Tool):
    """Click on a vertex to remove it.

    All existing vertices are shown as visual feedback.
    Lines have priority over polygons when vertices overlap.
    If a polygon drops below 3 vertices it is deleted entirely.
    If a line drops below 2 vertices it is deleted entirely.
    """

    def on_mouse_press(self, event, canvas: MapCanvas) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        sx, sy = event.pos().x(), event.pos().y()
        hit = _hit_vertex_for_remove(self.project, sx, sy, canvas)
        if hit is None:
            return
        kind, shape_idx, vert_idx, vertex = hit
        if kind == 'line':
            line = self.project.lines[shape_idx]
            if len(line.vertices) <= 2:
                cmd = DeleteLineCommand(shape_idx, line)
            else:
                cmd = RemoveLineVertexCommand(shape_idx, vert_idx, vertex)
        else:
            poly = self.project.polygons[shape_idx]
            if len(poly.vertices) <= 3:
                cmd = DeletePolygonCommand(shape_idx, poly)
            else:
                cmd = RemovePolygonVertexCommand(shape_idx, vert_idx, vertex)
        self.undo_stack.push_and_execute(cmd, self.project)
        canvas.project_changed.emit()
        canvas.update()

    def on_mouse_move(self, event, canvas: MapCanvas) -> None:
        canvas.update()

    def on_mouse_release(self, event, canvas: MapCanvas) -> None:
        pass

    def draw_preview(self, painter: QPainter, canvas: MapCanvas) -> None:
        from PyQt6.QtGui import QBrush
        _draw_all_vertices(painter, self.project, canvas)
        if canvas.hover_point:
            sx, sy = canvas.map_to_screen(*canvas.hover_point)
            hit = _hit_vertex_for_remove(self.project, sx, sy, canvas)
            if hit is not None:
                _, _, _, (vx, vy) = hit
                px, py = canvas.map_to_screen(vx, vy)
                painter.setPen(QPen(QColor(220, 0, 0), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(int(px) - 8, int(py) - 8, 16, 16)

