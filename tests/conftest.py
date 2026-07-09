import sys
import os
import pytest

from PyQt6.QtWidgets import QApplication

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture(scope="session")
def qapp():
    """Create QApplication for testing."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


# ---------------------------------------------------------------------------
# Shared project fixtures (used by both unit and integration tests)
# ---------------------------------------------------------------------------

@pytest.fixture
def simple_project():
    """A minimal project with three waypoints on a uniform terrain."""
    from tsp_mapper.core.model import Project, MapSpec
    spec = MapSpec(width=400, height=200, px_per_unit=10.0)
    project = Project(map_spec=spec)
    project.add_waypoint(0.0, 100.0)
    project.add_waypoint(200.0, 100.0)
    project.add_waypoint(400.0, 100.0)
    return project


@pytest.fixture
def populated_project():
    """A project with terrain polygons, a line feature, and four waypoints."""
    from tsp_mapper.core.model import Project, MapSpec, Polygon, Line
    spec = MapSpec(width=500, height=500, px_per_unit=10.0)
    project = Project(map_spec=spec)

    lt = project.add_land_type("Forest", multiplier=1.5)
    ltype = project.add_line_type("River", overhead=1.0)

    project.polygons.append(
        Polygon(
            vertices=[(0, 0), (250, 0), (250, 500), (0, 500)],
            land_type_id=lt.id,
        )
    )
    project.lines.append(
        Line(vertices=[(250, 0), (250, 500)], line_type_id=ltype.id)
    )
    for x, y in [(50, 50), (450, 50), (450, 450), (50, 450)]:
        project.add_waypoint(float(x), float(y))
    return project


@pytest.fixture
def uniform_3x3_matrix():
    """Simple 3-node distance matrix: nodes on a horizontal line, spacing 10 units."""
    return [
        [0.0, 10.0, 20.0],
        [10.0, 0.0, 10.0],
        [20.0, 10.0, 0.0],
    ]
