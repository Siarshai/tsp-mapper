"""Tests for TSP solvers."""
import pytest
from tsp_mapper.core.tsp import (
    greedy,
    exhaustive,
    feasibility_warning,
    TSPResult,
    solve_tsp,
)


class TestFeasibilityWarning:
    """Tests for feasibility warning."""
    
    def test_small_n_no_warning(self):
        """n <= 10 returns False."""
        assert not feasibility_warning(1)
        assert not feasibility_warning(5)
        assert not feasibility_warning(10)
    
    def test_large_n_warning(self):
        """n > 10 returns True."""
        assert feasibility_warning(11)
        assert feasibility_warning(15)
        assert feasibility_warning(20)


class TestGreedySolver:
    """Tests for greedy TSP solver."""
    
    def test_single_node(self):
        """Single node has trivial solution."""
        matrix = [[0.0]]
        result = greedy(matrix, "round_trip", start=0)
        assert result.route == [0]
        assert result.total_distance == 0.0
        assert result.method == "greedy"
    
    def test_two_nodes_round_trip(self):
        """Two nodes round trip: go and return."""
        matrix = [
            [0.0, 5.0],
            [5.0, 0.0],
        ]
        result = greedy(matrix, "round_trip", start=0)
        assert result.route == [0, 1]
        assert result.total_distance == 10.0  # 5 + 5
    
    def test_two_nodes_open(self):
        """Two nodes open: go but don't return."""
        matrix = [
            [0.0, 5.0],
            [5.0, 0.0],
        ]
        result = greedy(matrix, "open", start=0)
        assert result.route == [0, 1]
        assert result.total_distance == 5.0
    
    def test_three_nodes_round_trip_simple(self):
        """Three nodes in a triangle."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        result = greedy(matrix, "round_trip", start=0)
        # Greedy from 0: nearest is 1 (dist 1), then 2 (dist 1), return to 0 (dist 2)
        assert result.route == [0, 1, 2]
        assert result.total_distance == 4.0  # 1 + 1 + 2
    
    def test_three_nodes_open(self):
        """Three nodes open path."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        result = greedy(matrix, "open", start=0)
        assert result.route == [0, 1, 2]
        assert result.total_distance == 2.0  # 1 + 1 (no return)
    
    def test_three_nodes_open_fixed(self):
        """Three nodes with fixed endpoints."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        result = greedy(matrix, "open_fixed", start=0, end=2)
        # From 0, greedy visits 1, then goes to end 2
        assert result.route == [0, 1, 2]
        assert result.total_distance == 2.0  # 1 + 1
    
    def test_invalid_start(self):
        """Invalid start index raises ValueError."""
        matrix = [[0.0, 1.0], [1.0, 0.0]]
        with pytest.raises(ValueError):
            greedy(matrix, "round_trip", start=5)
    
    def test_invalid_mode(self):
        """Invalid mode raises ValueError."""
        matrix = [[0.0, 1.0], [1.0, 0.0]]
        with pytest.raises(ValueError):
            greedy(matrix, "invalid", start=0)
    
    def test_four_nodes_asymmetric(self):
        """Four nodes with asymmetric costs."""
        matrix = [
            [0.0, 10.0, 5.0, 20.0],
            [10.0, 0.0, 15.0, 5.0],
            [5.0, 15.0, 0.0, 10.0],
            [20.0, 5.0, 10.0, 0.0],
        ]
        result = greedy(matrix, "round_trip", start=0)
        # From 0: nearest unvisited is 2 (5), from 2 nearest is 3 (10),
        # from 3 nearest is 1 (5), return to 0 (10)
        assert len(result.route) == 4
        assert result.route[0] == 0
        assert result.total_distance > 0


class TestExhaustiveSolver:
    """Tests for exhaustive (brute-force) TSP solver."""
    
    def test_single_node(self):
        """Single node trivial solution."""
        matrix = [[0.0]]
        result = exhaustive(matrix, "round_trip", start=0)
        assert result.route == [0]
        assert result.total_distance == 0.0
        assert result.method == "exhaustive"
    
    def test_two_nodes_round_trip(self):
        """Two nodes round trip."""
        matrix = [
            [0.0, 5.0],
            [5.0, 0.0],
        ]
        result = exhaustive(matrix, "round_trip", start=0)
        assert result.route == [0, 1]
        assert result.total_distance == 10.0
    
    def test_three_nodes_optimal(self):
        """Three nodes finds optimal route."""
        matrix = [
            [0.0, 1.0, 10.0],
            [1.0, 0.0, 2.0],
            [10.0, 2.0, 0.0],
        ]
        # From 0, optimal is 0 -> 1 -> 2 -> 0 (cost 1 + 2 + 10 = 13)
        # vs 0 -> 2 -> 1 -> 0 (cost 10 + 2 + 1 = 13)
        result = exhaustive(matrix, "round_trip", start=0)
        assert result.route == [0, 1, 2]
        assert result.total_distance == 13.0
    
    def test_three_nodes_open(self):
        """Three nodes open path."""
        matrix = [
            [0.0, 1.0, 10.0],
            [1.0, 0.0, 2.0],
            [10.0, 2.0, 0.0],
        ]
        result = exhaustive(matrix, "open", start=0)
        # Optimal open: 0 -> 1 -> 2 (cost 1 + 2 = 3)
        assert result.route == [0, 1, 2]
        assert result.total_distance == 3.0
    
    def test_three_nodes_open_fixed(self):
        """Three nodes with fixed endpoints."""
        matrix = [
            [0.0, 1.0, 10.0],
            [1.0, 0.0, 2.0],
            [10.0, 2.0, 0.0],
        ]
        result = exhaustive(matrix, "open_fixed", start=0, end=2)
        # Only intermediate is 1: 0 -> 1 -> 2 (cost 1 + 2 = 3)
        assert result.route == [0, 1, 2]
        assert result.total_distance == 3.0
    
    def test_four_nodes_permutations(self):
        """Four nodes explores multiple permutations."""
        matrix = [
            [0.0, 1.0, 4.0, 5.0],
            [1.0, 0.0, 2.0, 1.0],
            [4.0, 2.0, 0.0, 3.0],
            [5.0, 1.0, 3.0, 0.0],
        ]
        result = exhaustive(matrix, "round_trip", start=0)
        # Should find optimal route among all permutations
        assert len(result.route) == 4
        assert result.route[0] == 0
        assert result.method == "exhaustive"
    
    def test_cancellation(self):
        """Cancellation flag stops the search."""
        matrix = [
            [0.0, 1.0, 2.0, 3.0],
            [1.0, 0.0, 1.0, 2.0],
            [2.0, 1.0, 0.0, 1.0],
            [3.0, 2.0, 1.0, 0.0],
        ]
        
        cancel_called = [False]
        
        def cancel():
            cancel_called[0] = True
            return True
        
        with pytest.raises(ValueError, match="cancelled"):
            exhaustive(matrix, "round_trip", start=0, cancel_flag=cancel)
    
    def test_progress_callback(self):
        """Progress callback is called."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        
        progress_calls = []
        
        def progress(current, total):
            progress_calls.append((current, total))
        
        result = exhaustive(matrix, "round_trip", start=0, progress_callback=progress)
        # With 3 nodes, 1 intermediate, there's 1 permutation
        # So progress should be called once
        assert len(progress_calls) >= 1
        assert result.total_distance >= 0


