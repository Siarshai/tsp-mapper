"""Click-based CLI for TSP Mapper.

Entry points
------------
GUI (default)::

    python -m tsp_mapper
    python -m tsp_mapper gui
    python -m tsp_mapper gui map.json

Solver (headless)::

    python -m tsp_mapper solve map.json
    python -m tsp_mapper solve map.json --mode open
    python -m tsp_mapper solve map.json --mode round_trip --format json
"""
from __future__ import annotations

import json
import logging
import sys

import click

from tsp_mapper import setup_logging
from tsp_mapper.solver import MODES, compute

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _fmt_distance(d: float) -> str:
    return "inf" if d == float("inf") else f"{d:.4f}"


def _fmt_result_human(label: str, result, cr) -> str:
    if result.total_distance == float("inf"):
        return f"{label}: no valid route"
    route_labels = cr.route_labels(result)
    route_str = " → ".join(route_labels)
    return f"{label}:\n  distance : {_fmt_distance(result.total_distance)}\n  route    : {route_str}"


def _format_human(cr) -> str:
    lines = [f"mode: {cr.mode}"]
    lines.append("")
    lines.append(_fmt_result_human("greedy", cr.greedy, cr))
    lines.append("")
    if cr.mode == "shortest_path":
        lines.append("exhaustive: same as greedy (Dijkstra — single algorithm)")
    else:
        lines.append(_fmt_result_human("exhaustive", cr.exhaustive, cr))
    return "\n".join(lines)


def _format_json(cr) -> str:
    def _result_dict(result, cr):
        if result.total_distance == float("inf"):
            return {"distance": None, "route": None}
        return {
            "distance": result.total_distance,
            "route": cr.route_labels(result),
            "route_indices": result.route,
        }

    payload = {
        "mode": cr.mode,
        "greedy": _result_dict(cr.greedy, cr),
        "exhaustive": _result_dict(cr.exhaustive, cr),
    }
    return json.dumps(payload, indent=2)


# ---------------------------------------------------------------------------
# Click commands
# ---------------------------------------------------------------------------

@click.group(invoke_without_command=True)
@click.option(
    "--log-level", "-l",
    default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    show_default=True,
    help="Set the logging verbosity level.",
)
@click.pass_context
def cli(ctx: click.Context, log_level: str) -> None:
    """TSP Mapper — map-based traveling-salesman solver.

    Run without a subcommand (or with `gui`) to launch the graphical interface.
    Use the `solve` subcommand to run the solver headlessly from the command line.
    """
    setup_logging(log_level)
    if ctx.invoked_subcommand is None:
        ctx.invoke(gui)


@cli.command("gui")
@click.argument("project_file", required=False, default=None, metavar="[PROJECT.json]")
def gui(project_file: str | None) -> None:
    """Launch the graphical interface, optionally opening PROJECT.json."""
    from PyQt6.QtWidgets import QApplication
    from tsp_mapper.gui.main_window import MainWindow
    from tsp_mapper.gui.controllers import ApplicationController
    from tsp_mapper.core.model import Project, MapSpec

    log.info("Starting GUI")
    app = QApplication(sys.argv)

    if not project_file:
        from tsp_mapper.core.persistence import load_settings
        settings = load_settings()
        project_file = settings.get("last_project") or None
        if project_file:
            log.info("Resuming last project from settings: %s", project_file)

    if project_file:
        from tsp_mapper.core.persistence import load_project_json
        log.info("Loading project from %s", project_file)
        try:
            project = load_project_json(project_file)
        except Exception as exc:
            log.error("Failed to load project %s: %s", project_file, exc)
            project = Project(map_spec=MapSpec(877, 620, 100.0))
            project_file = None
    else:
        log.info("Creating new default project")
        project = Project(map_spec=MapSpec(877, 620, 100.0))

    window = MainWindow(project)
    if project_file:
        window._current_path = project_file
        window.setWindowTitle(f"TSP Mapper — {project_file}")

    ApplicationController(window)
    window.show()
    sys.exit(app.exec())


@cli.command("solve")
@click.argument("project_file", metavar="PROJECT.json")
@click.option(
    "--mode", "-m",
    default=None,
    type=click.Choice(MODES, case_sensitive=False),
    show_default=True,
    help=(
        "Computation mode. Defaults to the mode stored in the project file. "
        "Choices: " + ", ".join(MODES)
    ),
)
@click.option(
    "--format", "-f", "output_format",
    default="human",
    type=click.Choice(["human", "json"], case_sensitive=False),
    show_default=True,
    help="Output format.",
)
def solve(project_file: str, mode: str | None, output_format: str) -> None:
    """Compute greedy and exhaustive TSP solutions for PROJECT.json.

    Exits with code 1 on error, code 2 when no valid route exists for both
    algorithms, and code 0 on success (even if only one algorithm found a
    route).
    """
    log.info("Solving %s (mode=%s, format=%s)", project_file, mode or "project default", output_format)
    try:
        cr = compute(project_file, mode=mode)
    except Exception as exc:
        click.echo(f"Error: {exc}", err=True)
        log.error("Compute failed: %s", exc)
        sys.exit(1)

    if output_format == "json":
        click.echo(_format_json(cr))
    else:
        click.echo(_format_human(cr))

    both_inf = (
        cr.greedy.total_distance == float("inf")
        and cr.exhaustive.total_distance == float("inf")
    )
    if both_inf:
        log.warning("No valid route found for either algorithm in %s", project_file)
        sys.exit(2)


# ---------------------------------------------------------------------------
# Programmatic entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Entry point used by ``python -m tsp_mapper`` and the ``tsp-mapper`` script."""
    cli(standalone_mode=True)
