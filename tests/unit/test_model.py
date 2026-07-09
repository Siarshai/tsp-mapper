"""Unit tests for tsp_mapper.core.model."""
import pytest
from tsp_mapper.core.model import (
    DEFAULT_LAND_TYPE,
    DEFAULT_LAND_TYPE_ID,
    FillPattern,
    LandType,
    Line,
    LineType,
    MapSpec,
    Polygon,
    Project,
    StrokePattern,
    TspSettings,
    Waypoint,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def base_project() -> Project:
    return Project(map_spec=MapSpec(width=1000, height=800))


@pytest.fixture
def project_with_types(base_project: Project):
    base_project.add_land_type("Forest", multiplier=1.5)
    base_project.add_land_type("Water", multiplier=3.0)
    base_project.add_line_type("Fence", overhead=2.0)
    return base_project


# ---------------------------------------------------------------------------
# MapSpec
# ---------------------------------------------------------------------------

class TestMapSpec:
    def test_to_units_default_scale(self):
        ms = MapSpec(width=500, height=400)
        assert ms.to_units(100) == pytest.approx(1.0)

    def test_to_units_custom_scale(self):
        ms = MapSpec(width=500, height=400, px_per_unit=50)
        assert ms.to_units(200) == pytest.approx(4.0)


# ---------------------------------------------------------------------------
# Default land type
# ---------------------------------------------------------------------------

class TestDefaultLandType:
    def test_default_always_present(self, base_project):
        ids = [lt.id for lt in base_project.land_types]
        assert DEFAULT_LAND_TYPE_ID in ids

    def test_default_cannot_be_deleted(self, base_project):
        with pytest.raises(ValueError):
            base_project.delete_land_type(DEFAULT_LAND_TYPE_ID)

    def test_get_unknown_id_returns_default(self, base_project):
        lt = base_project.get_land_type("does-not-exist")
        assert lt.id == DEFAULT_LAND_TYPE_ID


# ---------------------------------------------------------------------------
# Land-type CRUD
# ---------------------------------------------------------------------------

class TestLandTypeCRUD:
    def test_add_land_type(self, base_project):
        lt = base_project.add_land_type("Forest", multiplier=1.5)
        assert lt in base_project.land_types
        assert lt.multiplier == 1.5

    def test_delete_land_type_reverts_polygons(self, project_with_types):
        forest = next(lt for lt in project_with_types.land_types if lt.name == "Forest")
        poly = Polygon(vertices=[(0, 0), (1, 0), (1, 1)], land_type_id=forest.id)
        project_with_types.polygons.append(poly)

        project_with_types.delete_land_type(forest.id)

        assert forest not in project_with_types.land_types
        assert poly.land_type_id == DEFAULT_LAND_TYPE_ID

    def test_delete_nonexistent_land_type_is_noop(self, base_project):
        base_project.delete_land_type("ghost-id")
        assert len(base_project.land_types) == 1  # only default remains


# ---------------------------------------------------------------------------
# Line-type CRUD
# ---------------------------------------------------------------------------

class TestLineTypeCRUD:
    def test_add_line_type(self, base_project):
        lt = base_project.add_line_type("Fence", overhead=2.5)
        assert lt in base_project.line_types
        assert lt.overhead == 2.5

    def test_delete_line_type_removes_lines(self, project_with_types):
        fence = project_with_types.line_types[0]
        line = Line(vertices=[(0, 0), (10, 10)], line_type_id=fence.id)
        project_with_types.lines.append(line)

        project_with_types.delete_line_type(fence.id)

        assert fence not in project_with_types.line_types
        assert line not in project_with_types.lines

    def test_get_line_type_missing_returns_none(self, base_project):
        assert base_project.get_line_type("ghost") is None


# ---------------------------------------------------------------------------
# Polygon ordering
# ---------------------------------------------------------------------------

class TestPolygonOrdering:
    @pytest.fixture
    def project_with_polys(self, base_project):
        for i in range(4):
            base_project.polygons.append(
                Polygon(vertices=[(i, 0), (i + 1, 0), (i + 1, 1)])
            )
        return base_project

    def test_move_up(self, project_with_polys):
        p = project_with_polys.polygons[2]
        project_with_polys.move_polygon_up(2)
        assert project_with_polys.polygons[1] is p

    def test_move_down(self, project_with_polys):
        p = project_with_polys.polygons[1]
        project_with_polys.move_polygon_down(1)
        assert project_with_polys.polygons[2] is p

    def test_move_up_at_zero_is_noop(self, project_with_polys):
        order_before = list(project_with_polys.polygons)
        project_with_polys.move_polygon_up(0)
        assert project_with_polys.polygons == order_before

    def test_move_down_at_last_is_noop(self, project_with_polys):
        last = len(project_with_polys.polygons) - 1
        order_before = list(project_with_polys.polygons)
        project_with_polys.move_polygon_down(last)
        assert project_with_polys.polygons == order_before

    def test_move_to_index(self, project_with_polys):
        p = project_with_polys.polygons[3]
        project_with_polys.move_polygon_to(3, 0)
        assert project_with_polys.polygons[0] is p

    def test_move_to_clamps(self, project_with_polys):
        p = project_with_polys.polygons[0]
        project_with_polys.move_polygon_to(0, 999)
        assert project_with_polys.polygons[-1] is p


# ---------------------------------------------------------------------------
# Waypoint operations
# ---------------------------------------------------------------------------

class TestWaypointOps:
    def test_add_waypoint(self, base_project):
        wp = base_project.add_waypoint(10.0, 20.0)
        assert wp in base_project.waypoints
        assert base_project.waypoints.index(wp) == 0

    def test_order_by_index(self, base_project):
        wp0 = base_project.add_waypoint(0, 0)
        wp1 = base_project.add_waypoint(1, 1)
        assert base_project.waypoints[0] is wp0
        assert base_project.waypoints[1] is wp1

    def test_move_waypoint(self, base_project):
        base_project.add_waypoint(0, 0)
        base_project.move_waypoint(0, 5.0, 7.0)
        assert base_project.waypoints[0].x == 5.0
        assert base_project.waypoints[0].y == 7.0

    def test_delete_waypoint_renumbers(self, base_project):
        wp0 = base_project.add_waypoint(0, 0)
        wp1 = base_project.add_waypoint(1, 1)
        wp2 = base_project.add_waypoint(2, 2)
        base_project.delete_waypoint(1)
        assert base_project.waypoints == [wp0, wp2]

    def test_delete_clamps_tsp_start(self, base_project):
        base_project.add_waypoint(0, 0)
        base_project.add_waypoint(1, 1)
        base_project.tsp.start_idx = 1
        base_project.delete_waypoint(1)
        assert base_project.tsp.start_idx == 0  # clamped to last valid

    def test_delete_all_nulls_tsp_indices(self, base_project):
        base_project.add_waypoint(0, 0)
        base_project.tsp.start_idx = 0
        base_project.delete_waypoint(0)
        assert base_project.tsp.start_idx is None


# ---------------------------------------------------------------------------
# Vertex-level editing
# ---------------------------------------------------------------------------

class TestVertexEditing:
    def test_insert_vertex(self):
        poly = Polygon(vertices=[(0, 0), (2, 0)])
        poly.insert_vertex(1, (1, 0))
        assert poly.vertices == [(0, 0), (1, 0), (2, 0)]

    def test_move_vertex(self):
        poly = Polygon(vertices=[(0, 0), (1, 1)])
        poly.move_vertex(1, (2, 2))
        assert poly.vertices[1] == (2, 2)

    def test_remove_vertex(self):
        poly = Polygon(vertices=[(0, 0), (1, 0), (2, 0)])
        poly.remove_vertex(1)
        assert poly.vertices == [(0, 0), (2, 0)]