class TestSolveTSP:
    """Tests for the main solve_tsp dispatcher."""
    
    def test_dispatch_to_greedy(self):
        """Dispatches to greedy solver."""
        matrix = [
            [0.0, 1.0],
            [1.0, 0.0],
        ]
        result = solve_tsp(matrix, "round_trip", start=0, method="greedy")
        assert result.method == "greedy"
    
    def test_dispatch_to_exhaustive(self):
        """Dispatches to exhaustive solver."""
        matrix = [
            [0.0, 1.0],
            [1.0, 0.0],
        ]
        result = solve_tsp(matrix, "round_trip", start=0, method="exhaustive")
        assert result.method == "exhaustive"
    
    def test_invalid_method(self):
        """Invalid method raises ValueError."""
        matrix = [[0.0, 1.0], [1.0, 0.0]]
        with pytest.raises(ValueError, match="Unknown method"):
            solve_tsp(matrix, "round_trip", start=0, method="invalid")


class TestComparisonGreedyVsExhaustive:
    """Compare greedy and exhaustive on small cases."""
    
    def test_four_nodes_both_methods(self):
        """Both methods find reasonable solutions on 4 nodes."""
        matrix = [
            [0.0, 1.0, 4.0, 5.0],
            [1.0, 0.0, 2.0, 1.0],
            [4.0, 2.0, 0.0, 3.0],
            [5.0, 1.0, 3.0, 0.0],
        ]
        
        greedy_result = greedy(matrix, "round_trip", start=0)
        exhaustive_result = exhaustive(matrix, "round_trip", start=0)
        
        # Exhaustive should find optimal (greedy might not)
        assert exhaustive_result.total_distance <= greedy_result.total_distance
    
    def test_three_nodes_both_methods_agree(self):
        """Both methods agree on 3 nodes."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        
        greedy_result = greedy(matrix, "round_trip", start=0)
        exhaustive_result = exhaustive(matrix, "round_trip", start=0)
        
        # For small matrices they should often agree
        assert abs(greedy_result.total_distance - exhaustive_result.total_distance) < 1e-6


class TestTSPModes:
    """Test different TSP modes across solvers."""
    
    def test_mode_round_trip_returns_to_start(self):
        """Round trip mode returns to starting node."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        
        greedy_result = greedy(matrix, "round_trip", start=0)
        exhaustive_result = exhaustive(matrix, "round_trip", start=0)
        
        # Both should have same start and only pass through other nodes once
        assert greedy_result.route[0] == 0
        assert exhaustive_result.route[0] == 0
        assert len(greedy_result.route) == 3
        assert len(exhaustive_result.route) == 3
    
    def test_mode_open_no_return(self):
        """Open mode does not return to start."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        
        greedy_result = greedy(matrix, "open", start=0)
        exhaustive_result = exhaustive(matrix, "open", start=0)
        
        # Open mode: distance should be less than round_trip (no return cost)
        greedy_round = greedy(matrix, "round_trip", start=0)
        assert greedy_result.total_distance < greedy_round.total_distance
    
    def test_mode_open_fixed_endpoint(self):
        """Open fixed mode reaches specified end node."""
        matrix = [
            [0.0, 1.0, 2.0],
            [1.0, 0.0, 1.0],
            [2.0, 1.0, 0.0],
        ]
        
        greedy_result = greedy(matrix, "open_fixed", start=0, end=2)
        exhaustive_result = exhaustive(matrix, "open_fixed", start=0, end=2)
        
        # Last node in route should be end
        assert greedy_result.route[-1] == 2
        assert exhaustive_result.route[-1] == 2
