"""Domain model for TSP Mapper."""
from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class FillPattern(enum.Enum):
    """Fill patterns for land-type display."""
    SOLID = "solid"
    HATCH_H = "hatch_h"
    HATCH_V = "hatch_v"
    HATCH_DIAG = "hatch_diag"
    CROSS = "cross"
    DOTS = "dots"
    DENSE3 = "dense3"
    DIAG_CROSS = "diag_cross"
    CONICAL_GRADIENT = "conical_gradient"
    RADIAL_GRADIENT = "radial_gradient"


class StrokePattern(enum.Enum):
    """Stroke patterns for line-type display."""
    SOLID = "solid"
    DASHED = "dashed"
    DOTTED = "dotted"
    DASH_DOT = "dash_dot"


# ---------------------------------------------------------------------------
# Map specification
# ---------------------------------------------------------------------------

@dataclass
class MapSpec:
    """Physical dimensions and scale of the map canvas."""
    width: int                  # pixels
    height: int                 # pixels
    px_per_unit: float = 100.0  # pixels per terrain unit

    def to_units(self, px: float) -> float:
        """Convert a pixel length to terrain units."""
        return px / self.px_per_unit


# ---------------------------------------------------------------------------
# Type definitions
# ---------------------------------------------------------------------------

def _new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class LandType:
    """A terrain category with a cost multiplier."""
    id: str
    name: str
    pattern: FillPattern
    color: tuple[int, int, int, int]  # RGBA 0-255
    multiplier: float = 1.0           # travel-cost multiplier
    hidden_from_players: bool = False  # if True: invisible to players, stacks on visible terrain


#: The implicit default land type; always available in a Project.
DEFAULT_LAND_TYPE_ID = "00000000-0000-0000-0000-000000000000"
DEFAULT_LAND_TYPE = LandType(
    id=DEFAULT_LAND_TYPE_ID,
    name="Open terrain",
    pattern=FillPattern.SOLID,
    color=(255, 255, 255, 255),
    multiplier=1.0,
)


@dataclass
class LineType:
    """A barrier/crossing category with a fixed overhead cost."""
    id: str
    name: str
    pattern: StrokePattern
    color: tuple[int, int, int, int]  # RGBA 0-255
    overhead: float                   # units added per crossing
    hidden_from_players: bool = False  # if True: invisible to players on exported maps


# ---------------------------------------------------------------------------
# Geometry primitives
# ---------------------------------------------------------------------------

Vertex = tuple[float, float]


@dataclass
class Polygon:
    """Closed polygon with an ordered vertex list and a land type reference."""
    vertices: list[Vertex]
    land_type_id: str = DEFAULT_LAND_TYPE_ID
    name: str = ""

    def insert_vertex(self, index: int, v: Vertex) -> None:
        """Insert *v* before *index*."""
        self.vertices.insert(index, v)

    def move_vertex(self, index: int, v: Vertex) -> None:
        """Replace vertex at *index* with *v*."""
        self.vertices[index] = v

    def remove_vertex(self, index: int) -> None:
        """Remove the vertex at *index*."""
        del self.vertices[index]


@dataclass
class Line:
    """Polyline with an ordered vertex list and a line type reference."""
    vertices: list[Vertex]
    line_type_id: str
    name: str = ""


@dataclass
class Waypoint:
    """A single waypoint; its order number equals its index in Project.waypoints."""
    x: float
    y: float
    name: str = ""


# ---------------------------------------------------------------------------
# Project settings
# ---------------------------------------------------------------------------

@dataclass
class TspSettings:
    mode: str = "round_trip"          # "round_trip" | "open" | "open_fixed" | "open_fixed_revisit" | "shortest_path" | "gather_loop" | "gather_path" | "gather_fixed"
    start_idx: Optional[int] = None   # fixed start waypoint index (open mode)
    end_idx: Optional[int] = None     # fixed end waypoint index (open mode)
    gather_threshold: float = 500.0   # point threshold for gather modes
    waypoint_points: dict = field(default_factory=dict)  # int index → float points; missing keys default to 100.0


@dataclass
class DisplayToggles:
    show_polygons: bool = True
    show_lines: bool = True
    show_waypoints: bool = True
    show_route: bool = True
    show_waypoint_lines: bool = False
    show_waypoint_distances: bool = False
    show_legend: bool = False
    # "none" | "all" | "some"  — controls the waypoint-lines overlay mode
    waypoint_lines_mode: str = "none"


# ---------------------------------------------------------------------------
# Project (root aggregate)
# ---------------------------------------------------------------------------

