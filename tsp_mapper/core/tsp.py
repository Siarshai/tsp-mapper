"""Traveling Salesman Problem (TSP) solvers."""
from __future__ import annotations

import heapq
import logging
import math
from dataclasses import dataclass, field
from typing import Callable, Optional

log = logging.getLogger(__name__)


@dataclass
class TSPResult:
    """Result of a TSP solve operation."""
    route: list[int]              # Waypoint indices in order
    total_distance: float         # Sum of edge distances
    method: str                   # "greedy" or "exhaustive"
    # Up to 12 best routes found by exhaustive search (sorted ascending by distance).
    # top_routes[0] is the same as route/total_distance (the best).
    # Empty for greedy results.
    top_routes: list["TSPResult"] = field(default_factory=list)


#: How many top routes the exhaustive solvers keep track of.
TOP_K_ROUTES: int = 12


# Edges with distance above this threshold are treated as impassable.
MAX_EDGE_DISTANCE: float = 10_000.0


def feasibility_warning(n: int) -> bool:
    """
    Check if exhaustive search is feasible for n waypoints.
    
    Args:
        n: Number of waypoints.
    
    Returns:
        True if exhaustive search is risky (n > 10), False otherwise.
    """
    return n > 10


def greedy(
    matrix: list[list[float]],
    mode: str,
    start: int,
    end: Optional[int] = None,
) -> TSPResult:
    """
    Greedy nearest-neighbor TSP solver.
    
    Starts at `start`, greedily visits the nearest unvisited node, and
    returns according to the mode:
    - "round_trip": return to start
    - "open": end at last visited node
    - "open_fixed": end at `end` node
    
    Args:
        matrix: Symmetric NxN distance matrix.
        mode: "round_trip", "open", or "open_fixed".
        start: Starting waypoint index (0-indexed).
        end: Ending waypoint index (required for "open_fixed").
    
    Returns:
        TSPResult with the greedy route and total distance.
    """
    n = len(matrix)
    if n == 0:
        return TSPResult(route=[], total_distance=0.0, method="greedy")
    
    if start < 0 or start >= n:
        raise ValueError(f"start {start} out of range [0, {n})")
    
    if mode == "open_fixed":
        if end is None or end < 0 or end >= n:
            raise ValueError(f"end {end} out of range [0, {n})")
    
    # Start at the start node
    route = [start]
    visited = {start}
    current = start
    total_distance = 0.0
    
    # For open_fixed, exclude end from greedy traversal
    nodes_to_visit = n - 1 if mode != "open_fixed" else n - 2
    
    # Visit intermediate nodes greedily
    for _ in range(nodes_to_visit):
        # Find nearest unvisited node (excluding end for open_fixed)
        nearest = None
        nearest_dist = float('inf')
        
        for candidate in range(n):
            if candidate not in visited and (mode != "open_fixed" or candidate != end):
                dist = matrix[current][candidate]
                if dist <= MAX_EDGE_DISTANCE and dist < nearest_dist:
                    nearest_dist = dist
                    nearest = candidate
        
        if nearest is not None:
            route.append(nearest)
            visited.add(nearest)
            total_distance += nearest_dist
            current = nearest
        else:
            # No reachable unvisited node — path is impossible
            return TSPResult(route=route, total_distance=float('inf'), method="greedy")
    
    # Return according to mode
    if mode == "round_trip":
        # Return to start
        edge = matrix[current][start]
        if edge > MAX_EDGE_DISTANCE:
            return TSPResult(route=route, total_distance=float('inf'), method="greedy")
        total_distance += edge
    elif mode == "open":
        # Stay at last node
        pass
    elif mode == "open_fixed":
        # Go to end node
        edge = matrix[current][end]
        if edge > MAX_EDGE_DISTANCE:
            return TSPResult(route=route, total_distance=float('inf'), method="greedy")
        total_distance += edge
        route.append(end)
    else:
        raise ValueError(f"Unknown mode: {mode}")
    
    return TSPResult(route=route, total_distance=total_distance, method="greedy")


