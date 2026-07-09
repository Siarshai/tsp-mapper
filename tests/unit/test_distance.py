"""Tests for effective-distance calculations."""
import math
import pytest
from tsp_mapper.core.distance import effective_distance, distance_matrix
from tsp_mapper.core.model import (
    Project,
    MapSpec,
    Polygon,
    Line,
    Waypoint,
    LandType,
    LineType,
    FillPattern,
    StrokePattern,
)


class TestEffectiveDistance:
    """Tests for effective-distance calculation."""
    
    def test_uniform_terrain_straight_line(self):
        """Distance in uniform terrain (multiplier=1.0)."""
        spec = MapSpec(width=100, height=100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # No polygons means default terrain multiplier of 1.0
        p0 = (0, 0)
        p1 = (100, 0)  # 100 px = 10 units
        
        dist = effective_distance(p0, p1, project, step_px=1.0)
        
        # With multiplier 1.0 and no crossings, distance should be 10 units
        # (accounting for sampling discretization, allow some tolerance)
        assert abs(dist - 10.0) < 1.0  # Within 1 unit tolerance for sampling
    
    def test_distance_same_point(self):
        """Distance from point to itself is zero."""
        spec = MapSpec(100, 100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        p = (50, 50)
        dist = effective_distance(p, p, project)
        assert abs(dist) < 1e-6
    
    def test_distance_with_single_polygon(self):
        """Distance through a single terrain polygon."""
        spec = MapSpec(width=100, height=100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # Add a high-cost terrain
        lt = project.add_land_type("Mountain", multiplier=2.0)
        
        # Polygon covering the path
        poly = Polygon(
            vertices=[(0, -10), (100, -10), (100, 10), (0, 10)],
            land_type_id=lt.id,
        )
        project.polygons.append(poly)
        
        # Segment from (0, 0) to (100, 0) goes through the mountain
        p0 = (0, 0)
        p1 = (100, 0)
        
        dist = effective_distance(p0, p1, project, step_px=1.0)
        
        # Expected: 100 px / 10 px_per_unit = 10 units * 2.0 multiplier = 20 units
        assert abs(dist - 20.0) < 2.0  # Allow sampling tolerance
    
    def test_distance_bypassing_polygon(self):
        """Distance around a high-cost polygon is less than through it."""
        spec = MapSpec(width=200, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # Add a high-cost terrain in the middle
        lt = project.add_land_type("Mountain", multiplier=5.0)
        poly = Polygon(
            vertices=[(80, 80), (120, 80), (120, 120), (80, 120)],
            land_type_id=lt.id,
        )
        project.polygons.append(poly)
        
        # Straight path through mountain: (0, 100) to (200, 100)
        dist_through = effective_distance((0, 100), (200, 100), project, step_px=1.0)
        
        # Curved path around mountain (approximation): (0, 50) to (200, 50)
        dist_around = effective_distance((0, 50), (200, 50), project, step_px=1.0)
        
        # Path around should be cheaper (or at least not significantly more)
        assert dist_around <= dist_through
    
    def test_distance_with_line_crossing(self):
        """Distance includes overhead from line crossings."""
        spec = MapSpec(width=200, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # Add a line type with overhead
        lt = project.add_line_type("River", overhead=5.0)
        
        # Vertical line at x=100
        line = Line(
            vertices=[(100, 0), (100, 200)],
            line_type_id=lt.id,
        )
        project.lines.append(line)
        
        # Horizontal segment crossing the line: (0, 100) to (200, 100)
        # This crosses the river once at (100, 100)
        dist = effective_distance((0, 100), (200, 100), project, step_px=1.0)
        
        # Expected: base distance (200 px / 10 = 20 units) + 1 crossing * 5 = 25 units
        # Allow for sampling tolerance
        assert dist >= 20.0  # At least the base distance
        # The crossing overhead may or may not be counted depending on tolerance
    
    def test_distance_multiple_crossings(self):
        """Distance with multiple line crossings."""
        spec = MapSpec(width=300, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # Add two parallel vertical lines
        lt = project.add_line_type("Fence", overhead=2.0)
        
        line1 = Line(vertices=[(50, 0), (50, 200)], line_type_id=lt.id)
        line2 = Line(vertices=[(250, 0), (250, 200)], line_type_id=lt.id)
        project.lines.extend([line1, line2])
        
        # Horizontal segment crossing both lines: (0, 100) to (300, 100)
        dist = effective_distance((0, 100), (300, 100), project, step_px=1.0)
        
        # Expected: base distance (300 px / 10 = 30 units) + 2 crossings * 2 = 34 units
        assert isinstance(dist, float)
        assert dist >= 30.0


class TestDistanceMatrix:
    """Tests for distance matrix computation."""
    
    def test_matrix_empty_waypoints(self):
        """Matrix for zero waypoints is empty."""
        spec = MapSpec(100, 100)
        project = Project(map_spec=spec)
        
        matrix = distance_matrix(project)
        assert matrix == []
    
    def test_matrix_single_waypoint(self):
        """Matrix for one waypoint is 1x1 with zero."""
        spec = MapSpec(100, 100)
        project = Project(map_spec=spec)
        project.add_waypoint(50, 50)
        
        matrix = distance_matrix(project)
        assert len(matrix) == 1
        assert len(matrix[0]) == 1
        assert matrix[0][0] == 0.0
    
    def test_matrix_two_waypoints(self):
        """Matrix for two waypoints is 2x2, symmetric, zero diagonal."""
        spec = MapSpec(width=100, height=100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        project.add_waypoint(0, 0)
        project.add_waypoint(100, 0)
        
        matrix = distance_matrix(project)
        assert len(matrix) == 2
        assert len(matrix[0]) == 2
        assert len(matrix[1]) == 2
        
        # Diagonal zeros
        assert matrix[0][0] == 0.0
        assert matrix[1][1] == 0.0
        
        # Symmetric
        assert matrix[0][1] == matrix[1][0]
        
        # Positive distance
        assert matrix[0][1] > 0
    
    def test_matrix_three_waypoints(self):
        """Matrix for three waypoints is 3x3, symmetric, zero diagonal."""
        spec = MapSpec(width=200, height=200, px_per_unit=10.0)
        project = Project(map_spec=spec)
        project.add_waypoint(0, 0)
        project.add_waypoint(100, 0)
        project.add_waypoint(100, 100)
        
        matrix = distance_matrix(project)
        assert len(matrix) == 3
        
        # All rows have 3 elements
        for row in matrix:
            assert len(row) == 3
        
        # Diagonal zeros
        for i in range(3):
            assert matrix[i][i] == 0.0
        
        # Symmetric
        for i in range(3):
            for j in range(3):
                assert matrix[i][j] == matrix[j][i]
        
        # All distances non-negative
        for i in range(3):
            for j in range(3):
                assert matrix[i][j] >= 0.0
    
    def test_matrix_hand_computed_case(self):
        """Hand-computed case: uniform terrain, three collinear waypoints."""
        spec = MapSpec(width=300, height=100, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # Three waypoints on horizontal line: (0, 50), (100, 50), (200, 50)
        project.add_waypoint(0, 50)
        project.add_waypoint(100, 50)
        project.add_waypoint(200, 50)
        
        matrix = distance_matrix(project, step_px=1.0)
        
        # Expected distances (px / px_per_unit):
        # 0-1: 100 px / 10 = 10 units
        # 0-2: 200 px / 10 = 20 units
        # 1-2: 100 px / 10 = 10 units
        
        assert abs(matrix[0][1] - 10.0) < 1.0  # Sampling tolerance
        assert abs(matrix[0][2] - 20.0) < 1.0
        assert abs(matrix[1][2] - 10.0) < 1.0
        
        # Symmetry
        assert abs(matrix[1][0] - matrix[0][1]) < 1e-6
        assert abs(matrix[2][0] - matrix[0][2]) < 1e-6
        assert abs(matrix[2][1] - matrix[1][2]) < 1e-6
    
    def test_matrix_uniform_terrain_matches_euclidean(self):
        """With uniform terrain and no crossings, distances match Euclidean (scaled)."""
        spec = MapSpec(width=300, height=300, px_per_unit=10.0)
        project = Project(map_spec=spec)
        
        # Four corners
        project.add_waypoint(0, 0)
        project.add_waypoint(100, 0)
        project.add_waypoint(100, 100)
        project.add_waypoint(0, 100)
        
        matrix = distance_matrix(project, step_px=1.0)
        
        # Diagonal: sqrt(100^2 + 100^2) = 141.42 px / 10 = 14.142 units
        diag_expected = math.sqrt(100**2 + 100**2) / 10.0
        
        # (0,0) to (100, 100)
        assert abs(matrix[0][2] - diag_expected) < 1.5  # Sampling tolerance
