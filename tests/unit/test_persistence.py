"""Unit tests for tsp_mapper.core.persistence."""
import pytest
from pathlib import Path

from tsp_mapper.core.model import (
    DEFAULT_LAND_TYPE_ID,
    FillPattern,
    Line,
    LineType,
    MapSpec,
    Polygon,
    Project,
    StrokePattern,
    Waypoint,
)
from tsp_mapper.core.persistence import (
    SchemaVersionError,
    load_project,
    projects_equal,
    save_project,
)


@pytest.fixture
def sample_project() -> Project:
    proj = Project(map_spec=MapSpec(width=800, height=600))
    forest = proj.add_land_type("Forest", multiplier=1.5)
    fence = proj.add_line_type("Fence", overhead=2.0)
    proj.polygons.append(Polygon(vertices=[(0, 0), (100, 0), (100, 100)], land_type_id=forest.id))
    proj.lines.append(Line(vertices=[(0, 0), (50, 50)], line_type_id=fence.id))
    proj.add_waypoint(10, 20)
    proj.add_waypoint(30, 40)
    return proj


class TestSaveLoad:
    def test_round_trip(self, sample_project, tmp_path):
        path = tmp_path / "project.pkl"
        save_project(sample_project, path)
        loaded = load_project(path)
        assert projects_equal(sample_project, loaded)

    def test_file_created(self, sample_project, tmp_path):
        path = tmp_path / "sub" / "project.pkl"
        save_project(sample_project, path)
        assert path.exists()

    def test_load_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_project(tmp_path / "ghost.pkl")

    def test_schema_version_preserved(self, sample_project, tmp_path):
        path = tmp_path / "project.pkl"
        save_project(sample_project, path)
        loaded = load_project(path)
        assert loaded.schema_version == 1

    def test_future_schema_raises(self, sample_project, tmp_path):
        sample_project.schema_version = 999
        path = tmp_path / "future.pkl"
        save_project(sample_project, path)
        with pytest.raises(SchemaVersionError):
            load_project(path)

    def test_waypoints_preserved(self, sample_project, tmp_path):
        path = tmp_path / "project.pkl"
        save_project(sample_project, path)
        loaded = load_project(path)
        assert len(loaded.waypoints) == 2
        assert loaded.waypoints[0].x == 10
        assert loaded.waypoints[1].y == 40

    def test_land_types_preserved(self, sample_project, tmp_path):
        path = tmp_path / "project.pkl"
        save_project(sample_project, path)
        loaded = load_project(path)
        names = [lt.name for lt in loaded.land_types]
        assert "Open terrain" in names
        assert "Forest" in names

    def test_projects_equal_helper(self, sample_project, tmp_path):
        path = tmp_path / "project.pkl"
        save_project(sample_project, path)
        loaded = load_project(path)
        assert projects_equal(sample_project, loaded)
        # Mutate loaded and verify inequality
        loaded.map_spec.width = 9999
        assert not projects_equal(sample_project, loaded)
