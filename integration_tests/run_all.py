"""Integration tests: run solver on all input fixtures and compare to ground-truth output."""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure the repo root is on sys.path so tsp_mapper can be imported directly.
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from tsp_mapper.solver import compute  # noqa: E402
from tsp_mapper.core.persistence import load_project_json  # noqa: E402

INPUT_DIR = REPO_ROOT / "integration_tests_data" / "input"
OUTPUT_DIR = REPO_ROOT / "integration_tests_data" / "output"

FLOAT_TOLERANCE = 0.05


def _compare_values(path: str, expected, actual, errors: list[str]) -> None:
    """Recursively compare *expected* against *actual*, recording mismatches."""
    if isinstance(expected, float):
        if not isinstance(actual, (int, float)):
            errors.append(f"{path}: expected float {expected}, got {type(actual).__name__} {actual!r}")
        elif abs(float(actual) - expected) > FLOAT_TOLERANCE:
            errors.append(f"{path}: expected {expected}, got {actual} (diff {abs(float(actual) - expected):.6f} > {FLOAT_TOLERANCE})")
    elif isinstance(expected, int):
        if actual != expected:
            errors.append(f"{path}: expected {expected}, got {actual!r}")
    elif isinstance(expected, str):
        if actual != expected:
            errors.append(f"{path}: expected {expected!r}, got {actual!r}")
    elif isinstance(expected, list):
        if not isinstance(actual, list):
            errors.append(f"{path}: expected list, got {type(actual).__name__}")
            return
        if len(actual) != len(expected):
            errors.append(f"{path}: expected list of length {len(expected)}, got {len(actual)}")
            return
        for i, (exp_item, act_item) in enumerate(zip(expected, actual)):
            _compare_values(f"{path}[{i}]", exp_item, act_item, errors)
    elif isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"{path}: expected dict, got {type(actual).__name__}")
            return
        for key, exp_val in expected.items():
            if key not in actual:
                errors.append(f"{path}.{key}: key missing in actual output")
            else:
                _compare_values(f"{path}.{key}", exp_val, actual[key], errors)
        # Extra keys in actual are intentionally ignored (forward-compatibility).


def _result_to_dict(result, waypoint_names: list[str]) -> dict:
    """Convert a TSPResult to the same dict shape as the output JSON."""
    def label(i: int) -> str:
        name = waypoint_names[i] if i < len(waypoint_names) else ""
        return name if name else f"W{i + 1}"

    return {
        "distance": result.total_distance,
        "route": [label(i) for i in result.route],
        "route_indices": result.route,
    }


def run_case(input_file: Path, output_file: Path) -> list[str]:
    """Run one test case. Returns a list of error strings (empty = pass)."""
    expected = json.loads(output_file.read_text())
    mode = expected.get("mode")
    if not mode:
        return [f"Output file {output_file.name} has no 'mode' field"]

    try:
        project = load_project_json(input_file)
        compute_result = compute(project, mode=mode)
    except Exception as exc:
        return [f"Solver raised {type(exc).__name__}: {exc}"]

    waypoint_names = compute_result.waypoint_names
    actual = {
        "mode": compute_result.mode,
        "greedy": _result_to_dict(compute_result.greedy, waypoint_names),
        "exhaustive": _result_to_dict(compute_result.exhaustive, waypoint_names),
    }

    errors: list[str] = []
    _compare_values("root", expected, actual, errors)
    return errors


def discover_cases() -> list[tuple[Path, Path]]:
    """Find all (input, output) file pairs."""
    cases = []
    for output_file in sorted(OUTPUT_DIR.glob("*.json")):
        name = output_file.stem  # e.g. "nexus-and-spikes" or "simple-block-open"

        # First: exact match (output name == input name, mode taken from file content).
        exact = INPUT_DIR / f"{name}.json"
        if exact.exists():
            cases.append((exact, output_file))
            continue

        # Second: output is {input-stem}-{mode}.json — strip rightmost dash-segment.
        input_file = None
        for sep_idx in range(len(name) - 1, 0, -1):
            if name[sep_idx] == "-":
                candidate_stem = name[:sep_idx]
                candidate = INPUT_DIR / f"{candidate_stem}.json"
                if candidate.exists():
                    input_file = candidate
                    break

        if input_file is not None:
            cases.append((input_file, output_file))
        else:
            cases.append((None, output_file))  # type: ignore[arg-type]
    return cases


def main() -> int:
    cases = discover_cases()
    if not cases:
        print("No test cases found.")
        return 1

    passed = 0
    failed = 0

    for input_file, output_file in cases:
        label = output_file.name
        if input_file is None:
            print(f"  SKIP  {label}  (no matching input file)")
            continue

        errors = run_case(input_file, output_file)
        if errors:
            failed += 1
            print(f"  FAIL  {label}")
            for err in errors:
                print(f"         {err}")
        else:
            passed += 1
            print(f"  PASS  {label}")

    total = passed + failed
    print(f"\n{passed}/{total} passed", end="")
    if failed:
        print(f", {failed} failed")
        return 1
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