@dataclass
class Project:
    """Root aggregate for a TSP Mapper project."""
    map_spec: MapSpec
    schema_version: int = 1

    # Ordered collections (polygon order: first = highest priority)
    polygons: list[Polygon] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    waypoints: list[Waypoint] = field(default_factory=list)

    # Type registries (always includes the default land type)
    land_types: list[LandType] = field(
        default_factory=lambda: [DEFAULT_LAND_TYPE]
    )
    line_types: list[LineType] = field(default_factory=list)

    # Settings
    crossing_tolerance: float = 5.0   # px; snap radius for line-crossing detection
    tsp: TspSettings = field(default_factory=TspSettings)
    display: DisplayToggles = field(default_factory=DisplayToggles)

    # Manual distance overrides: normalized key (min_idx, max_idx) → distance value
    distance_overrides: dict = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Polygon ordering helpers (T2.2.1)
    # ------------------------------------------------------------------

    def move_polygon_up(self, index: int) -> None:
        """Move polygon at *index* one position toward the front (higher priority)."""
        if index <= 0 or index >= len(self.polygons):
            return
        self.polygons[index - 1], self.polygons[index] = (
            self.polygons[index], self.polygons[index - 1]
        )

    def move_polygon_down(self, index: int) -> None:
        """Move polygon at *index* one position toward the back (lower priority)."""
        if index < 0 or index >= len(self.polygons) - 1:
            return
        self.polygons[index], self.polygons[index + 1] = (
            self.polygons[index + 1], self.polygons[index]
        )

    def move_polygon_to(self, index: int, target: int) -> None:
        """Move polygon at *index* to *target* position."""
        polys = self.polygons
        if index < 0 or index >= len(polys):
            raise IndexError(f"index {index} out of range")
        target = max(0, min(target, len(polys) - 1))
        poly = polys.pop(index)
        polys.insert(target, poly)

    # ------------------------------------------------------------------
    # Waypoint operations (T2.2.2)
    # ------------------------------------------------------------------

    def add_waypoint(self, x: float, y: float) -> Waypoint:
        """Append a waypoint and return it."""
        wp = Waypoint(x=x, y=y)
        self.waypoints.append(wp)
        return wp

    def move_waypoint(self, index: int, x: float, y: float) -> None:
        """Update position of waypoint at *index*."""
        self.waypoints[index].x = x
        self.waypoints[index].y = y

    def delete_waypoint(self, index: int) -> None:
        """Remove waypoint at *index*; order numbers renumber automatically."""
        del self.waypoints[index]
        # Clamp TSP endpoint indices in case they referenced removed waypoint.
        n = len(self.waypoints)
        if self.tsp.start_idx is not None and self.tsp.start_idx >= n:
            self.tsp.start_idx = n - 1 if n > 0 else None
        if self.tsp.end_idx is not None and self.tsp.end_idx >= n:
            self.tsp.end_idx = n - 1 if n > 0 else None

    # ------------------------------------------------------------------
    # Land-type CRUD (T2.2.3)
    # ------------------------------------------------------------------

    def add_land_type(
        self,
        name: str,
        pattern: FillPattern = FillPattern.SOLID,
        color: tuple[int, int, int, int] = (128, 128, 128, 255),
        multiplier: float = 1.0,
        hidden_from_players: bool = False,
    ) -> LandType:
        lt = LandType(
            id=_new_id(), name=name, pattern=pattern,
            color=color, multiplier=multiplier,
            hidden_from_players=hidden_from_players,
        )
        self.land_types.append(lt)
        return lt

    def delete_land_type(self, land_type_id: str) -> None:
        """Delete a land type; affected polygons revert to the default."""
        if land_type_id == DEFAULT_LAND_TYPE_ID:
            raise ValueError("Cannot delete the default land type.")
        self.land_types = [lt for lt in self.land_types if lt.id != land_type_id]
        for poly in self.polygons:
            if poly.land_type_id == land_type_id:
                poly.land_type_id = DEFAULT_LAND_TYPE_ID

    def get_land_type(self, land_type_id: str) -> LandType:
        for lt in self.land_types:
            if lt.id == land_type_id:
                return lt
        return DEFAULT_LAND_TYPE

    # ------------------------------------------------------------------
    # Line-type CRUD (T2.2.3)
    # ------------------------------------------------------------------

    def add_line_type(
        self,
        name: str,
        pattern: StrokePattern = StrokePattern.SOLID,
        color: tuple[int, int, int, int] = (0, 0, 0, 255),
        overhead: float = 0.0,
        hidden_from_players: bool = False,
    ) -> LineType:
        lt = LineType(
            id=_new_id(), name=name, pattern=pattern,
            color=color, overhead=overhead,
            hidden_from_players=hidden_from_players,
        )
        self.line_types.append(lt)
        return lt

    def delete_line_type(self, line_type_id: str) -> None:
        """Delete a line type; affected lines are removed from the project."""
        self.line_types = [lt for lt in self.line_types if lt.id != line_type_id]
        self.lines = [ln for ln in self.lines if ln.line_type_id != line_type_id]

    def get_line_type(self, line_type_id: str) -> Optional[LineType]:
        for lt in self.line_types:
            if lt.id == line_type_id:
                return lt
        return None