def exhaustive(
    matrix: list[list[float]],
    mode: str,
    start: int,
    end: Optional[int] = None,
    cancel_flag: Optional[Callable[[], bool]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> TSPResult:
    """
    Exhaustive TSP solver (brute force over all permutations).
    
    Evaluates all permutations of intermediate nodes and finds the route
    with minimum total distance.  Maintains up to ``TOP_K_ROUTES`` best
    routes (accessible via ``TSPResult.top_routes``).
    
    Args:
        matrix: Symmetric NxN distance matrix.
        mode: "round_trip", "open", or "open_fixed".
        start: Starting waypoint index.
        end: Ending waypoint index (required for "open_fixed").
        cancel_flag: Callable that returns True to cancel the search.
        progress_callback: Callable(current, total) for progress reporting.
    
    Returns:
        TSPResult with the optimal route and top_routes populated.
    
    Raises:
        ValueError: If cancelled via cancel_flag.
    """
    n = len(matrix)
    if n == 0:
        return TSPResult(route=[], total_distance=0.0, method="exhaustive")
    
    if start < 0 or start >= n:
        raise ValueError(f"start {start} out of range [0, {n})")
    
    if mode == "open_fixed":
        if end is None or end < 0 or end >= n:
            raise ValueError(f"end {end} out of range [0, {n})")
    
    # Intermediate nodes to permute (excluding fixed endpoints)
    if mode == "open_fixed":
        intermediate = [i for i in range(n) if i != start and i != end]
    else:
        intermediate = [i for i in range(n) if i != start]

    total_perms = math.factorial(len(intermediate))

    # top_k_buf: sorted ascending by distance, at most TOP_K_ROUTES entries.
    # Each entry is (distance, route_copy).
    top_k_buf: list[tuple[float, list[int]]] = []

    completed = [0]

    # For round_trip: tracks canonical forms of already-recorded routes to avoid
    # storing both a route and its directional reverse (which have equal cost on
    # a symmetric matrix and represent the same physical cycle).
    seen_canonical: set[tuple[int, ...]] = set()

    # Backtracking state (mutated in-place for efficiency)
    visited: set[int] = {start}
    route: list[int] = [start]

    def _prune_threshold() -> float:
        """Worst distance in top-K buffer; used as pruning bound."""
        return top_k_buf[-1][0] if len(top_k_buf) >= TOP_K_ROUTES else float('inf')

    def _record(dist: float, complete_route: list[int]) -> None:
        """Insert a complete route into the top-K buffer if it qualifies."""
        if mode == "round_trip":
            # Canonical form: intermediates (route[1:]) vs its reverse; pick the
            # lexicographically smaller tuple so that a cycle and its reversal map
            # to the same key.
            intermediates = tuple(complete_route[1:])
            canonical = min(intermediates, intermediates[::-1])
            if canonical in seen_canonical:
                return
        if dist < _prune_threshold():
            top_k_buf.append((dist, complete_route))
            top_k_buf.sort(key=lambda x: x[0])
            if len(top_k_buf) > TOP_K_ROUTES:
                top_k_buf.pop()
            if mode == "round_trip":
                seen_canonical.add(canonical)

    def _recurse(current: int, dist: float) -> None:
        if len(visited) == len(intermediate) + 1:  # all intermediate nodes placed
            # Try to close/finish the route
            if mode == "round_trip":
                edge = matrix[current][start]
                if edge <= MAX_EDGE_DISTANCE:
                    _record(dist + edge, route[:])
            elif mode == "open":
                _record(dist, route[:])
            elif mode == "open_fixed":
                edge = matrix[current][end]
                if edge <= MAX_EDGE_DISTANCE:
                    _record(dist + edge, route[:] + [end])
            completed[0] += 1
            if progress_callback is not None:
                progress_callback(completed[0], total_perms)
            return

        for node in intermediate:
            if node in visited:
                continue

            if cancel_flag is not None and cancel_flag():
                raise ValueError("TSP search cancelled")

            edge = matrix[current][node]
            if edge > MAX_EDGE_DISTANCE:
                continue  # impassable — prune branch

            new_dist = dist + edge
            if new_dist >= _prune_threshold():
                continue  # cannot improve top-K — prune branch

            visited.add(node)
            route.append(node)
            _recurse(node, new_dist)
            route.pop()
            visited.discard(node)

    _recurse(start, 0.0)

    if not top_k_buf:
        return TSPResult(route=[start], total_distance=float('inf'), method="exhaustive")

    best_dist, best_route = top_k_buf[0]
    top_routes = [
        TSPResult(route=r, total_distance=d, method="exhaustive")
        for d, r in top_k_buf
    ]
    return TSPResult(route=best_route, total_distance=best_dist, method="exhaustive",
                     top_routes=top_routes)


def solve_tsp(
    matrix: list[list[float]],
    mode: str = "round_trip",
    start: int = 0,
    end: Optional[int] = None,
    method: str = "greedy",
    cancel_flag: Optional[Callable[[], bool]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> TSPResult:
    """
    Solve the TSP using the specified method.
    
    This is the main entry point for TSP solving. It dispatches to either
    the greedy or exhaustive solver.
    
    Args:
        matrix: Symmetric NxN distance matrix.
        mode: "round_trip", "open", or "open_fixed".
        start: Starting waypoint index.
        end: Ending waypoint index (required for "open_fixed").
        method: "greedy" or "exhaustive".
        cancel_flag: Callable that returns True to request cancellation.
        progress_callback: Callable(current, total) for progress reporting.
    
    Returns:
        TSPResult with the solved route.
    
    Raises:
        ValueError: If inputs are invalid or search is cancelled.
    """
    if method == "greedy":
        return greedy(matrix, mode, start, end)
    elif method == "exhaustive":
        n = len(matrix)
        if feasibility_warning(n):
            log.warning("Exhaustive TSP with %d waypoints may be very slow (n > 10)", n)
        return exhaustive(matrix, mode, start, end, cancel_flag, progress_callback)
    else:
        raise ValueError(f"Unknown method: {method}")


def gather_greedy(
    matrix: list[list[float]],
    points: list[float],
    threshold: float,
    mode: str,
) -> TSPResult:
    """
    Greedy gather-points solver.

    Starts at node 0, greedily visits the nearest unvisited node by distance,
    collecting waypoint points along the way, until the accumulated points meet
    or exceed *threshold*.

    Args:
        matrix: Symmetric NxN distance matrix.
        points: Per-waypoint point values (index-aligned with matrix).
        threshold: Minimum total points required.
        mode: "gather_loop" (return to start) or "gather_path" (stop in place).

    Returns:
        TSPResult with the greedy route and total distance, or total_distance=inf
        if the threshold cannot be reached (insufficient total points or no
        reachable path to collect enough points).
    """
    n = len(matrix)
    if n == 0:
        return TSPResult(route=[], total_distance=float('inf'), method="greedy")

    # Fast check: is there even enough total points on the map?
    if sum(points) < threshold:
        return TSPResult(route=[0], total_distance=float('inf'), method="greedy")

    start = 0

    # --- Fixed-endpoint variant: start=0, must end at n-1 ---
    if mode == "gather_fixed":
        end_node = n - 1
        route: list[int] = [start]
        visited: set[int] = {start, end_node}  # reserve end_node for last hop
        current = start
        total_distance = 0.0
        accumulated_points = points[start]

        # Collect intermediates until end_node's points will push us over threshold
        while accumulated_points + points[end_node] < threshold:
            nearest = None
            nearest_dist = float('inf')
            for candidate in range(n):
                if candidate not in visited:
                    dist = matrix[current][candidate]
                    if dist <= MAX_EDGE_DISTANCE and dist < nearest_dist:
                        nearest_dist = dist
                        nearest = candidate
            if nearest is None:
                return TSPResult(route=route, total_distance=float('inf'), method="greedy")
            route.append(nearest)
            visited.add(nearest)
            total_distance += nearest_dist
            accumulated_points += points[nearest]
            current = nearest

        # Mandatory hop to end_node
        edge = matrix[current][end_node]
        if edge > MAX_EDGE_DISTANCE:
            return TSPResult(route=route, total_distance=float('inf'), method="greedy")
        total_distance += edge
        route.append(end_node)
        return TSPResult(route=route, total_distance=total_distance, method="greedy")

    # --- Loop / path variants ---
    route = [start]
    visited = {start}
    current = start
    total_distance = 0.0
    accumulated_points = points[start]

    while accumulated_points < threshold:
        # Find nearest unvisited node by distance
        nearest = None
        nearest_dist = float('inf')
        for candidate in range(n):
            if candidate not in visited:
                dist = matrix[current][candidate]
                if dist <= MAX_EDGE_DISTANCE and dist < nearest_dist:
                    nearest_dist = dist
                    nearest = candidate

        if nearest is None:
            # No reachable unvisited node — threshold cannot be met
            return TSPResult(route=route, total_distance=float('inf'), method="greedy")

        route.append(nearest)
        visited.add(nearest)
        total_distance += nearest_dist
        accumulated_points += points[nearest]
        current = nearest

    # Threshold met; close loop if required
    if mode == "gather_loop":
        edge = matrix[current][start]
        if edge > MAX_EDGE_DISTANCE:
            return TSPResult(route=route, total_distance=float('inf'), method="greedy")
        total_distance += edge

    return TSPResult(route=route, total_distance=total_distance, method="greedy")


def gather_exhaustive(
    matrix: list[list[float]],
    points: list[float],
    threshold: float,
    mode: str,
    cancel_flag: Optional[Callable[[], bool]] = None,
) -> TSPResult:
    """
    Exhaustive (branch-and-bound) gather-points solver.

    Explores all orderings of all subsets of waypoints starting at node 0,
    finding the minimum-distance route whose accumulated points meet or exceed
    *threshold*.  Maintains up to ``TOP_K_ROUTES`` best routes.

    Args:
        matrix: Symmetric NxN distance matrix.
        points: Per-waypoint point values (index-aligned with matrix).
        threshold: Minimum total points required.
        mode: "gather_loop" (return to start) or "gather_path" (stop in place).
        cancel_flag: Callable that returns True to cancel the search.

    Returns:
        TSPResult with the optimal route, top_routes populated.

    Raises:
        ValueError: If cancelled via cancel_flag.
    """
    n = len(matrix)
    if n == 0:
        return TSPResult(route=[], total_distance=float('inf'), method="exhaustive")

    if sum(points) < threshold:
        return TSPResult(route=[0], total_distance=float('inf'), method="exhaustive")

    start = 0

    # top_k_buf: sorted ascending by distance, at most TOP_K_ROUTES entries.
    top_k_buf: list[tuple[float, list[int]]] = []

    # For gather_loop: deduplicate cycles that are directional reverses of each other.
    seen_canonical: set[tuple[int, ...]] = set()

    def _prune_threshold() -> float:
        return top_k_buf[-1][0] if len(top_k_buf) >= TOP_K_ROUTES else float('inf')

    def _record(dist: float, complete_route: list[int]) -> None:
        if mode == "gather_loop":
            intermediates = tuple(complete_route[1:])
            canonical = min(intermediates, intermediates[::-1])
            if canonical in seen_canonical:
                return
        if dist < _prune_threshold():
            top_k_buf.append((dist, complete_route))
            top_k_buf.sort(key=lambda x: x[0])
            if len(top_k_buf) > TOP_K_ROUTES:
                top_k_buf.pop()
            if mode == "gather_loop":
                seen_canonical.add(canonical)

    visited: set[int] = {start}
    route: list[int] = [start]

    # --- Fixed-endpoint variant: start=0, must end at n-1 ---
    if mode == "gather_fixed":
        end_node = n - 1
        visited.add(end_node)  # reserve end_node; explored only as the final hop

        def _recurse_fixed(current: int, dist: float, collected: float) -> None:
            if cancel_flag is not None and cancel_flag():
                raise ValueError("Gather search cancelled")

            # Always try closing to end_node; it contributes its points
            if collected + points[end_node] >= threshold:
                edge = matrix[current][end_node]
                if edge <= MAX_EDGE_DISTANCE:
                    _record(dist + edge, route[:] + [end_node])

            # Prune: already can't improve top-K
            if dist >= _prune_threshold():
                return

            # Explore intermediate nodes only (not start=0, not end_node=n-1)
            for node in range(1, n - 1):
                if node in visited:
                    continue
                edge = matrix[current][node]
                if edge > MAX_EDGE_DISTANCE:
                    continue
                new_dist = dist + edge
                if new_dist >= _prune_threshold():
                    continue
                visited.add(node)
                route.append(node)
                _recurse_fixed(node, new_dist, collected + points[node])
                route.pop()
                visited.discard(node)

        _recurse_fixed(start, 0.0, points[start])

        if not top_k_buf:
            return TSPResult(route=[start], total_distance=float('inf'), method="exhaustive")
        best_dist, best_route = top_k_buf[0]
        top_routes = [TSPResult(route=r, total_distance=d, method="exhaustive") for d, r in top_k_buf]
        return TSPResult(route=best_route, total_distance=best_dist, method="exhaustive",
                         top_routes=top_routes)

    # --- Loop / path variants ---
    def _recurse(current: int, dist: float, collected: float) -> None:
        if cancel_flag is not None and cancel_flag():
            raise ValueError("Gather search cancelled")

        # If threshold met, try recording this route
        if collected >= threshold:
            if mode == "gather_loop":
                edge = matrix[current][start]
                if edge <= MAX_EDGE_DISTANCE:
                    _record(dist + edge, route[:])
            else:  # gather_path
                _record(dist, route[:])
            # Do not return early: triangle-inequality violations mean a detour
            # through an extra node could make the closing edge cheaper.

        # Prune: already can't improve top-K
        if dist >= _prune_threshold():
            return

        for node in range(n):
            if node in visited:
                continue
            edge = matrix[current][node]
            if edge > MAX_EDGE_DISTANCE:
                continue
            new_dist = dist + edge
            if new_dist >= _prune_threshold():
                continue
            visited.add(node)
            route.append(node)
            _recurse(node, new_dist, collected + points[node])
            route.pop()
            visited.discard(node)

    _recurse(start, 0.0, points[start])

    if not top_k_buf:
        return TSPResult(route=[start], total_distance=float('inf'), method="exhaustive")

    best_dist, best_route = top_k_buf[0]
    top_routes = [TSPResult(route=r, total_distance=d, method="exhaustive") for d, r in top_k_buf]
    return TSPResult(route=best_route, total_distance=best_dist, method="exhaustive",
                     top_routes=top_routes)


def all_pairs_shortest_paths(
    matrix: list[list[float]],
) -> tuple[list[list[float]], list[list[list[int]]]]:
    """
    Compute all-pairs shortest paths allowing travel through intermediate waypoints.

    For every ordered pair (src, dst) finds the minimum-cost route that may pass
    through any subset of the other nodes.  Cycles are never beneficial on a
    graph with non-negative weights, so each sub-path visits every node at most
    once.

    The search is a recursive DFS with branch-and-bound pruning.  The direct
    edge distance ``matrix[src][dst]`` is used as the initial upper bound so
    that many branches are pruned immediately.

    Impassable edges (distance > MAX_EDGE_DISTANCE) are ignored.

    Args:
        matrix: Symmetric N×N distance matrix of direct effective distances.

    Returns:
        sp_dist:   N×N matrix of shortest inter-node distances.
        sp_routes: N×N matrix; ``sp_routes[i][j]`` is the ordered list of node
                   indices forming the shortest path from i to j.
    """
    n = len(matrix)

    # Initialise with direct distances; clamp impassable edges to inf
    sp_dist: list[list[float]] = [
        [matrix[i][j] if matrix[i][j] <= MAX_EDGE_DISTANCE else float('inf')
         for j in range(n)]
        for i in range(n)
    ]
    sp_routes: list[list[list[int]]] = [
        [[i, j] if i != j else [i] for j in range(n)]
        for i in range(n)
    ]
    for i in range(n):
        sp_dist[i][i] = 0.0
        sp_routes[i][i] = [i]

    for src in range(n):
        for dst in range(n):
            if src == dst:
                continue

            # Mutable cells shared across the recursive closure
            best: list[float] = [sp_dist[src][dst]]
            best_route: list[list[int]] = [sp_routes[src][dst][:]]

            in_path = [False] * n
            in_path[src] = True
            path: list[int] = [src]

            # Capture dst via default argument to avoid late-binding issues
            def _dfs(current: int, dist_so_far: float, _dst: int = dst) -> None:
                for nxt in range(n):
                    if in_path[nxt]:
                        continue
                    edge = matrix[current][nxt]
                    if edge > MAX_EDGE_DISTANCE:
                        continue
                    new_dist = dist_so_far + edge
                    if new_dist >= best[0]:
                        continue  # prune: cannot improve current best
                    in_path[nxt] = True
                    path.append(nxt)
                    if nxt == _dst:
                        best[0] = new_dist
                        best_route[0] = path[:]
                        # Do not recurse further from dst
                    else:
                        _dfs(nxt, new_dist, _dst)
                    path.pop()
                    in_path[nxt] = False

            _dfs(src, 0.0)

            sp_dist[src][dst] = best[0]
            sp_routes[src][dst] = best_route[0]

    return sp_dist, sp_routes


def _expand_route(
    high_level: list[int],
    sp_routes: list[list[list[int]]],
) -> list[int]:
    """Expand a high-level node sequence into the full traversal path.

    Each consecutive hop ``(a, b)`` in *high_level* is replaced by
    ``sp_routes[a][b]``, stitching the sub-paths together (the shared
    boundary node is included only once).
    """
    if not high_level:
        return []
    full: list[int] = [high_level[0]]
    for i in range(len(high_level) - 1):
        sub = sp_routes[high_level[i]][high_level[i + 1]]
        full.extend(sub[1:])
    return full


def solve_with_revisiting(
    matrix: list[list[float]],
    mode: str,
    start: int = 0,
    end: Optional[int] = None,
    points: Optional[list[float]] = None,
    threshold: float = 0.0,
    cancel_flag: Optional[Callable[[], bool]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> tuple["TSPResult", "TSPResult"]:
    """
    Solve any TSP or gather mode with waypoint revisiting allowed.

    The algorithm:
    1. Compresses the distance matrix via ``all_pairs_shortest_paths`` so that
       the cost between every pair of nodes reflects the true shortest route
       through intermediate waypoints.
    2. Runs the standard greedy + exhaustive solvers for the requested *mode*
       on the compressed matrix.
    3. Expands every high-level route back to the full traversal path
       (re-inserting any intermediate waypoints that were "skipped over").

    Works for all TSP modes (``round_trip``, ``open``, ``open_fixed``) and all
    gather modes (``gather_loop``, ``gather_path``, ``gather_fixed``).

    Args:
        matrix:    Symmetric N×N direct effective-distance matrix.
        mode:      TSP or gather mode string.
        start:     Starting waypoint index (default 0).
        end:       Ending waypoint index (used for ``open_fixed``; defaults to n-1).
        points:    Per-waypoint point values (gather modes only).
        threshold: Point threshold (gather modes only).
        cancel_flag:        Callable returning True to cancel exhaustive search.
        progress_callback:  Callable(current, total) for progress reporting.

    Returns:
        ``(greedy_result, optimal_result)`` — both TSPResult objects carry
        expanded routes (including revisited nodes).
    """
    _GATHER_MODES = {"gather_loop", "gather_path", "gather_fixed"}

    n = len(matrix)
    sp_dist, sp_routes = all_pairs_shortest_paths(matrix)

    if mode in _GATHER_MODES:
        pts = points if points is not None else [100.0] * n
        greedy_hl  = gather_greedy(sp_dist, pts, threshold, mode)
        optimal_hl = gather_exhaustive(sp_dist, pts, threshold, mode, cancel_flag=cancel_flag)
    else:
        _end = end if end is not None else (n - 1 if mode == "open_fixed" else None)
        greedy_hl  = greedy(sp_dist, mode, start=start, end=_end)
        optimal_hl = exhaustive(
            sp_dist, mode, start=start, end=_end,
            cancel_flag=cancel_flag, progress_callback=progress_callback,
        )

    def _expand(result: TSPResult) -> TSPResult:
        top = [
            TSPResult(
                route=_expand_route(r.route, sp_routes),
                total_distance=r.total_distance,
                method=r.method,
            )
            for r in result.top_routes
        ]
        return TSPResult(
            route=_expand_route(result.route, sp_routes),
            total_distance=result.total_distance,
            method=result.method,
            top_routes=top,
        )

    return _expand(greedy_hl), _expand(optimal_hl)


def solve_open_fixed_revisit(
    matrix: list[list[float]],
    cancel_flag: Optional[Callable[[], bool]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> tuple["TSPResult", "TSPResult"]:
    """Convenience wrapper: open_fixed TSP with revisiting.

    Delegates to ``solve_with_revisiting``; kept for backward compatibility.
    """
    return solve_with_revisiting(
        matrix, mode="open_fixed",
        cancel_flag=cancel_flag, progress_callback=progress_callback,
    )



def shortest_paths_top_k(
    matrix: list[list[float]],
    start: int,
    end: int,
    k: int = TOP_K_ROUTES,
) -> list["TSPResult"]:
    """
    Find up to k shortest simple paths from start to end using Yen's algorithm.

    Args:
        matrix: Symmetric NxN distance matrix.
        start: Starting waypoint index.
        end: Ending waypoint index.
        k: Maximum number of paths to return.

    Returns:
        List of TSPResult objects sorted ascending by total_distance.
        May be shorter than k if fewer distinct simple paths exist.
    """
    n = len(matrix)
    if n == 0:
        return []
    if start == end:
        return [TSPResult(route=[start], total_distance=0.0, method="dijkstra")]

    def _dijkstra(
        blocked_nodes: set[int],
        blocked_edges: set[tuple[int, int]],
        src: int,
    ) -> tuple[list[float], list[int]]:
        dist = [float('inf')] * n
        prev = [-1] * n
        if src in blocked_nodes:
            return dist, prev
        dist[src] = 0.0
        heap: list[tuple[float, int]] = [(0.0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:
                continue
            for v in range(n):
                if v == u or v in blocked_nodes:
                    continue
                if (u, v) in blocked_edges:
                    continue
                if matrix[u][v] > MAX_EDGE_DISTANCE:
                    continue
                nd = dist[u] + matrix[u][v]
                if nd < dist[v]:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(heap, (nd, v))
        return dist, prev

    def _reconstruct(prev: list[int], dst: int, src: int) -> Optional[list[int]]:
        if prev[dst] == -1 and dst != src:
            return None
        route: list[int] = []
        cur = dst
        while cur != -1:
            route.append(cur)
            cur = prev[cur]
        route.reverse()
        if not route or route[0] != src:
            return None
        return route

    def _path_cost(path: list[int]) -> float:
        return sum(matrix[path[i]][path[i + 1]] for i in range(len(path) - 1))

    # First shortest path via Dijkstra
    dist0, prev0 = _dijkstra(set(), set(), start)
    first_path = _reconstruct(prev0, end, start)
    if first_path is None:
        d = matrix[start][end]
        cost = d if d <= MAX_EDGE_DISTANCE else float('inf')
        return [TSPResult(route=[start, end], total_distance=cost, method="dijkstra")]

    a: list[list[int]] = [first_path]       # confirmed k-shortest paths (in order)
    b_heap: list[tuple[float, int, list[int]]] = []  # (cost, counter, path)
    b_paths: set[tuple[int, ...]] = set()   # paths already queued in b_heap
    _ctr = [0]

    def _push(path: list[int]) -> None:
        key = tuple(path)
        if key not in b_paths:
            b_paths.add(key)
            heapq.heappush(b_heap, (_path_cost(path), _ctr[0], path))
            _ctr[0] += 1

    for _ in range(k - 1):
        prev_path = a[-1]
        for i in range(len(prev_path) - 1):
            spur_node = prev_path[i]
            root_path = prev_path[:i + 1]

            # Remove edges used by already-found paths that share this root
            blocked_edges: set[tuple[int, int]] = set()
            for p in a:
                if len(p) > i and p[:i + 1] == root_path:
                    blocked_edges.add((p[i], p[i + 1]))

            # Remove all root-path nodes except the spur node itself
            blocked_nodes: set[int] = set(root_path[:-1])

            dist_s, prev_s = _dijkstra(blocked_nodes, blocked_edges, spur_node)
            if dist_s[end] < float('inf'):
                spur_path = _reconstruct(prev_s, end, spur_node)
                if spur_path is not None:
                    _push(root_path + spur_path[1:])

        if not b_heap:
            break
        _, _, best_path = heapq.heappop(b_heap)
        a.append(best_path)

    return [
        TSPResult(route=p, total_distance=_path_cost(p), method="dijkstra")
        for p in a
    ]


def shortest_path_between(
    matrix: list[list[float]],
    start: int,
    end: int,
) -> TSPResult:
    """
    Find the shortest path between start and end using Dijkstra's algorithm.

    Unlike TSP modes this does NOT require visiting all waypoints — it finds
    the minimum-cost route from start to end through any subset of waypoints.
    Up to ``TOP_K_ROUTES`` alternative paths are stored in ``top_routes``.

    Args:
        matrix: Symmetric NxN distance matrix.
        start: Starting waypoint index.
        end: Ending waypoint index.

    Returns:
        TSPResult with the shortest route, total distance, and top_routes.
    """
    top = shortest_paths_top_k(matrix, start, end)
    if not top:
        return TSPResult(route=[], total_distance=0.0, method="dijkstra")
    best = top[0]
    return TSPResult(route=best.route, total_distance=best.total_distance,
                     method="dijkstra", top_routes=top)

