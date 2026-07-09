"""Project persistence — save/load via pickle or JSON."""
from __future__ import annotations

import json
import logging
import pickle
from pathlib import Path
from typing import Any, Union

from tsp_mapper.core.model import (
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

SUPPORTED_SCHEMA_VERSION = 1

log = logging.getLogger(__name__)


class SchemaVersionError(Exception):
    """Raised when a file's schema version is not supported."""


def save_project(project: Project, path: Union[str, Path]) -> None:
    """Serialize *project* to a pickle file at *path*."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    log.info("Saving project (pickle) to %s", path)
    with path.open("wb") as fh:
        pickle.dump(project, fh, protocol=pickle.HIGHEST_PROTOCOL)


def load_project(path: Union[str, Path]) -> Project:
    """Deserialize a project from *path*.

    Raises
    ------
    SchemaVersionError
        If the file's ``schema_version`` is newer than this code supports.
    FileNotFoundError
        If *path* does not exist.
    """
    path = Path(path)
    log.info("Loading project (pickle) from %s", path)
    with path.open("rb") as fh:
        project = pickle.load(fh)

    if not isinstance(project, Project):
        raise TypeError(f"Expected Project, got {type(project).__name__}")

    version = getattr(project, "schema_version", 1)
    if version > SUPPORTED_SCHEMA_VERSION:
        raise SchemaVersionError(
            f"File schema version {version} is newer than supported "
            f"version {SUPPORTED_SCHEMA_VERSION}."
        )

    log.info("Loaded project (pickle) schema_version=%d, waypoints=%d", version, len(project.waypoints))
    return project


def projects_equal(a: Project, b: Project) -> bool:
    """Return True if two projects are structurally identical (round-trip helper)."""
    return a == b


# ---------------------------------------------------------------------------
# JSON serialization
# ---------------------------------------------------------------------------

def _serialize_project(project: Project) -> dict[str, Any]:
    """Convert *project* to a plain JSON-serializable dict."""
    def land_type_to_dict(lt: LandType) -> dict:
        return {
            "id": lt.id,
            "name": lt.name,
            "pattern": lt.pattern.value,
            "color": list(lt.color),
            "multiplier": lt.multiplier,
            "hidden_from_players": lt.hidden_from_players,
        }

    def line_type_to_dict(lt: LineType) -> dict:
        return {
            "id": lt.id,
            "name": lt.name,
            "pattern": lt.pattern.value,
            "color": list(lt.color),
            "overhead": lt.overhead,
            "hidden_from_players": lt.hidden_from_players,
        }

    def polygon_to_dict(p: Polygon) -> dict:
        return {
            "vertices": [list(v) for v in p.vertices],
            "land_type_id": p.land_type_id,
            "name": p.name,
        }

    def line_to_dict(ln: Line) -> dict:
        return {
            "vertices": [list(v) for v in ln.vertices],
            "line_type_id": ln.line_type_id,
            "name": ln.name,
        }

    def waypoint_to_dict(wp: Waypoint) -> dict:
        return {"x": wp.x, "y": wp.y, "name": wp.name}

    tsp = project.tsp
    # JSON keys must be strings; store int index as str, restore on load
    wp_points = {str(k): v for k, v in (tsp.waypoint_points or {}).items()}

    return {
        "schema_version": SUPPORTED_SCHEMA_VERSION,
        "map_spec": {
            "width": project.map_spec.width,
            "height": project.map_spec.height,
            "px_per_unit": project.map_spec.px_per_unit,
        },
        "tsp": {
            "mode": tsp.mode,
            "gather_threshold": tsp.gather_threshold,
            "waypoint_points": wp_points,
        },
        "land_types": [land_type_to_dict(lt) for lt in project.land_types],
        "line_types": [line_type_to_dict(lt) for lt in project.line_types],
        "polygons": [polygon_to_dict(p) for p in project.polygons],
        "lines": [line_to_dict(ln) for ln in project.lines],
        "waypoints": [waypoint_to_dict(wp) for wp in project.waypoints],
    }


def _deserialize_project(data: dict[str, Any]) -> Project:
    """Reconstruct a *Project* from the dict produced by :func:`_serialize_project`."""
    version = data.get("schema_version", 1)
    if version > SUPPORTED_SCHEMA_VERSION:
        raise SchemaVersionError(
            f"File schema version {version} is newer than supported "
            f"version {SUPPORTED_SCHEMA_VERSION}."
        )

    ms = data["map_spec"]
    map_spec = MapSpec(
        width=int(ms["width"]),
        height=int(ms["height"]),
        px_per_unit=float(ms["px_per_unit"]),
    )

    land_types = [
        LandType(
            id=lt["id"],
            name=lt["name"],
            pattern=FillPattern(lt["pattern"]),
            color=tuple(lt["color"]),  # type: ignore[arg-type]
            multiplier=float(lt["multiplier"]),
            hidden_from_players=bool(lt.get("hidden_from_players", False)),
        )
        for lt in data.get("land_types", [])
    ]

    line_types = [
        LineType(
            id=lt["id"],
            name=lt["name"],
            pattern=StrokePattern(lt["pattern"]),
            color=tuple(lt["color"]),  # type: ignore[arg-type]
            overhead=float(lt["overhead"]),
            hidden_from_players=bool(lt.get("hidden_from_players", False)),
        )
        for lt in data.get("line_types", [])
    ]

    polygons = [
        Polygon(
            vertices=[tuple(v) for v in p["vertices"]],  # type: ignore[misc]
            land_type_id=p["land_type_id"],
            name=p.get("name", ""),
        )
        for p in data.get("polygons", [])
    ]

    lines = [
        Line(
            vertices=[tuple(v) for v in ln["vertices"]],  # type: ignore[misc]
            line_type_id=ln["line_type_id"],
            name=ln.get("name", ""),
        )
        for ln in data.get("lines", [])
    ]

    waypoints = [
        Waypoint(x=float(wp["x"]), y=float(wp["y"]), name=wp.get("name", ""))
        for wp in data.get("waypoints", [])
    ]

    project = Project(map_spec=map_spec, schema_version=version)
    project.land_types = land_types
    project.line_types = line_types
    project.polygons = polygons
    project.lines = lines
    project.waypoints = waypoints

    tsp_data = data.get("tsp", {})
    project.tsp = TspSettings(
        mode=tsp_data.get("mode", "round_trip"),
        gather_threshold=float(tsp_data.get("gather_threshold", 500.0)),
        waypoint_points={int(k): float(v) for k, v in tsp_data.get("waypoint_points", {}).items()},
    )

    return project


# ---------------------------------------------------------------------------
# Palette serialization (compatible with perlin_map_generator palette format)
# ---------------------------------------------------------------------------

PALETTE_VERSION = 1


def save_palette_json(project: Project, path: Union[str, Path]) -> None:
    """Export land types and line types from *project* to a palette JSON file.

    The format is compatible with perlin_map_generator palettes (which only
    carry ``land_types``); ``line_types`` is an additional optional field.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    def land_type_to_dict(lt: LandType) -> dict:
        return {
            "id": lt.id,
            "name": lt.name,
            "pattern": lt.pattern.value,
            "color": list(lt.color),
            "multiplier": lt.multiplier,
            "hidden_from_players": lt.hidden_from_players,
        }

    def line_type_to_dict(lt: LineType) -> dict:
        return {
            "id": lt.id,
            "name": lt.name,
            "pattern": lt.pattern.value,
            "color": list(lt.color),
            "overhead": lt.overhead,
            "hidden_from_players": lt.hidden_from_players,
        }

    data = {
        "version": PALETTE_VERSION,
        "land_types": [land_type_to_dict(lt) for lt in project.land_types],
        "line_types": [line_type_to_dict(lt) for lt in project.line_types],
    }
    log.info("Saving palette (JSON) to %s", path)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


def load_palette_json(path: Union[str, Path]) -> tuple[list[LandType], list[LineType]]:
    """Load land types and line types from a palette JSON file.

    Returns
    -------
    tuple[list[LandType], list[LineType]]
        The land types and line types from the palette.  Compatible with
        perlin_map_generator palettes that have no ``line_types`` field.
    """
    path = Path(path)
    log.info("Loading palette (JSON) from %s", path)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    land_types = [
        LandType(
            id=lt["id"],
            name=lt["name"],
            pattern=FillPattern(lt["pattern"]),
            color=tuple(lt["color"]),  # type: ignore[arg-type]
            multiplier=float(lt["multiplier"]),
            hidden_from_players=bool(lt.get("hidden_from_players", False)),
        )
        for lt in data.get("land_types", [])
    ]

    line_types = [
        LineType(
            id=lt["id"],
            name=lt["name"],
            pattern=StrokePattern(lt["pattern"]),
            color=tuple(lt["color"]),  # type: ignore[arg-type]
            overhead=float(lt["overhead"]),
            hidden_from_players=bool(lt.get("hidden_from_players", False)),
        )
        for lt in data.get("line_types", [])
    ]

    return land_types, line_types


def save_project_json(project: Project, path: Union[str, Path]) -> None:
    """Serialize *project* to a JSON file at *path*."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    log.info("Saving project (JSON) to %s", path)
    data = _serialize_project(project)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


def load_project_json(path: Union[str, Path]) -> Project:
    """Deserialize a project from a JSON file at *path*.

    Raises
    ------
    SchemaVersionError
        If the file's ``schema_version`` is newer than this code supports.
    FileNotFoundError
        If *path* does not exist.
    """
    path = Path(path)
    log.info("Loading project (JSON) from %s", path)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    project = _deserialize_project(data)
    log.info("Loaded project (JSON) schema_version=%d, waypoints=%d", data.get("schema_version", 1), len(project.waypoints))
    return project


# ---------------------------------------------------------------------------
# Application settings (last opened file, etc.)
# ---------------------------------------------------------------------------

_SETTINGS_PATH = Path.home() / ".tsp_mapper_settings.json"


def save_settings(last_project: str | None) -> None:
    """Persist application settings to *~/.tsp_mapper_settings.json*."""
    try:
        data: dict[str, Any] = {}
        if _SETTINGS_PATH.exists():
            with _SETTINGS_PATH.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        data["last_project"] = last_project
        with _SETTINGS_PATH.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    except Exception:
        log.debug("Could not save settings", exc_info=True)


def load_settings() -> dict[str, Any]:
    """Load application settings from *~/.tsp_mapper_settings.json*.

    Returns an empty dict if the file does not exist or cannot be read.
    """
    try:
        if _SETTINGS_PATH.exists():
            with _SETTINGS_PATH.open("r", encoding="utf-8") as fh:
                return json.load(fh)
    except Exception:
        log.debug("Could not load settings", exc_info=True)
    return {}
