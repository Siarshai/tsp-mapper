"""PyQt6 GUI main window for TSP Mapper."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

from PyQt6.QtWidgets import (
    QMainWindow,
    QDockWidget,
    QStatusBar,
)
from PyQt6.QtCore import Qt

from tsp_mapper.core.model import Project, MapSpec
from tsp_mapper.core.commands import UndoStack
from tsp_mapper.core.persistence import save_project_json, load_project_json, save_settings, save_palette_json, load_palette_json
from tsp_mapper.gui.canvas import MapCanvas
from tsp_mapper.gui.panels import PolygonListPanel, LandTypeListPanel, LineTypeListPanel, WaypointListPanel, LineListPanel, ToolsPanel


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self, project: Project = None):
        super().__init__()
        
        self.project = project or Project(
            map_spec=MapSpec(width=877, height=620, px_per_unit=100.0)
        )
        self.undo_stack = UndoStack()
        self._current_path: str | None = None
        self.setWindowTitle("TSP Mapper")
        self.setGeometry(100, 100, 1200, 800)
        log.info("MainWindow initialised (%dx%d canvas)", project.map_spec.width, project.map_spec.height)

        # Central canvas
        self.canvas = MapCanvas(self.project)
        self.setCentralWidget(self.canvas)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
        
        # Create dock panels
        self._create_dock_panels()
        
        # Create menus
        self._create_menus()
    
    def _create_dock_panels(self) -> None:
        """Create side panels for polygons, waypoints, and types."""
        # Tools dock (add/edit tools for all entity types)
        tools_dock = QDockWidget("Tools", self)
        tools_panel = ToolsPanel()
        tools_dock.setWidget(tools_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, tools_dock)

        # Polygon list dock
        polygon_dock = QDockWidget("Polygons", self)
        polygon_panel = PolygonListPanel(self.project, self.undo_stack)
        polygon_dock.setWidget(polygon_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, polygon_dock)
        
        # Waypoint list dock
        waypoint_dock = QDockWidget("Waypoints", self)
        waypoint_panel = WaypointListPanel(self.project, self.undo_stack)
        waypoint_dock.setWidget(waypoint_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, waypoint_dock)
        
        # Line list dock
        line_dock = QDockWidget("Lines", self)
        line_panel = LineListPanel(self.project, self.undo_stack)
        line_dock.setWidget(line_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, line_dock)

        # Land type list dock
        landtype_dock = QDockWidget("Land Types", self)
        landtype_panel = LandTypeListPanel(self.project, self.undo_stack)
        landtype_dock.setWidget(landtype_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, landtype_dock)
        
        # Line type list dock
        linetype_dock = QDockWidget("Line Types", self)
        linetype_panel = LineTypeListPanel(self.project, self.undo_stack)
        linetype_dock.setWidget(linetype_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, linetype_dock)
        
        # Store references
        self.polygon_dock = polygon_dock
        self.polygon_panel = polygon_panel
        self.polygon_list = polygon_panel.list_widget
        self.waypoint_dock = waypoint_dock
        self.waypoint_panel = waypoint_panel
        self.waypoint_list = waypoint_panel.list_widget
        self.line_dock = line_dock
        self.line_panel = line_panel
        self.line_list = line_panel.list_widget
        self.landtype_dock = landtype_dock
        self.landtype_panel = landtype_panel
        self.landtype_list = landtype_panel.list_widget
        self.linetype_dock = linetype_dock
        self.linetype_panel = linetype_panel
        self.linetype_list = linetype_panel.list_widget
        self.tools_dock = tools_dock
        self.tools_panel = tools_panel
    
    def _create_menus(self) -> None:
        """Create menu bar with File, Edit, View, Compute, Export menus."""
        menubar = self.menuBar()
        
        # File menu
        self.file_menu = menubar.addMenu("&File")
        self._action_new = self.file_menu.addAction("&New Map")
        self._action_new.setShortcut("Ctrl+N")
        self._action_open = self.file_menu.addAction("&Open")
        self._action_open.setShortcut("Ctrl+O")
        self._action_save = self.file_menu.addAction("&Save")
        self._action_save.setShortcut("Ctrl+S")
        self._action_save_as = self.file_menu.addAction("Save &As")
        self._action_save_as.setShortcut("Ctrl+Shift+S")
        self.file_menu.addSeparator()
        self._action_export_palette = self.file_menu.addAction("Export Palette...")
        self._action_import_palette = self.file_menu.addAction("Import Palette...")
        self._action_export_palette.triggered.connect(self._export_palette)
        self._action_import_palette.triggered.connect(self._import_palette)
        self.file_menu.addSeparator()
        self._action_exit = self.file_menu.addAction("E&xit")
        
        # Edit menu
        self.edit_menu = menubar.addMenu("&Edit")
        self._action_undo = self.edit_menu.addAction("&Undo")
        self._action_undo.setShortcut("Ctrl+Z")
        self._action_redo = self.edit_menu.addAction("&Redo")
        self._action_redo.setShortcut("Ctrl+Y")
        
        # View menu
        self.view_menu = menubar.addMenu("&View")
        self.view_menu.addAction(self.tools_dock.toggleViewAction())
        self.view_menu.addSeparator()
        self.view_menu.addAction(self.polygon_dock.toggleViewAction())
        self.view_menu.addAction(self.waypoint_dock.toggleViewAction())
        self.view_menu.addAction(self.line_dock.toggleViewAction())
        self.view_menu.addAction(self.landtype_dock.toggleViewAction())
        self.view_menu.addAction(self.linetype_dock.toggleViewAction())
        self.view_menu.addSeparator()
        self._action_toggle_wp_lines = self.view_menu.addAction("Waypoint Lines: Off")
        self._action_toggle_wp_lines.setShortcut("W")
        self.view_menu.addSeparator()
        self._action_toggle_legend = self.view_menu.addAction("Toggle Legend")
        self._action_toggle_legend.setCheckable(True)
        self._action_toggle_legend.setChecked(False)
        self._action_toggle_legend.setShortcut("G")
        self.view_menu.addSeparator()
        self._action_show_solution = self.view_menu.addAction("Show &Solution")
        self._action_show_solution.setCheckable(True)
        self._action_show_solution.setChecked(False)
        self._action_show_solution.setShortcut("Z")
        self.view_menu.addSeparator()
        self._action_cycle_suboptimal = self.view_menu.addAction("Suboptimal: Optimal Only")
        self._action_cycle_suboptimal.setShortcut("C")
        
        # Compute menu
        self.compute_menu = menubar.addMenu("&Compute")
        self._action_tsp_round_trip = self.compute_menu.addAction("Shortest Round Trip")
        self._action_tsp_round_trip.setCheckable(True)
        self._action_tsp_round_trip.setChecked(True)
        self._action_tsp_open = self.compute_menu.addAction("Shortest Visit All Nodes from Node 1")
        self._action_tsp_open.setCheckable(True)
        self._action_tsp_fixed = self.compute_menu.addAction("Shortest Path from Node 1 to Last with Visit All")
        self._action_tsp_fixed.setCheckable(True)
        self._action_tsp_shortest = self.compute_menu.addAction("Shortest Path from Node 1 to Last")
        self._action_tsp_shortest.setCheckable(True)
        self._action_tsp_gather_loop = self.compute_menu.addAction("Shortest Round Trip for Gathering Points")
        self._action_tsp_gather_loop.setCheckable(True)
        self._action_tsp_gather_path = self.compute_menu.addAction("Shortest Path for Gathering Points")
        self._action_tsp_gather_path.setCheckable(True)
        self._action_tsp_gather_fixed = self.compute_menu.addAction("Shortest Path from Node 1 to Last while Gathering Points")
        self._action_tsp_gather_fixed.setCheckable(True)
        self.compute_menu.addSeparator()
        self._action_enable_revisiting = self.compute_menu.addAction("Enable Revisiting")
        self._action_enable_revisiting.setCheckable(True)
        self._action_enable_revisiting.setChecked(False)
        self._action_ignore_hidden_zones = self.compute_menu.addAction("Ignore Hidden Zones")
        self._action_ignore_hidden_zones.setCheckable(True)
        self._action_ignore_hidden_zones.setChecked(False)
        self.compute_menu.addSeparator()
        self._action_compute = self.compute_menu.addAction("Compute &Optimal Path")
        self._action_compute.setShortcut("F5")
        self.compute_menu.addSeparator()
        self._action_override_distances = self.compute_menu.addAction("Override Distances...")
        self._action_override_distances.triggered.connect(self._open_override_distances)
        self.compute_menu.addSeparator()
        self._action_configure_gather = self.compute_menu.addAction("Configure Points Gathering...")
        self._action_configure_gather.triggered.connect(self._open_configure_gather)
        self.compute_menu.addSeparator()
        self._action_triangle = self.compute_menu.addAction("Check Triangle Inequality")
        self._action_triangle.triggered.connect(self._check_triangle_inequality)
        self.compute_menu.addSeparator()
        self._action_tsp_info = self.compute_menu.addAction("&Info...")
        self._action_tsp_info.triggered.connect(self._show_tsp_info)

        # Export menu
        self.export_menu = menubar.addMenu("E&xport")
        self._action_export_map_only = self.export_menu.addAction("Map Only")
        self._action_export_with_legend = self.export_menu.addAction("With Legend")
        self._action_export_with_waypoints = self.export_menu.addAction("With Waypoints")
        self._action_export_with_paths = self.export_menu.addAction("With Paths")
        self._action_export_with_solution = self.export_menu.addAction("With Solution")
        self.export_menu.addSeparator()
        self._action_export_everything = self.export_menu.addAction("Export Everything...")
        self.export_menu.addSeparator()
        self.export_menu.addAction("Export Distances")
        self._action_export_solutions = self.export_menu.addAction("Export Solutions")
        self.export_menu.addSeparator()
        self._action_export_options = self.export_menu.addAction("Options...")
        self._action_export_options.setShortcut("Ctrl+E")

    def closeEvent(self, event) -> None:
        """Save the last-opened project path before the window closes."""
        save_settings(last_project=self._current_path)
        super().closeEvent(event)

    def _new_map(self) -> None:
        """Create a blank project, replacing the current one."""
        from PyQt6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "New Map",
            "Discard the current project and start a new one?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.project = Project(map_spec=MapSpec(width=877, height=620, px_per_unit=100.0))
        self.undo_stack = UndoStack()
        self._current_path = None
        self.setWindowTitle("TSP Mapper")
        self.canvas.project = self.project
        self.canvas.update()
        self.polygon_panel.project = self.project
        self.waypoint_panel.project = self.project
        self.line_panel.project = self.project
        self.landtype_panel.project = self.project
        self.linetype_panel.project = self.project

    def _save_file(self) -> None:
        """Save to the current path, or fall back to Save As."""
        if self._current_path:
            self._do_save(self._current_path)
        else:
            self._save_file_as()

    def _save_file_as(self) -> None:
        """Prompt the user for a path and save."""
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Project", "", "TSP Mapper JSON (*.json)"
        )
        if path:
            if not path.lower().endswith(".json"):
                path += ".json"
            self._do_save(path)

    def _do_save(self, path: str) -> None:
        from PyQt6.QtWidgets import QMessageBox
        try:
            save_project_json(self.project, path)
            self._current_path = path
            self.setWindowTitle(f"TSP Mapper — {path}")
            self.status_bar.showMessage(f"Saved: {path}")
            log.info("Project saved to %s", path)
        except Exception as exc:
            log.error("Save failed (%s): %s", path, exc)
            QMessageBox.critical(self, "Save Failed", str(exc))

    def _open_file(self) -> None:
        """Prompt the user for a JSON project file and load it."""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Project", "", "TSP Mapper JSON (*.json)"
        )
        if not path:
            return
        try:
            project = load_project_json(path)
        except Exception as exc:
            log.error("Open failed (%s): %s", path, exc)
            QMessageBox.critical(self, "Open Failed", str(exc))
            return
        log.info("Project opened from %s (%d waypoints)", path, len(project.waypoints))
        self.project = project
        self.undo_stack = UndoStack()
        self._current_path = path
        self.setWindowTitle(f"TSP Mapper — {path}")
        self.canvas.project = self.project
        self.canvas.update()
        self.polygon_panel.project = self.project
        self.polygon_panel._populate_list()
        self.waypoint_panel.project = self.project
        self.waypoint_panel.refresh()
        self.line_panel.project = self.project
        self.line_panel.refresh()
        self.landtype_panel.project = self.project
        self.landtype_panel._populate_list()
        self.linetype_panel.project = self.project
        self.linetype_panel._populate_list()
        self.status_bar.showMessage(f"Opened: {path}")

    def _export_palette(self) -> None:
        """Export the current land types and line types to a palette JSON file."""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Palette", "", "Palette JSON (*.palette.json);;JSON (*.json)"
        )
        if not path:
            return
        if not (path.lower().endswith(".palette.json") or path.lower().endswith(".json")):
            path += ".palette.json"
        try:
            save_palette_json(self.project, path)
            self.status_bar.showMessage(f"Palette exported: {path}")
            log.info("Palette exported to %s", path)
        except Exception as exc:
            log.error("Palette export failed (%s): %s", path, exc)
            QMessageBox.critical(self, "Export Failed", str(exc))

    def _import_palette(self) -> None:
        """Import land types and line types from a palette JSON file."""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        from tsp_mapper.core.model import DEFAULT_LAND_TYPE_ID

        path, _ = QFileDialog.getOpenFileName(
            self, "Import Palette", "", "Palette JSON (*.palette.json *.json)"
        )
        if not path:
            return

        reply = QMessageBox.warning(
            self,
            "Import Palette",
            "Importing a palette will:\n\n"
            "• Discard the land type of every polygon (reset to \"Open terrain\")\n"
            "• Delete all lines\n\n"
            "This cannot be undone. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            land_types, line_types = load_palette_json(path)
        except Exception as exc:
            log.error("Palette import failed (%s): %s", path, exc)
            QMessageBox.critical(self, "Import Failed", str(exc))
            return

        # Apply palette
        self.project.land_types = land_types
        self.project.line_types = line_types

        # Reset all polygon land types to default
        for polygon in self.project.polygons:
            polygon.land_type_id = DEFAULT_LAND_TYPE_ID

        # Delete all lines
        self.project.lines.clear()

        # Re-render canvas and update all panels
        self.canvas.project = self.project
        self.canvas.update()
        self.polygon_panel.project = self.project
        self.polygon_panel._populate_list()
        self.line_panel.project = self.project
        self.line_panel.refresh()
        self.landtype_panel.project = self.project
        self.landtype_panel._populate_list()
        self.linetype_panel.project = self.project
        self.linetype_panel._populate_list()

        self.status_bar.showMessage(
            f"Palette imported: {len(land_types)} land type(s), {len(line_types)} line type(s)"
        )
        log.info(
            "Palette imported from %s (%d land types, %d line types)",
            path, len(land_types), len(line_types),
        )

    def _check_triangle_inequality(self) -> None:
        """Check if the triangle inequality holds for all waypoint pairs."""
        from tsp_mapper.core.distance import distance_matrix
        from PyQt6.QtWidgets import QMessageBox, QDialog, QVBoxLayout, QTextEdit, QDialogButtonBox

        waypoints = self.project.waypoints
        n = len(waypoints)
        if n < 3:
            QMessageBox.information(
                self, "Triangle Inequality",
                "Need at least 3 waypoints to check the triangle inequality."
            )
            return

        direct = distance_matrix(self.project)

        # Floyd-Warshall: find all-pairs shortest paths and track next-hop
        fw = [row[:] for row in direct]
        nxt = [[j if i != j else -1 for j in range(n)] for i in range(n)]

        for k in range(n):
            for i in range(n):
                for j in range(n):
                    candidate = fw[i][k] + fw[k][j]
                    if candidate < fw[i][j] - 1e-9:
                        fw[i][j] = candidate
                        nxt[i][j] = nxt[i][k]

        def reconstruct_path(i: int, j: int) -> list[int]:
            path = [i]
            while path[-1] != j:
                path.append(nxt[path[-1]][j])
            return path

        def wp_label(i: int) -> str:
            wp = waypoints[i]
            return wp.name if wp.name else f"W{i + 1}"

        violations: list[str] = []
        for i in range(n):
            for j in range(i + 1, n):
                d_direct = direct[i][j]
                d_shortest = fw[i][j]
                if d_shortest < d_direct - 1e-9:
                    path = reconstruct_path(i, j)
                    route_str = "-".join(wp_label(k) for k in path)
                    violations.append(
                        f"{wp_label(i)} to {wp_label(j)}\n"
                        f"direct distance: {d_direct:.4f}\n"
                        f"fastest distance: {d_shortest:.4f} (route {route_str})"
                    )

        if not violations:
            QMessageBox.information(self, "Triangle Inequality", "Triangle Inequality Holds!")
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Triangle Inequality Violations")
        dlg.resize(520, 420)
        layout = QVBoxLayout(dlg)

        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setPlainText("\n\n".join(violations))
        layout.addWidget(text_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(dlg.accept)
        layout.addWidget(buttons)

        dlg.exec()

    def _show_tsp_info(self) -> None:
        """Show information about TSP computation constraints."""
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(
            self,
            "TSP Computation — Info",
            "Edge Distance Limit\n\n"
            "Edges whose distance exceeds 10000 units are treated as impassable "
            "and are excluded from all route calculations (greedy, exhaustive, and "
            "shortest-path).\n\n"
            "If this constraint makes a complete route impossible — i.e. no permutation "
            "of waypoints can be connected using only passable edges — the solver returns "
            "an infinite distance and no route is displayed.\n\n"
            "This serves in order to prevent the solver from considering unrealistic routes "
            "when you use override and as a capability for user to force certain paths."
        )

    def _open_override_distances(self) -> None:
        """Open the Override Distances dialog."""
        from tsp_mapper.gui.dialogs.override_distances import OverrideDistancesDialog
        dlg = OverrideDistancesDialog(self.project, parent=self)
        dlg.exec()

    def _open_configure_gather(self) -> None:
        """Open the Configure Points Gathering dialog."""
        from tsp_mapper.gui.dialogs.gather_points import GatherPointsDialog
        dlg = GatherPointsDialog(self.project, parent=self)
        dlg.exec()
