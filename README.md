# TSP Mapper

Pythonic Qt6-based interactive map editor for drawing maps with waypoints
to create Travelling Salesman Problem and shortest path search problems.
Primary intention is creating problems for TTRPGs. Tested on Windows 10/11
but should work in Linux and MacOS too.

---

## Installation

### 1 — Create the environment

You need to create a Python 3.12 environment with PyQt6, NumPy and scipy
(+pytest and click for testing). There is a conda environment file in repository.
You can download `micromamba` and create an environment as follows:

```bat
micromamba.exe create -f environment.yml
```

This will create and environment named **tsp-mapper**.

### 2 — Run the application

```bat
micromamba.exe run -n tsp-mapper python -m tsp_mapper
```

### 3 (for developers) — Run the test suite

```bat
micromamba.exe run -n tsp-mapper pytest tests/ -v
```

### 4 (for developers) — Integration tests

```bat
micromamba.exe run -n tsp-mapper python integration_tests\run_all.py
```


---

## Functionality overview

### Map editing

* **Land-type polygons** — draw filled polygons and assign a terrain category
  (e.g. open ground, forest, water).  Each category has a cost multiplier
  that scales the effective travel distance through it. Topmost polygon
  applies its cost multiplier.
* **Line features** — draw polylines (fences, rivers, walls) and assign a
  *line type* with a fixed overhead cost added every time a path crosses it.

### Waypoints

Numbered waypoints are placed on the canvas via the **+ Waypoint** tool.
The order number equals the waypoint's position in the list; deleting a
waypoint gap-free renumbers all following ones.  Waypoints can be moved
(drag) or deleted (click), all with full undo/redo support.

### Effective distance

The distance between two points is computed as the **line integral of the
terrain multiplier** (sampled at fine pixel intervals), plus the sum of
**crossing overheads** for every line feature the straight path crosses.
This gives a cost-weighted distance that reflects the actual difficulty of
traversal.

### Problems

When you are satisfied with a map and waypoints' placement click Menu >
Compute and select desired problem to compute the solution for. Main ones
are:

- Shortest round trip (Travelling Salesman Problem)
- Shortest path from first node to the last

There are also variations:

- Shortest trip visiting all waypoints and ending in last waypoint
- Shortest trip visiting all waypoints and ending whereever
- Shortest round trip visiting waypoints with given summary weight
- Shortest path from first node to the last still visiting waypoints with
given summary weight

9 shortest paths are computed for every node

For TSP-like problems brute-force permutation algorithm (exact but exponential
in complexity) and greedy algorithms (nearest-neighbour fast approximation) are used.
You can allow or disallow revisiting (disallowed by default).

### Export

When you are satisfied with a quality of a problem click Menu > Export all.
There are also more granular imports but usually "Export all" suffices.


### Other features

- Undo/redo
- Export palette for reusing in different projects
- Distance overriding
- 3 modes of distance mesh preview
- Default map is a **877 × 620 px** canvas (A4 at 150 dpi) and a
scale of 100 px per terrain unit. These values can be changed via
File > New Map
- See sample projects in examples/ directory.

### Screenshots

![1.png](images/1.png)
![2.png](images/2.png)
![3.png](images/3.png)