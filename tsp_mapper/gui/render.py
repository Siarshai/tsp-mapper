"""Rendering utilities for map display and export."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, TYPE_CHECKING

from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QImage
from PyQt6.QtCore import Qt, QRect, QRectF

if TYPE_CHECKING:
    from tsp_mapper.core.model import Project


# ---------------------------------------------------------------------------
# Render options
# ---------------------------------------------------------------------------

# suboptimal_display_index meanings (used on canvas and in RenderOptions):
#   -1  → show optimal only (no suboptimal route)
#    0  → show greedy route
#   1–8 → show top_routes[index] (2nd through 9th fastest optimal route)


@dataclass
class RenderOptions:
    """Controls which overlays appear in render_to_qimage output."""
    show_waypoints: bool = False
    show_paths: bool = False          # lines between all waypoint pairs
    show_path_distances: bool = False  # effective-distance labels on those lines
    tsp_result: Optional[Any] = None         # single TSPResult (legacy / backward compat)
    tsp_closed: bool = True                  # True → draw return edge (round_trip mode)
    tsp_result_greedy: Optional[Any] = None  # greedy TSPResult (blue)
    tsp_result_optimal: Optional[Any] = None # exhaustive TSPResult (orange)
    suboptimal_display_index: int = -1  # which suboptimal route to overlay (-1 = none, 0 = greedy, 1–8 = rank 2–9)
    upscale_factor: int = 1  # render at this multiple of the map resolution
    show_legend: bool = False  # include land-type legend in rendered image
    show_hidden: bool = False  # render hidden-from-players polygons/lines at 25% opacity


# Route colours
_COLOR_GREEDY  = QColor(30,  120, 255)   # blue
_COLOR_OPTIMAL = QColor(220,  50,   0)   # orange-red

# Colors and labels for the top-route ranks shown on canvas.
# Each entry: (rank_1based, QColor, label)
_TOP_ROUTE_DISPLAY: list[tuple[int, QColor, str]] = [
    (2, QColor(255, 140,   0), "Top 2"),  # orange
    (3, QColor(  0, 170,   0), "Top 3"),  # green
    (4, QColor(  0, 180, 180), "Top 4"),  # teal
    (5, QColor(200,   0, 150), "Top 5"),  # magenta
    (6, QColor(160,  80,   0), "Top 6"),  # brown
    (7, QColor(140,   0, 200), "Top 7"),  # purple
    (8, QColor(  0, 100,  50), "Top 8"),  # dark green
    (9, QColor( 80,  80,  80), "Top 9"),  # dark grey
]


# Color patterns for fill
def fill_pattern_to_brush(pattern_name: str, color: tuple[int, int, int, int]) -> QBrush:
    """Convert land type pattern to Qt brush."""
    from tsp_mapper.core.model import FillPattern
    
    r, g, b, a = color
    qcolor = QColor(r, g, b, a)
    
    if pattern_name == FillPattern.SOLID.value:
        return QBrush(qcolor, Qt.BrushStyle.SolidPattern)
    elif pattern_name == FillPattern.HATCH_H.value:
        return QBrush(qcolor, Qt.BrushStyle.HorPattern)
    elif pattern_name == FillPattern.HATCH_V.value:
        return QBrush(qcolor, Qt.BrushStyle.VerPattern)
    elif pattern_name == FillPattern.HATCH_DIAG.value:
        return QBrush(qcolor, Qt.BrushStyle.BDiagPattern)
    elif pattern_name == FillPattern.CROSS.value:
        return QBrush(qcolor, Qt.BrushStyle.CrossPattern)
    elif pattern_name == FillPattern.DOTS.value:
        return QBrush(qcolor, Qt.BrushStyle.Dense6Pattern)
    elif pattern_name == FillPattern.DENSE3.value:
        return QBrush(qcolor, Qt.BrushStyle.Dense3Pattern)
    elif pattern_name == FillPattern.DIAG_CROSS.value:
        return QBrush(qcolor, Qt.BrushStyle.DiagCrossPattern)
    elif pattern_name == FillPattern.CONICAL_GRADIENT.value:
        from PyQt6.QtGui import QConicalGradient
        gradient = QConicalGradient(0.5, 0.5, 0.0)
        gradient.setColorAt(0.0, qcolor)
        gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
        gradient.setCoordinateMode(QConicalGradient.CoordinateMode.ObjectMode)
        return QBrush(gradient)
    elif pattern_name == FillPattern.RADIAL_GRADIENT.value:
        from PyQt6.QtGui import QRadialGradient
        gradient = QRadialGradient(0.5, 0.5, 0.5)
        gradient.setColorAt(0.0, qcolor)
        gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
        gradient.setCoordinateMode(QRadialGradient.CoordinateMode.ObjectMode)
        return QBrush(gradient)
    else:
        return QBrush(qcolor, Qt.BrushStyle.SolidPattern)


def stroke_pattern_to_pen(pattern_name: str, color: tuple[int, int, int, int], width: int = 2) -> QPen:
    """Convert line type pattern to Qt pen."""
    from tsp_mapper.core.model import StrokePattern
    
    r, g, b, a = color
    qcolor = QColor(r, g, b, a)
    pen = QPen(qcolor)
    pen.setWidth(width)
    
    if pattern_name == StrokePattern.SOLID.value:
        pen.setStyle(Qt.PenStyle.SolidLine)
    elif pattern_name == StrokePattern.DASHED.value:
        pen.setStyle(Qt.PenStyle.DashLine)
    elif pattern_name == StrokePattern.DOTTED.value:
        pen.setStyle(Qt.PenStyle.DotLine)
    elif pattern_name == StrokePattern.DASH_DOT.value:
        pen.setStyle(Qt.PenStyle.DashDotLine)
    else:
        pen.setStyle(Qt.PenStyle.SolidLine)
    
    return pen


def _render_grid(painter: QPainter, project: "Project", rect: QRect) -> None:
    """Render a faint gray unit grid behind all map content.

    Grid spacing equals one distance unit (``map_spec.px_per_unit`` pixels).
    Lines are drawn at 50 % opacity so the map content remains dominant.
    """
    step = project.map_spec.px_per_unit
    if step <= 0:
        return

    grid_pen = QPen(QColor(128, 128, 128, 128), 1, Qt.PenStyle.SolidLine)
    painter.setPen(grid_pen)

    x = rect.left() + step
    while x < rect.right():
        ix = int(round(x))
        painter.drawLine(ix, rect.top(), ix, rect.bottom())
        x += step

    y = rect.top() + step
    while y < rect.bottom():
        iy = int(round(y))
        painter.drawLine(rect.left(), iy, rect.right(), iy)
        y += step


def render_map(painter: QPainter, project: Project, rect: QRect, show_hidden: bool = True) -> None:
    """
    Render the complete map to a painter.
    
    This is shared rendering logic used by canvas, export, and print.
    
    Args:
        painter: QPainter to draw to.
        project: The project to render.
        rect: The target rectangle to draw into.
        show_hidden: If True, render hidden-from-players elements at 25% opacity on top.
    """
    # Fill background
    painter.fillRect(rect, QColor(255, 255, 255))

    # Draw map border
    pen = QPen(QColor(0, 0, 0), 2, Qt.PenStyle.SolidLine)
    painter.setPen(pen)
    painter.drawRect(rect)
    
    # Render visible polygons (bottom to top)
    for polygon in project.polygons:
        land_type = project.get_land_type(polygon.land_type_id)
        if getattr(land_type, 'hidden_from_players', False):
            continue
        
        # Convert vertices to QPolygon
        from PyQt6.QtCore import QPoint
        from PyQt6.QtGui import QPolygon
        
        qpoints = [QPoint(int(x), int(y)) for x, y in polygon.vertices]
        qpolygon = QPolygon(qpoints)
        
        # Draw polygon: opaque white background first, then pattern on top
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255), Qt.BrushStyle.SolidPattern))
        painter.drawPolygon(qpolygon)
        brush = fill_pattern_to_brush(land_type.pattern.value, land_type.color)
        pen = QPen(QColor(0, 0, 0), 1, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.setBrush(brush)
        painter.drawPolygon(qpolygon)
    
    # Render visible lines
    for line in project.lines:
        line_type = project.get_line_type(line.line_type_id)
        if line_type is None:
            continue
        if getattr(line_type, 'hidden_from_players', False):
            continue
        
        pen = stroke_pattern_to_pen(line_type.pattern.value, line_type.color, width=2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        # Draw polyline
        for i in range(len(line.vertices) - 1):
            x0, y0 = line.vertices[i]
            x1, y1 = line.vertices[i + 1]
            painter.drawLine(int(x0), int(y0), int(x1), int(y1))

    # Faint grid on top of all visible polygons/lines (shown whenever the legend is visible)
    if project.display.show_legend:
        _render_grid(painter, project, rect)

    # Render hidden-from-players elements at 25% opacity on top of everything visible
    if show_hidden:
        painter.setOpacity(0.25)
        for polygon in project.polygons:
            land_type = project.get_land_type(polygon.land_type_id)
            if not getattr(land_type, 'hidden_from_players', False):
                continue
            from PyQt6.QtCore import QPoint
            from PyQt6.QtGui import QPolygon
            qpoints = [QPoint(int(x), int(y)) for x, y in polygon.vertices]
            qpolygon = QPolygon(qpoints)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255), Qt.BrushStyle.SolidPattern))
            painter.drawPolygon(qpolygon)
            brush = fill_pattern_to_brush(land_type.pattern.value, land_type.color)
            pen = QPen(QColor(0, 0, 0), 1, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.setBrush(brush)
            painter.drawPolygon(qpolygon)
        for line in project.lines:
            line_type = project.get_line_type(line.line_type_id)
            if line_type is None or not getattr(line_type, 'hidden_from_players', False):
                continue
            pen = stroke_pattern_to_pen(line_type.pattern.value, line_type.color, width=2)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for i in range(len(line.vertices) - 1):
                x0, y0 = line.vertices[i]
                x1, y1 = line.vertices[i + 1]
                painter.drawLine(int(x0), int(y0), int(x1), int(y1))
        painter.setOpacity(1.0)

    # Render waypoint overlay lines (all or subset)
    wl_mode = getattr(project.display, "waypoint_lines_mode", "none")
    if wl_mode != "none" and len(project.waypoints) >= 2:
        if wl_mode == "all":
            subset = None
        else:
            keep_pct = _WP_LINES_PCT.get(wl_mode, 0.50)
            subset = _waypoint_line_subset(project, keep_pct=keep_pct)
        _render_waypoint_lines(painter, project, subset=subset)

    # Render waypoints as numbered circles
    if project.display.show_waypoints and project.waypoints:
        _render_waypoints(painter, project)

    # Render measurement line + land-type legend
    if project.display.show_legend:
        _render_measurement_line(painter, project, rect)
        _render_land_legend(painter, project, rect)


# ---------------------------------------------------------------------------
# Waypoint-line subset helpers
# ---------------------------------------------------------------------------

_SOME_MAX_DIST = 1000.0   # connections longer than this are never shown in subset modes

# Cycle order for waypoint-lines verbosity (mode strings used in project.display)
_WP_LINES_CYCLE = ["none", "all", "50pct", "35pct", "20pct"]
_WP_LINES_LABELS = {
    "none":  "Off",
    "all":   "All",
    "50pct": "50%",
    "35pct": "35%",
    "20pct": "20%",
}
# Keep fractions for each subset mode
_WP_LINES_PCT = {"50pct": 0.50, "35pct": 0.35, "20pct": 0.20}


def _waypoint_line_subset(project: "Project", keep_pct: float = 0.50) -> set[tuple[int, int]]:
    """Return (i, j) pairs to draw in subset modes.

    For every node independently:
      - Exclude connections whose effective distance exceeds _SOME_MAX_DIST.
      - Sort the remaining connections by distance.
      - Keep the shortest *keep_pct* fraction (at least 1 if any remain).
    A pair is included in the result if *either* endpoint keeps it.
    """
    import math as _math
    from tsp_mapper.core.distance import effective_distance

    wps = project.waypoints
    n = len(wps)
    if n < 2:
        return set()

    overrides = getattr(project, "distance_overrides", {}) or {}

    # Pre-compute effective distances for all pairs (respects overrides)
    pair_dist: dict[tuple[int, int], float] = {}
    for i in range(n):
        for j in range(i + 1, n):
            key = (i, j)
            if key in overrides:
                pair_dist[key] = float(overrides[key])
            else:
                pair_dist[key] = effective_distance(
                    (wps[i].x, wps[i].y), (wps[j].x, wps[j].y), project, step_px=5.0
                )

    kept: set[tuple[int, int]] = set()
    for i in range(n):
        # Eligible neighbours: effective distance within limit
        eligible = sorted(
            (pair_dist[(min(i, j), max(i, j))], (min(i, j), max(i, j)))
            for j in range(n)
            if j != i and pair_dist[(min(i, j), max(i, j))] <= _SOME_MAX_DIST
        )
        k = max(1, _math.ceil(len(eligible) * keep_pct)) if eligible else 0
        for _, pair in eligible[:k]:
            kept.add(pair)

    return kept


def _render_waypoints(painter: QPainter, project: "Project") -> None:
    """Draw each waypoint as a circle with its 1-based order number centered."""
    radius = 10
    font = QFont()
    font.setPointSizeF(max(6.0, radius * 0.9))
    font.setBold(True)
    painter.setFont(font)

    wl_mode = getattr(project.display, "waypoint_lines_mode", "none")
    show_value = wl_mode != "none"  # show gather-points value when lines are on

    value_font = QFont()
    value_font.setPointSizeF(9.0)

    for i, wp in enumerate(project.waypoints):
        cx, cy = int(wp.x), int(wp.y)

        # Fill circle
        painter.setPen(QPen(QColor(0, 0, 0), 2))
        painter.setBrush(QBrush(QColor(255, 200, 0, 220)))
        painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        # Number label
        painter.setFont(font)
        painter.setPen(QPen(QColor(0, 0, 0)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawText(
            QRectF(cx - radius, cy - radius, radius * 2, radius * 2),
            Qt.AlignmentFlag.AlignCenter,
            str(i + 1),
        )

        # Point value label (shown when waypoint lines/distances toggle is active)
        if show_value:
            wp_points = getattr(project.tsp, "waypoint_points", {}) or {}
            pts = wp_points.get(i, 100.0)
            painter.setFont(value_font)
            painter.setPen(QPen(QColor(0, 100, 0)))
            painter.drawText(
                QRectF(cx + radius + 2, cy - 8, 50, 16),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"{pts:g}pt",
            )


def _render_waypoint_lines(
    painter: QPainter,
    project: "Project",
    subset: "set[tuple[int, int]] | None" = None,
) -> None:
    """Draw lines between waypoint pairs, optionally filtered to *subset*.

    Args:
        subset: If *None*, draw all pairs.  Otherwise only draw pairs in the set.
    """
    wps = project.waypoints
    show_dist = project.display.show_waypoint_distances
    overrides = getattr(project, "distance_overrides", {}) or {}

    line_pen_normal   = QPen(QColor(50, 50, 200, 160), 1, Qt.PenStyle.DashLine)
    line_pen_override = QPen(QColor(210, 0, 0, 200),   2, Qt.PenStyle.SolidLine)
    text_pen_normal   = QPen(QColor(30, 30, 150))
    text_pen_override = QPen(QColor(180, 0, 0))

    font = QFont()
    font.setPointSizeF(14.0)
    painter.setFont(font)

    for i in range(len(wps)):
        for j in range(i + 1, len(wps)):
            if subset is not None and (i, j) not in subset:
                continue
            x0, y0 = wps[i].x, wps[i].y
            x1, y1 = wps[j].x, wps[j].y
            key = (i, j)
            is_override = key in overrides

            painter.setPen(line_pen_override if is_override else line_pen_normal)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(int(x0), int(y0), int(x1), int(y1))

            if show_dist:
                if is_override:
                    dist = overrides[key]
                else:
                    from tsp_mapper.core.distance import effective_distance
                    dist = effective_distance((x0, y0), (x1, y1), project, step_px=5.0)
                mid_x = (x0 + x1) / 2
                mid_y = (y0 + y1) / 2
                label = f"{dist:.1f}"
                painter.setPen(text_pen_override if is_override else text_pen_normal)
                painter.drawText(
                    QRectF(mid_x - 35, mid_y - 10, 70, 20),
                    Qt.AlignmentFlag.AlignCenter,
                    label,
                )


# ---------------------------------------------------------------------------
# Off-screen render at full map resolution
# ---------------------------------------------------------------------------

def render_to_qimage(project: "Project", options: RenderOptions) -> QImage:
    """
    Render the map (and selected overlays) to a QImage at full MapSpec resolution.

    The project's display state is temporarily overridden for the render so
    that the on-screen display is unaffected.

    Args:
        project: The project to render.
        options: Overlay selection; see RenderOptions.

    Returns:
        A QImage with Format_ARGB32 at project.map_spec width × height.
    """
    w = project.map_spec.width
    h = project.map_spec.height
    sf = max(1, int(options.upscale_factor))

    image = QImage(w * sf, h * sf, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.white)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if sf > 1:
        painter.scale(sf, sf)

    rect = QRect(0, 0, w, h)

    # Temporarily override display toggles
    saved = (
        project.display.show_waypoints,
        project.display.show_waypoint_lines,
        project.display.show_waypoint_distances,
        project.display.show_legend,
        project.display.waypoint_lines_mode,
    )
    project.display.show_waypoints = options.show_waypoints
    project.display.show_waypoint_lines = options.show_paths
    project.display.show_waypoint_distances = options.show_path_distances
    project.display.waypoint_lines_mode = "50pct" if options.show_paths else "none"
    project.display.show_legend = options.show_legend

    try:
        render_map(painter, project, rect, show_hidden=options.show_hidden)

        greedy  = options.tsp_result_greedy
        optimal = options.tsp_result_optimal
        idx = options.suboptimal_display_index
        if greedy is not None or optimal is not None:
            entries = []
            show_greedy = (idx == 0)
            if show_greedy and greedy is not None:
                _render_route_edges(painter, project, greedy, options.tsp_closed, _COLOR_GREEDY)
                entries.append(("Greedy",  _COLOR_GREEDY,  greedy,  options.tsp_closed))
            # Render the selected suboptimal top-route (if any)
            top_entries = _top_route_entries(optimal, options.tsp_closed, suboptimal_display_index=idx)
            for label, color, result, closed in reversed(top_entries):
                _render_route_edges(painter, project, result, closed, color, line_width=2)
            if optimal is not None:
                _render_route_edges(painter, project, optimal, options.tsp_closed, _COLOR_OPTIMAL)
                entries.append(("Optimal", _COLOR_OPTIMAL, optimal, options.tsp_closed))
            entries.extend(top_entries)
            _render_annotation_box(painter, entries)
        elif options.tsp_result is not None:
            # legacy single-result path
            _render_solution_overlay(painter, project, options.tsp_result, options.tsp_closed)
    finally:
        # Always restore display state
        (
            project.display.show_waypoints,
            project.display.show_waypoint_lines,
            project.display.show_waypoint_distances,
            project.display.show_legend,
            project.display.waypoint_lines_mode,
        ) = saved

    painter.end()
    return image


def _render_route_edges(
    painter: QPainter,
    project: "Project",
    tsp_result: Any,
    closed: bool,
    color: QColor,
    line_width: int = 3,
) -> None:
    """Draw route edges in the given colour. No annotation."""
    route = tsp_result.route
    wps = project.waypoints
    if len(route) < 2 or not wps:
        return
    pen = QPen(color, line_width, Qt.PenStyle.SolidLine)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    def _edge(i: int, j: int) -> None:
        if i < len(wps) and j < len(wps):
            painter.setPen(pen)
            painter.drawLine(int(wps[i].x), int(wps[i].y), int(wps[j].x), int(wps[j].y))

    for k in range(len(route) - 1):
        _edge(route[k], route[k + 1])
    if closed and len(route) >= 2:
        _edge(route[-1], route[0])


def _route_str(tsp_result: Any, closed: bool) -> str:
    """Build a human-readable route string like '1–5–2–4–3–1'."""
    nodes = [str(i + 1) for i in tsp_result.route]
    if closed and len(tsp_result.route) >= 2:
        nodes.append(str(tsp_result.route[0] + 1))
    return "\u2013".join(nodes)


def _top_route_entries(
    optimal: Any,
    closed: bool,
    suboptimal_display_index: int = -1,
) -> list[tuple[str, QColor, Any, bool]]:
    """Return at most one annotation entry for the selected suboptimal top-route rank.

    suboptimal_display_index:
      -1 or 0 → nothing (caller handles greedy separately)
      1–8     → top_routes[index] (rank index+1, 0-indexed)
    """
    if optimal is None or suboptimal_display_index <= 0:
        return []
    top_routes = getattr(optimal, "top_routes", [])
    if suboptimal_display_index >= len(top_routes):
        return []
    _, color, label = _TOP_ROUTE_DISPLAY[suboptimal_display_index - 1]
    return [(label, color, top_routes[suboptimal_display_index], closed)]


def _render_annotation_box(
    painter: QPainter,
    entries: list,   # list of (label: str, color: QColor, result: Any, closed: bool)
) -> None:
    """Draw a stacked info box at the top-left corner for one or more TSP results."""
    font = QFont()
    font.setPointSizeF(8.0)
    font.setBold(True)
    painter.setFont(font)

    row_h = 16
    swatch_w = 10
    pad = 5
    box_w = 460
    box_h = pad + len(entries) * row_h + pad // 2

    painter.fillRect(QRectF(8, 8, box_w, box_h), QColor(255, 255, 255, 210))

    for i, (label, color, result, closed) in enumerate(entries):
        y = 8 + pad // 2 + i * row_h
        # Colour swatch
        painter.fillRect(QRectF(12, y + 4, swatch_w, swatch_w), color)
        painter.setPen(QPen(QColor(0, 0, 0), 1))
        painter.drawRect(QRectF(12, y + 4, swatch_w, swatch_w))
        # Text
        text = f"{label}:  dist {result.total_distance:.2f}    {_route_str(result, closed)}"
        painter.setPen(QPen(QColor(0, 0, 0)))
        painter.drawText(
            QRectF(12 + swatch_w + 6, y, box_w - swatch_w - 22, row_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            text,
        )


def _render_solution_overlay(
    painter: QPainter,
    project: "Project",
    tsp_result: Any,
    closed: bool,
) -> None:
    """Draw the TSP-optimal path highlighted over the map and annotate total distance."""
    _render_route_edges(painter, project, tsp_result, closed, _COLOR_OPTIMAL)
    _render_annotation_box(painter, [("Route", _COLOR_OPTIMAL, tsp_result, closed)])


# ---------------------------------------------------------------------------
# Measurement line overlay
# ---------------------------------------------------------------------------

def _render_measurement_line(painter: QPainter, project: "Project", rect: QRect) -> None:
    """Draw two scale bars in the bottom-right corner of the map.

    Line 1: px_per_unit pixels wide  → "1 distance"
    Line 2: 5 × px_per_unit pixels wide → "5 distances"
    Both are right-anchored and positioned relative to the map rect.
    """
    px = project.map_spec.px_per_unit
    pad = max(15, int(px * 0.18))
    font_px = max(12, int(px * 0.14))
    tick_h = max(6, int(px * 0.08))

    # Exclusive right/bottom edges
    x_right = rect.x() + rect.width() - pad
    y_bottom = rect.y() + rect.height() - pad

    font = QFont()
    font.setPointSizeF(9.0)
    font.setBold(True)
    painter.setFont(font)

    # Cosmetic pen: width is always 2 device pixels regardless of canvas zoom
    pen = QPen(QColor(0, 0, 0), 2, Qt.PenStyle.SolidLine)
    pen.setCosmetic(True)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)

    row_gap = font_px + tick_h + 10  # vertical spacing between the two bars

    def _draw_bar(x_left: int, y: int, length: int, caption: str) -> None:
        painter.setPen(pen)
        painter.drawLine(x_left, y, x_right, y)
        painter.drawLine(x_left, y - tick_h, x_left, y + tick_h)
        painter.drawLine(x_right, y - tick_h, x_right, y + tick_h)
        painter.setPen(QPen(QColor(0, 0, 0)))
        painter.drawText(
            QRectF(x_left, y - font_px - 4, length, font_px + 2),
            Qt.AlignmentFlag.AlignCenter,
            caption,
        )

    # Line 2 (bottom): 5 × px_per_unit
    y2 = y_bottom
    _draw_bar(x_right - int(5 * px), y2, int(5 * px), "5")

    # Line 1 (above): 1 × px_per_unit
    y1 = y2 - row_gap
    _draw_bar(x_right - int(px), y1, int(px), "1")


# ---------------------------------------------------------------------------
# Land-type legend overlay
# ---------------------------------------------------------------------------

def _render_land_legend(painter: QPainter, project: "Project", rect: QRect) -> None:
    """Draw a legend box at the bottom-left listing all land types with their
    fill pattern, name and distance multiplier, and all line types with their
    stroke pattern, name and per-crossing overhead cost.
    Hidden-from-players types are excluded from the legend."""
    land_types = [lt for lt in project.land_types if not getattr(lt, 'hidden_from_players', False)]
    line_types  = [lt for lt in project.line_types  if not getattr(lt, 'hidden_from_players', False)]

    if not land_types and not line_types:
        return

    px = project.map_spec.px_per_unit
    pad = max(8, int(px * 0.08))
    sq = max(18, int(px * 0.20))       # swatch square / line-swatch height
    row_h = sq + 4
    font_px = max(8, int(px * 0.09))
    inner_pad = 5
    text_col_x = sq + inner_pad * 2    # x offset of text within box

    divider_h = inner_pad if line_types else 0  # gap between sections

    # Estimate box dimensions
    box_w = max(140, sq + inner_pad * 2 + int(px * 1.6))
    box_h = (
        inner_pad
        + len(land_types) * row_h
        + divider_h
        + len(line_types) * row_h
        + inner_pad
    )

    # Position at bottom-left
    box_x = rect.x() + pad
    box_y = rect.y() + rect.height() - pad - box_h

    # Background
    painter.fillRect(QRectF(box_x, box_y, box_w, box_h), QColor(220, 220, 220, 140))
    painter.setPen(QPen(QColor(0, 0, 0), 1))
    painter.drawRect(QRectF(box_x, box_y, box_w, box_h))

    font = QFont()
    font.setPixelSize(font_px)
    painter.setFont(font)

    # --- Land-type rows ---
    for row_idx, lt in enumerate(land_types):
        row_y = box_y + inner_pad + row_idx * row_h

        # Swatch: white base then pattern on top
        sq_rect = QRectF(box_x + inner_pad, row_y, sq, sq)
        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.setPen(QPen(QColor(0, 0, 0), 1))
        painter.drawRect(sq_rect)
        brush = fill_pattern_to_brush(lt.pattern.value, lt.color)
        painter.setBrush(brush)
        painter.setPen(QPen(QColor(0, 0, 0), 1))
        painter.drawRect(sq_rect)

        # Name + multiplier label
        label = f"{lt.name}  ×{lt.multiplier:g}"
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0)))
        painter.drawText(
            QRectF(box_x + text_col_x, row_y, box_w - text_col_x - inner_pad, sq),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )

    # --- Divider between land types and line types ---
    if line_types:
        divider_y = box_y + inner_pad + len(land_types) * row_h + inner_pad // 2
        painter.setPen(QPen(QColor(100, 100, 100), 1, Qt.PenStyle.SolidLine))
        painter.drawLine(
            int(box_x + inner_pad), int(divider_y),
            int(box_x + box_w - inner_pad), int(divider_y),
        )

    # --- Line-type rows ---
    lt_offset = inner_pad + len(land_types) * row_h + divider_h
    for row_idx, lt in enumerate(line_types):
        row_y = box_y + lt_offset + row_idx * row_h

        # Line swatch: small rectangle with the line drawn through the middle
        swatch_x = box_x + inner_pad
        swatch_mid_y = row_y + sq / 2
        pen = stroke_pattern_to_pen(lt.pattern.value, lt.color, width=max(1, sq // 6))
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(
            int(swatch_x), int(swatch_mid_y),
            int(swatch_x + sq), int(swatch_mid_y),
        )

        # Name + overhead label
        label = f"{lt.name}  +{lt.overhead:g}"
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0)))
        painter.drawText(
            QRectF(box_x + text_col_x, row_y, box_w - text_col_x - inner_pad, sq),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )
