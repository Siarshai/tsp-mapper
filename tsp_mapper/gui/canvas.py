"""Interactive canvas widget for map display and editing."""
from __future__ import annotations

from typing import Optional, Tuple

from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QMouseEvent, QWheelEvent
from PyQt6.QtCore import Qt, QPoint, QTimer, pyqtSignal

from tsp_mapper.core.model import Project
from tsp_mapper.gui.render import render_map


class MapCanvas(QWidget):
    """Interactive canvas for map display and editing."""
    
    # Signals for tool interaction
    mouse_pressed = pyqtSignal(float, float)  # Map coordinates
    mouse_moved = pyqtSignal(float, float)
    mouse_released = pyqtSignal(float, float)
    project_changed = pyqtSignal()  # Emitted whenever polygons/lines are mutated
    tool_changed = pyqtSignal()  # Emitted whenever current_tool changes
    
    def __init__(self, project: Project):
        super().__init__()
        
        self.project = project
        self.setMinimumSize(600, 400)
        
        # Pan and zoom state
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._zoom = 1.0  # 1.0 = fit to view
        self.min_zoom = 0.1
        self.max_zoom = 5.0
        
        # Tool state
        self._current_tool = None  # Tool object if active
        self.hover_point: Optional[Tuple[float, float]] = None

        # TSP solution overlay (set by controller after compute)
        self.tsp_result_greedy = None
        self.tsp_result_optimal = None
        self.tsp_closed: bool = True
        # Controls which suboptimal route is drawn alongside optimal:
        #   -1 = none, 0 = greedy, 1–8 = top_routes[1]–top_routes[8] (rank 2–9)
        self.suboptimal_display_index: int = -1
        # Whether to render the solution overlay (toggled via View > Show Solution)
        self.show_solution: bool = False

        # Whether to ignore hidden-zone distance modifiers during TSP/path compute
        self.ignore_hidden_zones: bool = False

        # Pan-by-drag state (active when no tool is set)
        self._panning = False
        self._pan_last: Optional[QPoint] = None

        # Ruler polyline overlay — drawn on top regardless of current_tool
        # List of map-space (x, y) tuples, or None when no ruler is defined.
        self.ruler_vertices: Optional[list] = None

        # Highlight state: index of polygon/line to flash for ~1 second
        self._highlight_polygon_index: Optional[int] = None
        self._highlight_line_index: Optional[int] = None
        self._highlight_timer = QTimer(self)
        self._highlight_timer.setSingleShot(True)
        self._highlight_timer.timeout.connect(self._clear_highlight)
        
        # Enable mouse tracking
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    
    @property
    def current_tool(self):
        return self._current_tool

    @current_tool.setter
    def current_tool(self, tool) -> None:
        self._current_tool = tool
        self.setCursor(
            Qt.CursorShape.OpenHandCursor if tool is None else Qt.CursorShape.ArrowCursor
        )
        self.tool_changed.emit()

    @property
    def zoom(self) -> float:
        """Get zoom level."""
        return self._zoom
    
    @zoom.setter
    def zoom(self, value: float) -> None:
        """Set zoom level with clamping."""
        self._zoom = max(self.min_zoom, min(self.max_zoom, value))
    
    def screen_to_map(self, screen_x: float, screen_y: float) -> Tuple[float, float]:
        """Convert screen coordinates to map coordinates."""
        scale, offset_x, offset_y = self._view_transform()
        if scale == 0:
            return screen_x, screen_y
        map_x = (screen_x - offset_x) / scale
        map_y = (screen_y - offset_y) / scale
        return map_x, map_y
    
    def map_to_screen(self, map_x: float, map_y: float) -> Tuple[float, float]:
        """Convert map coordinates to screen coordinates."""
        scale, offset_x, offset_y = self._view_transform()
        return map_x * scale + offset_x, map_y * scale + offset_y
    
    def fit_to_view(self) -> None:
        """Fit the entire map to the current view."""
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.update()
    
    def _view_transform(self):
        """Return (scale, offset_x, offset_y) for the current view."""
        w = self.width()
        h = self.height()
        mw = self.project.map_spec.width
        mh = self.project.map_spec.height
        if mw <= 0 or mh <= 0:
            return 1.0, 0.0, 0.0
        scale = min(w / mw, h / mh) * self._zoom
        offset_x = (w - mw * scale) / 2 + self.pan_x
        offset_y = (h - mh * scale) / 2 + self.pan_y
        return scale, offset_x, offset_y

    def highlight_polygon(self, index: int) -> None:
        """Flash a polygon highlight for 1 second."""
        self._highlight_polygon_index = index
        self._highlight_line_index = None
        self._highlight_timer.start(1000)
        self.update()

    def highlight_line(self, index: int) -> None:
        """Flash a line highlight for 1 second."""
        self._highlight_line_index = index
        self._highlight_polygon_index = None
        self._highlight_timer.start(1000)
        self.update()

    def _clear_highlight(self) -> None:
        self._highlight_polygon_index = None
        self._highlight_line_index = None
        self.update()

    def paintEvent(self, event) -> None:
        """Render the canvas."""
        from PyQt6.QtCore import QRect
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Fill the widget area outside the map with a neutral colour
        painter.fillRect(self.rect(), QColor(160, 160, 160))

        # Apply the view transform so render_map works in map-pixel space
        scale, offset_x, offset_y = self._view_transform()
        painter.save()
        painter.translate(offset_x, offset_y)
        painter.scale(scale, scale)

        map_rect = QRect(0, 0, self.project.map_spec.width, self.project.map_spec.height)
        render_map(painter, self.project, map_rect)

        # Highlight selected polygon
        if self._highlight_polygon_index is not None:
            idx = self._highlight_polygon_index
            if 0 <= idx < len(self.project.polygons):
                from PyQt6.QtCore import QPoint
                from PyQt6.QtGui import QPolygon
                polygon = self.project.polygons[idx]
                qpoints = [QPoint(int(x), int(y)) for x, y in polygon.vertices]
                qpolygon = QPolygon(qpoints)
                pen = QPen(QColor(255, 220, 0), 4, Qt.PenStyle.SolidLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPolygon(qpolygon)

        # Highlight selected line
        if self._highlight_line_index is not None:
            idx = self._highlight_line_index
            if 0 <= idx < len(self.project.lines):
                line = self.project.lines[idx]
                pen = QPen(QColor(255, 220, 0), 6, Qt.PenStyle.SolidLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                for i in range(len(line.vertices) - 1):
                    x0, y0 = line.vertices[i]
                    x1, y1 = line.vertices[i + 1]
                    painter.drawLine(int(x0), int(y0), int(x1), int(y1))

        if self.show_solution and (self.tsp_result_greedy is not None or self.tsp_result_optimal is not None):
            from tsp_mapper.gui.render import (
                _render_route_edges, _render_annotation_box, _top_route_entries,
                _COLOR_GREEDY, _COLOR_OPTIMAL,
            )
            idx = self.suboptimal_display_index
            entries = []
            show_greedy = (idx == 0)
            if show_greedy and self.tsp_result_greedy is not None:
                _render_route_edges(painter, self.project, self.tsp_result_greedy, self.tsp_closed, _COLOR_GREEDY)
                entries.append(("Greedy",  _COLOR_GREEDY,  self.tsp_result_greedy,  self.tsp_closed))
            # Render the selected suboptimal top-route back-to-front, then optimal on top
            top_entries = _top_route_entries(self.tsp_result_optimal, self.tsp_closed, suboptimal_display_index=idx)
            for label, color, result, closed in reversed(top_entries):
                _render_route_edges(painter, self.project, result, closed, color, line_width=2)
            if self.tsp_result_optimal is not None:
                _render_route_edges(painter, self.project, self.tsp_result_optimal, self.tsp_closed, _COLOR_OPTIMAL)
                entries.append(("Optimal", _COLOR_OPTIMAL, self.tsp_result_optimal, self.tsp_closed))
            entries.extend(top_entries)
            _render_annotation_box(painter, entries)

        painter.restore()

        # Draw "Ignore Hidden Zones" caption in top-right corner when mode is active
        if self.ignore_hidden_zones:
            from PyQt6.QtGui import QFontMetrics
            caption = "Ignore Hidden Zones"
            font = QFont()
            font.setBold(True)
            font.setPointSize(10)
            painter.setFont(font)
            painter.setPen(QColor(200, 0, 0))
            fm = QFontMetrics(font)
            text_rect = fm.boundingRect(caption)
            margin = 8
            x = self.width() - text_rect.width() - margin
            y = margin + text_rect.height()
            painter.drawText(x, y, caption)

        # Draw permanent ruler overlay (before tool preview so tool draws on top)
        if self.ruler_vertices and len(self.ruler_vertices) >= 2:
            from tsp_mapper.gui.tools import draw_ruler_overlay
            draw_ruler_overlay(painter, self, self.ruler_vertices)

        # Draw tool preview in screen-space (uses map_to_screen internally)
        if self.current_tool and hasattr(self.current_tool, 'draw_preview'):
            self.current_tool.draw_preview(painter, self)

        painter.end()
    
    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Handle mouse press."""
        map_x, map_y = self.screen_to_map(event.pos().x(), event.pos().y())
        self.mouse_pressed.emit(map_x, map_y)

        if self.current_tool and hasattr(self.current_tool, 'on_mouse_press'):
            self.current_tool.on_mouse_press(event, self)
        elif event.button() == Qt.MouseButton.LeftButton:
            # No active tool — start panning
            self._panning = True
            self._pan_last = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
    
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Handle mouse move."""
        map_x, map_y = self.screen_to_map(event.pos().x(), event.pos().y())
        self.hover_point = (map_x, map_y)
        self.mouse_moved.emit(map_x, map_y)

        if self._panning and self._pan_last is not None:
            dx = event.pos().x() - self._pan_last.x()
            dy = event.pos().y() - self._pan_last.y()
            self.pan_x += dx
            self.pan_y += dy
            self._pan_last = event.pos()
        elif self.current_tool and hasattr(self.current_tool, 'on_mouse_move'):
            self.current_tool.on_mouse_move(event, self)

        self.update()
    
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Handle mouse release."""
        if self._panning and event.button() == Qt.MouseButton.LeftButton:
            self._panning = False
            self._pan_last = None
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if self.current_tool is None
                else Qt.CursorShape.ArrowCursor
            )
            return

        map_x, map_y = self.screen_to_map(event.pos().x(), event.pos().y())
        self.mouse_released.emit(map_x, map_y)

        if self.current_tool and hasattr(self.current_tool, 'on_mouse_release'):
            self.current_tool.on_mouse_release(event, self)
    
    def wheelEvent(self, event: QWheelEvent) -> None:
        """Handle mouse wheel for zoom."""
        delta = event.angleDelta().y()
        
        # Zoom in/out
        zoom_factor = 1.1
        if delta > 0:
            self.zoom = min(self.max_zoom, self.zoom * zoom_factor)
        else:
            self.zoom = max(self.min_zoom, self.zoom / zoom_factor)
        
        self.update()
    
    def keyPressEvent(self, event) -> None:
        """Handle key press."""
        if event.key() == Qt.Key.Key_Escape:
            self.current_tool = None
        
        if self.current_tool and hasattr(self.current_tool, 'on_key_press'):
            self.current_tool.on_key_press(event, self)
