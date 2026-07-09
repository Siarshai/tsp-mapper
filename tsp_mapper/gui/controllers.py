"""Controllers that bind UI actions to core commands."""
from __future__ import annotations

import logging
from typing import Optional, TYPE_CHECKING

log = logging.getLogger(__name__)

from PyQt6.QtWidgets import QMessageBox, QInputDialog, QFileDialog

from tsp_mapper.core.commands import UndoStack
from tsp_mapper.core.model import Project, MapSpec, DEFAULT_LAND_TYPE_ID
from tsp_mapper.gui.tools import (
    AddPolygonTool, AddLineTool,
    VertexEditTool,
    AddWaypointTool, MoveWaypointTool,
    RulerLineTool, RulerLineEditTool, UnifiedDeleteTool,
    AddVerticeTool, RemoveVerticeTool,
)

if TYPE_CHECKING:
    from tsp_mapper.gui.main_window import MainWindow


class ApplicationController:
    """Main controller for the application."""
    
    def __init__(self, main_window: MainWindow):
        self.main_window = main_window
        self.project = main_window.project
        self.undo_stack = getattr(main_window, "undo_stack", UndoStack())
        self.main_window.undo_stack = self.undo_stack
        self.dirty = False
        self.current_filepath: Optional[str] = None

        log.info("ApplicationController initialised")
        self._wire_menus()
        self._wire_toolbar()
        self._wire_shortcuts()

        mw = self.main_window
        canvas = self.canvas

        # Repaint canvas on any project change
        canvas.project_changed.connect(canvas.update)

        # Discard stale TSP result whenever the project is mutated
        canvas.project_changed.connect(self._discard_tsp)

        # Keep panel lists in sync with tool-driven changes
        canvas.project_changed.connect(mw.polygon_panel._populate_list)
        canvas.project_changed.connect(mw.waypoint_panel.refresh)
        canvas.project_changed.connect(mw.line_panel.refresh)

        # Panel mutations → project_changed (triggers repaint + list refresh above)
        mw.polygon_panel.polygon_changed.connect(canvas.project_changed.emit)
        mw.line_panel.line_changed.connect(canvas.project_changed.emit)
        mw.waypoint_panel.waypoint_changed.connect(canvas.project_changed.emit)
        mw.landtype_panel.land_type_changed.connect(canvas.project_changed.emit)
        mw.linetype_panel.line_type_changed.connect(canvas.project_changed.emit)

        # Panel selection → canvas highlight
        mw.polygon_panel.polygon_selected.connect(lambda s: canvas.highlight_polygon(int(s)))
        mw.line_panel.line_selected.connect(canvas.highlight_line)

        # Tools panel activates drawing/editing tools
        mw.tools_panel.pan_requested.connect(self._deactivate_tool)
        mw.tools_panel.delete_requested.connect(self._activate_unified_delete)
        mw.tools_panel.add_polygon_requested.connect(self._activate_add_polygon)
        mw.tools_panel.edit_polygon_requested.connect(lambda: self._activate_edit('polygon'))
        mw.tools_panel.add_line_requested.connect(self._activate_add_line)
        mw.tools_panel.edit_line_requested.connect(lambda: self._activate_edit('line'))
        mw.tools_panel.add_waypoint_requested.connect(self._activate_add_waypoint)
        mw.tools_panel.edit_waypoint_requested.connect(self._activate_move_waypoint)
        mw.tools_panel.ruler_add_requested.connect(self._activate_ruler_add)
        mw.tools_panel.ruler_edit_requested.connect(self._activate_ruler_edit)
        mw.tools_panel.add_vertice_requested.connect(self._activate_add_vertice)
        mw.tools_panel.remove_vertice_requested.connect(self._activate_remove_vertice)

        # Sync active-tool highlight on any tool change (including ESC)
        canvas.tool_changed.connect(self._on_tool_changed)
    
    @property
    def canvas(self):
        return self.main_window.canvas

    def _wire_toolbar(self) -> None:
        """Toolbar is no longer used; all tools are accessed via panel buttons."""
        pass

    def _wire_shortcuts(self) -> None:
        """Register keyboard shortcuts for tool activation."""
        from PyQt6.QtGui import QShortcut, QKeySequence
        mw = self.main_window
        QShortcut(QKeySequence("A"), mw).activated.connect(self._activate_add_polygon)
        QShortcut(QKeySequence("D"), mw).activated.connect(self._activate_add_waypoint)
        QShortcut(QKeySequence("S"), mw).activated.connect(self._activate_add_line)
        QShortcut(QKeySequence("E"), mw).activated.connect(lambda: self._activate_edit('polygon'))
        QShortcut(QKeySequence("T"), mw).activated.connect(self._activate_move_waypoint)
        QShortcut(QKeySequence("R"), mw).activated.connect(lambda: self._activate_edit('line'))
        QShortcut(QKeySequence("Y"), mw).activated.connect(self._activate_ruler_add)

    # ------------------------------------------------------------------
    # Tool activation helpers
    # ------------------------------------------------------------------

    def _selected_land_type_id(self) -> str:
        """Return the land type currently selected in the panel, or the first available one."""
        from PyQt6.QtCore import Qt
        item = self.main_window.landtype_panel.list_widget.currentItem()
        if item:
            return item.data(Qt.ItemDataRole.UserRole)
        non_default = [lt for lt in self.project.land_types if lt.id != DEFAULT_LAND_TYPE_ID]
        if non_default:
            return non_default[0].id
        return DEFAULT_LAND_TYPE_ID

    def _selected_line_type_id(self) -> str:
        """Return the line type currently selected in the panel, or the first available one."""
        from PyQt6.QtCore import Qt
        item = self.main_window.linetype_panel.list_widget.currentItem()
        if item:
            return item.data(Qt.ItemDataRole.UserRole)
        if self.project.line_types:
            return self.project.line_types[0].id
        return ""

    def _activate_add_polygon(self) -> None:
        # Pass method reference — evaluated at finish time to pick up panel selection changes
        self.canvas.current_tool = AddPolygonTool(self.undo_stack, self.project, self._selected_land_type_id)
        self.main_window.status_bar.showMessage(
            "Add Polygon — left-click: add vertex | right-click / Enter: finish | Backspace: remove last vertex"
        )

    def _activate_add_line(self) -> None:
        line_type_id = self._selected_line_type_id()
        if not line_type_id:
            QMessageBox.information(
                self.main_window, "No Line Types",
                "Create a line type first (Edit → Line Types)."
            )
            return
        # Pass method reference — evaluated at finish time to pick up panel selection changes
        self.canvas.current_tool = AddLineTool(self.undo_stack, self.project, self._selected_line_type_id)
        self.main_window.status_bar.showMessage(
            "Add Line — left-click: add vertex | right-click / Enter: finish"
        )

    def _activate_edit(self, target_type: str) -> None:
        self.canvas.current_tool = VertexEditTool(self.undo_stack, self.project, target_type)
        kind = "polygons" if target_type == 'polygon' else "lines"
        self.main_window.status_bar.showMessage(
            f"Edit Vertices — drag any vertex of any {kind} to move it"
        )

    def _activate_add_waypoint(self) -> None:
        self.canvas.current_tool = AddWaypointTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage("Add Waypoint — left-click to place a waypoint")

    def _activate_move_waypoint(self) -> None:
        self.canvas.current_tool = MoveWaypointTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage("Move Waypoint — drag any waypoint to reposition it")

    def _activate_unified_delete(self) -> None:
        self.canvas.current_tool = UnifiedDeleteTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage("Delete — click to remove waypoint, line, or polygon")

    def _activate_add_vertice(self) -> None:
        self.canvas.current_tool = AddVerticeTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage(
            "Add Vertex \u2014 click an edge to insert a vertex at that point"
        )

    def _activate_remove_vertice(self) -> None:
        self.canvas.current_tool = RemoveVerticeTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage(
            "Remove Vertex \u2014 click a vertex to remove it (shape deleted if below minimum)"
        )

    def _deactivate_tool(self) -> None:
        self.canvas.current_tool = None
        self.main_window.status_bar.showMessage("Ready")

    def _on_tool_changed(self) -> None:
        """Update the Tools panel highlight to reflect the current tool."""
        tool = self.canvas.current_tool
        if tool is None:
            name = "pan"
        elif isinstance(tool, AddPolygonTool):
            name = "add_polygon"
        elif isinstance(tool, VertexEditTool):
            name = "edit_polygon" if tool.target_type == "polygon" else "edit_line"
        elif isinstance(tool, AddLineTool):
            name = "add_line"
        elif isinstance(tool, AddWaypointTool):
            name = "add_waypoint"
        elif isinstance(tool, MoveWaypointTool):
            name = "edit_waypoint"
        elif isinstance(tool, UnifiedDeleteTool):
            name = "delete"
        elif isinstance(tool, RulerLineTool):
            name = "ruler_add"
        elif isinstance(tool, RulerLineEditTool):
            name = "ruler_edit"
        elif isinstance(tool, AddVerticeTool):
            name = "add_vertice"
        elif isinstance(tool, RemoveVerticeTool):
            name = "remove_vertice"
        else:
            name = None
        self.main_window.tools_panel.set_active(name)

    def _wire_menus(self) -> None:
        """Connect menu actions to handlers."""
        # File menu
        self.main_window.file_menu.triggered.connect(self._on_file_menu)
        
        # Edit menu
        self.main_window.edit_menu.triggered.connect(self._on_edit_menu)
        
        # View menu
        self.main_window.view_menu.triggered.connect(self._on_view_menu)
        
        # Compute menu
        self.main_window.compute_menu.triggered.connect(self._on_compute_menu)
        
        # Export menu
        self.main_window.export_menu.triggered.connect(self._on_export_menu)

        # Persistent export settings
        self.export_upscale_factor: int = 2
    
    def _on_file_menu(self, action) -> None:
        """Handle File menu actions."""
        text = action.text()
        
        if text == "&New Map":
            self._new_map()
        elif text == "&Open":
            self._open_map()
        elif text == "&Save":
            self._save_map()
        elif text == "Save &As":
            self._save_map_as()
        elif text == "E&xit":
            self._exit_application()
    
    def _on_edit_menu(self, action) -> None:
        """Handle Edit menu actions."""
        text = action.text()
        
        if text == "&Undo":
            if self.undo_stack.can_undo():
                log.info("Undo")
                self.undo_stack.undo(self.project)
                self._mark_dirty()
                self.canvas.project_changed.emit()
                self.canvas.update()
        elif text == "&Redo":
            if self.undo_stack.can_redo():
                log.info("Redo")
                self.undo_stack.redo(self.project)
                self._mark_dirty()
                self.canvas.project_changed.emit()
                self.canvas.update()
    
    def _on_view_menu(self, action) -> None:
        """Handle View menu actions."""
        mw = self.main_window
        # Always use canvas.project — it is the live project even after File → Open
        project = self.canvas.project
        if action is mw._action_toggle_wp_lines:
            self._cycle_wp_lines()
        elif action is mw._action_toggle_legend:
            val = not project.display.show_legend
            project.display.show_legend = val
            action.setChecked(val)
            self._refresh_canvas()
        elif action is mw._action_show_solution:
            self.canvas.show_solution = action.isChecked()
            self.canvas.update()
        elif action is mw._action_cycle_suboptimal:
            self._cycle_suboptimal()

    def _cycle_wp_lines(self) -> None:
        """Advance the waypoint-lines verbosity by one step and update the menu label."""
        from tsp_mapper.gui.render import _WP_LINES_CYCLE, _WP_LINES_LABELS
        project = self.canvas.project
        mw = self.main_window
        current = getattr(project.display, "waypoint_lines_mode", "none")
        # Normalise any legacy value
        if current not in _WP_LINES_CYCLE:
            current = "none"
        next_pos = (_WP_LINES_CYCLE.index(current) + 1) % len(_WP_LINES_CYCLE)
        new_mode = _WP_LINES_CYCLE[next_pos]
        project.display.waypoint_lines_mode = new_mode
        project.display.show_waypoint_lines = new_mode != "none"
        project.display.show_waypoint_distances = new_mode != "none"
        label = _WP_LINES_LABELS[new_mode]
        mw._action_toggle_wp_lines.setText(f"Waypoint Lines: {label}")
        self._refresh_canvas()

    def _cycle_suboptimal(self) -> None:
        """Advance the suboptimal-route display by one step and update the menu label."""
        _LABELS = [
            (0,  "Greedy"),
            (1,  "2nd Fastest"),
            (2,  "3rd Fastest"),
            (3,  "4th Fastest"),
            (4,  "5th Fastest"),
            (5,  "6th Fastest"),
            (6,  "7th Fastest"),
            (7,  "8th Fastest"),
            (8,  "9th Fastest"),
            (-1, "Optimal Only"),
        ]
        idx = self.canvas.suboptimal_display_index
        order = [e[0] for e in _LABELS]
        next_pos = (order.index(idx) + 1) % len(order)
        new_idx = order[next_pos]
        self.canvas.suboptimal_display_index = new_idx
        label = dict(_LABELS)[new_idx]
        self.main_window._action_cycle_suboptimal.setText(f"Suboptimal: {label}")
        self.main_window.status_bar.showMessage(f"Suboptimal overlay: {label}")
        self.canvas.update()

    def _activate_ruler_add(self) -> None:
        self.canvas.current_tool = RulerLineTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage(
            "Ruler — click to add nodes; right-click or Enter to finish; Backspace to undo last"
        )

    def _activate_ruler_edit(self) -> None:
        if not self.canvas.ruler_vertices:
            self.main_window.status_bar.showMessage("Ruler Edit — no ruler line to edit")
            return
        self.canvas.current_tool = RulerLineEditTool(self.undo_stack, self.project)
        self.main_window.status_bar.showMessage("Ruler Edit — drag vertices to adjust")

    def _activate_ruler(self) -> None:
        """Legacy stub — no-op after ruler was moved to the Tools panel."""

    def _deactivate_ruler(self) -> None:
        """Legacy stub — no-op after ruler was moved to the Tools panel."""

    def _on_compute_menu(self, action) -> None:
        """Handle Compute menu actions."""
        mw = self.main_window
        tsp_mode_actions = (
            mw._action_tsp_round_trip,
            mw._action_tsp_open,
            mw._action_tsp_fixed,
            mw._action_tsp_shortest,
            mw._action_tsp_gather_loop,
            mw._action_tsp_gather_path,
            mw._action_tsp_gather_fixed,
        )
        if action in tsp_mode_actions:
            self._set_tsp_mode(action)
        elif action is mw._action_ignore_hidden_zones:
            self.canvas.ignore_hidden_zones = action.isChecked()
            self.canvas.update()
        elif action.text() == "Compute &Optimal Path":
            self._compute_tsp()

    def _set_tsp_mode(self, selected_action) -> None:
        """Update project TSP mode and keep checkmarks mutually exclusive."""
        mw = self.main_window
        mode_map = {
            mw._action_tsp_round_trip: "round_trip",
            mw._action_tsp_open: "open",
            mw._action_tsp_fixed: "open_fixed",
            mw._action_tsp_shortest: "shortest_path",
            mw._action_tsp_gather_loop: "gather_loop",
            mw._action_tsp_gather_path: "gather_path",
            mw._action_tsp_gather_fixed: "gather_fixed",
        }
        # Uncheck all, check selected
        for act in mode_map:
            act.setChecked(act is selected_action)
        self.project.tsp.mode = mode_map[selected_action]
        log.info("TSP mode set to %s", self.project.tsp.mode)

        self.main_window.status_bar.showMessage(
            f"TSP mode: {self.project.tsp.mode}"
        )

    def _prompt_tsp_endpoints(self) -> None:
        """Ask the user for start and end waypoint indices (1-based) for fixed-endpoint mode."""
        n = len(self.project.waypoints)
        if n < 2:
            QMessageBox.information(
                self.main_window, "Fixed Endpoints",
                "Add at least 2 waypoints before selecting Fixed Endpoints mode."
            )
            return

        start_1, ok = QInputDialog.getInt(
            self.main_window, "Fixed Endpoints",
            f"Start waypoint (1–{n}):",
            (self.project.tsp.start_idx or 0) + 1, 1, n, 1
        )
        if not ok:
            return
        end_choices = [i + 1 for i in range(n) if i != start_1 - 1]
        default_end = (
            self.project.tsp.end_idx + 1
            if self.project.tsp.end_idx is not None and self.project.tsp.end_idx != start_1 - 1
            else end_choices[-1]
        )
        end_1, ok = QInputDialog.getInt(
            self.main_window, "Fixed Endpoints",
            f"End waypoint (1–{n}, must differ from start):",
            default_end, 1, n, 1
        )
        if not ok:
            return
        if end_1 == start_1:
            QMessageBox.warning(
                self.main_window, "Fixed Endpoints",
                "Start and end waypoints must be different."
            )
            return
        self.project.tsp.start_idx = start_1 - 1
        self.project.tsp.end_idx = end_1 - 1
    
    def _on_export_menu(self, action) -> None:
        """Handle Export menu actions."""
        mw = self.main_window
        if action is mw._action_export_options:
            self._open_export_options()
            return
        if action is mw._action_export_everything:
            self._export_everything()
            return
        text = action.text()
        if text == "Map Only":
            self._export_map("map_only")
        elif text == "With Legend":
            self._export_map("with_legend")
        elif text == "With Waypoints":
            self._export_map("with_waypoints")
        elif text == "With Paths":
            self._export_map("with_paths")
        elif text == "With Solution":
            self._export_map("with_solution")
        elif text == "Export Distances":
            self._export_distances()
        elif action is mw._action_export_solutions:
            self._export_solutions()

    def _export_distances(self) -> None:
        """Export pairwise distances between all waypoints as a CSV file."""
        import csv
        from tsp_mapper.core.distance import distance_matrix

        wps = self.project.waypoints
        if len(wps) < 2:
            QMessageBox.information(
                self.main_window, "Export Distances",
                "Add at least 2 waypoints before exporting distances."
            )
            return

        path, _ = QFileDialog.getSaveFileName(
            self.main_window,
            "Export Distances",
            "",
            "CSV Files (*.csv)",
        )
        if not path:
            return

        try:
            matrix = distance_matrix(self.project)
            n = len(wps)
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["IDX_POINT_FROM", "IDX_POINT_TO", "DISTANCE"])
                for i in range(n):
                    for j in range(n):
                        if i != j:
                            writer.writerow([i, j, matrix[i][j]])
        except Exception as exc:
            log.error("Export distances failed: %s", exc)
            QMessageBox.critical(self.main_window, "Export Failed", str(exc))
            return

        log.info("Distances exported to %s", path)
        self.main_window.status_bar.showMessage(f"Distances exported to {path}")

    def _open_export_options(self) -> None:
        """Show the Export Options dialog and persist settings."""
        from PyQt6.QtWidgets import QDialog, QFormLayout, QSpinBox, QDialogButtonBox, QVBoxLayout
        dlg = QDialog(self.main_window)
        dlg.setWindowTitle("Export Options")
        form = QFormLayout()
        spin = QSpinBox()
        spin.setMinimum(1)
        spin.setMaximum(16)
        spin.setValue(self.export_upscale_factor)
        spin.setToolTip("Multiply render resolution by this factor before saving the image.")
        form.addRow("Upscale factor:", spin)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        dlg.setLayout(layout)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.export_upscale_factor = spin.value()
    
    def _new_map(self) -> None:
        """Create a new map."""
        if self.dirty:
            reply = QMessageBox.question(
                self.main_window,
                "Unsaved Changes",
                "Save changes before creating a new map?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return
            elif reply == QMessageBox.StandardButton.Yes:
                self._save_map()

        # Single dialog with all map settings
        from PyQt6.QtWidgets import (
            QDialog, QFormLayout, QSpinBox, QDoubleSpinBox,
            QDialogButtonBox, QVBoxLayout,
        )
        dlg = QDialog(self.main_window)
        dlg.setWindowTitle("New Map")
        form = QFormLayout()

        w_spin = QSpinBox()
        w_spin.setRange(100, 10000)
        w_spin.setValue(877)
        w_spin.setSuffix(" px")
        form.addRow("Width:", w_spin)

        h_spin = QSpinBox()
        h_spin.setRange(100, 10000)
        h_spin.setValue(620)
        h_spin.setSuffix(" px")
        form.addRow("Height:", h_spin)

        ppu_spin = QDoubleSpinBox()
        ppu_spin.setRange(1.0, 1000.0)
        ppu_spin.setValue(100.0)
        ppu_spin.setDecimals(1)
        ppu_spin.setSuffix(" px / unit")
        form.addRow("Distance per px:", ppu_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        dlg.setLayout(layout)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        width = w_spin.value()
        height = h_spin.value()
        px_per_unit = ppu_spin.value()
        
        # Create new project
        self.project = Project(map_spec=MapSpec(width, height, px_per_unit))
        self.undo_stack.clear()
        self.dirty = False
        self.current_filepath = None
        self.main_window.project = self.project
        self.canvas.project = self.project
        # Sync all panel project references so their lists stay consistent
        mw = self.main_window
        mw.polygon_panel.project = self.project
        mw.polygon_panel._populate_list()
        mw.waypoint_panel.project = self.project
        mw.waypoint_panel.refresh()
        mw.line_panel.project = self.project
        mw.line_panel.refresh()
        mw.landtype_panel.project = self.project
        mw.landtype_panel._populate_list()
        mw.linetype_panel.project = self.project
        mw.linetype_panel._populate_list()
        self._refresh_canvas()
        log.info("New map created: %dx%d px, %.1f px/unit", width, height, px_per_unit)
        self.main_window.status_bar.showMessage("New map created")
    
    def _open_map(self) -> None:
        """Open an existing map."""
        log.info("Open map requested")
        self.main_window._open_file()
        # Sync controller's project reference to whatever _open_file loaded
        self.project = self.canvas.project
        # Clear per-session state that belongs to the previous project
        self.canvas.ruler_vertices = None
        self.canvas.tsp_result_greedy = None
        self.canvas.tsp_result_optimal = None
        self.canvas.show_solution = False
        self.main_window._action_show_solution.setChecked(False)
        self.canvas.current_tool = None
        self.canvas.update()

    def _save_map(self) -> None:
        """Save the current map."""
        self.main_window._save_file()

    def _save_map_as(self) -> None:
        """Save the map with a new name."""
        self.main_window._save_file_as()
    
    def _exit_application(self) -> None:
        """Exit the application."""
        log.info("Exit requested (dirty=%s)", self.dirty)
        if self.dirty:
            reply = QMessageBox.question(
                self.main_window,
                "Unsaved Changes",
                "Save changes before exiting?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return
            elif reply == QMessageBox.StandardButton.Yes:
                self._save_map()
        
        self.main_window.close()
    
    def _manage_land_types(self) -> None:
        """Show and focus the land type management panel."""
        self.main_window.landtype_dock.show()
        self.main_window.landtype_dock.raise_()
        self.main_window.status_bar.showMessage("Land types panel ready")
    
    def _manage_line_types(self) -> None:
        """Show and focus the line type management panel."""
        self.main_window.linetype_dock.show()
        self.main_window.linetype_dock.raise_()
        self.main_window.status_bar.showMessage("Line types panel ready")
    
    def _discard_tsp(self) -> None:
        """Clear any computed TSP solution from the canvas."""
        had_solution = (
            self.canvas.tsp_result_greedy is not None
            or self.canvas.tsp_result_optimal is not None
        )
        self.canvas.tsp_result_greedy = None
        self.canvas.tsp_result_optimal = None
        self.canvas.show_solution = False
        self.main_window._action_show_solution.setChecked(False)
        if had_solution:
            log.info("TSP solution discarded")
            self.canvas.update()
            self.main_window.status_bar.showMessage("TSP solution discarded")

    def _export_solutions(self) -> None:
        """Export all computed solutions (greedy + optimal top routes) as CSV."""
        import csv

        optimal = self.canvas.tsp_result_optimal
        greedy  = self.canvas.tsp_result_greedy

        if optimal is None and greedy is None:
            QMessageBox.information(
                self.main_window, "Export Solutions",
                "No solution computed yet. Run Compute Optimal Path first."
            )
            return

        mode = self.project.tsp.mode
        default_name = f"solutions-{mode}.csv"

        path, _ = QFileDialog.getSaveFileName(
            self.main_window,
            "Export Solutions",
            default_name,
            "CSV Files (*.csv)",
        )
        if not path:
            return

        _RANK_LABELS = [
            "Optimal",
            "2nd Fastest", "3rd Fastest", "4th Fastest", "5th Fastest",
            "6th Fastest", "7th Fastest", "8th Fastest", "9th Fastest",
        ]

        def _route_str(route: list[int]) -> str:
            return "-".join(str(i + 1) for i in route)

        rows: list[tuple[str, str, float]] = []

        if greedy is not None:
            rows.append(("Greedy", _route_str(greedy.route), greedy.total_distance))

        if optimal is not None:
            top_routes = optimal.top_routes or [optimal]
            for rank_idx, result in enumerate(top_routes):
                label = _RANK_LABELS[rank_idx] if rank_idx < len(_RANK_LABELS) else f"#{rank_idx + 1}"
                rows.append((label, _route_str(result.route), result.total_distance))

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["NAME", "ROUTE", "DISTANCE"])
                for name, route, dist in rows:
                    writer.writerow([name, route, dist])
        except Exception as exc:
            log.error("Export solutions failed: %s", exc)
            QMessageBox.critical(self.main_window, "Export Failed", str(exc))
            return

        log.info("Solutions exported to %s (%d rows)", path, len(rows))
        self.main_window.status_bar.showMessage(f"Solutions exported to {path}")

    def _compute_tsp(self) -> None:
        """Compute both greedy and exhaustive TSP and overlay both on the live canvas."""
        wps = self.project.waypoints
        log.info("Compute TSP requested: mode=%s, waypoints=%d", self.project.tsp.mode, len(wps))
        if len(wps) < 2:
            QMessageBox.information(
                self.main_window, "Compute TSP",
                "Add at least 2 waypoints before computing."
            )
            return

        tsp = self.project.tsp
        mode = tsp.mode
        n = len(wps)

        # Determine start/end indices based on mode
        if mode == "open":
            # Always start at node 1 (index 0), visit all, end at last visited
            start = 0
            end = None
        elif mode in ("open_fixed", "shortest_path"):
            # Always start at node 1 (index 0), end at last node (index n-1)
            start = 0
            end = n - 1
        else:
            start = 0
            end = None

        from tsp_mapper.core.distance import distance_matrix
        from tsp_mapper.core.tsp import solve_tsp, shortest_path_between, gather_greedy, gather_exhaustive, feasibility_warning

        use_revisiting = self.main_window._action_enable_revisiting.isChecked()
        ignore_hidden = self.main_window._action_ignore_hidden_zones.isChecked()

        # Gather-points modes: greedy + exhaustive
        if mode in ("gather_loop", "gather_path", "gather_fixed"):
            if feasibility_warning(len(wps)):
                reply = QMessageBox.question(
                    self.main_window, "Large Route",
                    f"{len(wps)} waypoints — exhaustive gather search may be very slow.\n"
                    "Compute anyway?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return
            try:
                matrix = distance_matrix(self.project, ignore_hidden=ignore_hidden)
                wp_points_map = self.project.tsp.waypoint_points or {}
                pts_list = [wp_points_map.get(i, 100.0) for i in range(len(wps))]
                threshold = self.project.tsp.gather_threshold
                if use_revisiting:
                    from tsp_mapper.core.tsp import solve_with_revisiting
                    greedy_result, optimal_result = solve_with_revisiting(
                        matrix, mode, points=pts_list, threshold=threshold
                    )
                else:
                    greedy_result  = gather_greedy(matrix, pts_list, threshold, mode)
                    optimal_result = gather_exhaustive(matrix, pts_list, threshold, mode)
            except Exception as exc:
                QMessageBox.critical(self.main_window, "TSP Error", str(exc))
                return
            if greedy_result.total_distance == float('inf') and optimal_result.total_distance == float('inf'):
                QMessageBox.warning(
                    self.main_window, "Cannot Gather Enough Points",
                    "Not enough points can be gathered to meet the threshold.\n"
                    "Either the total available points are below the threshold, or "
                    "some waypoints are unreachable due to impassable edges."
                )
                return
            self.canvas.tsp_result_greedy  = greedy_result  if greedy_result.total_distance  != float('inf') else None
            self.canvas.tsp_result_optimal = optimal_result if optimal_result.total_distance != float('inf') else None
            self.canvas.tsp_closed = (mode == "gather_loop")
            self._show_solution_after_compute()
            log.info(
                "Gather TSP done: greedy=%.4f, exhaustive=%.4f",
                greedy_result.total_distance, optimal_result.total_distance,
            )
            def _fmt_gather(result):
                if result is None or result.total_distance == float('inf'):
                    return "inf"
                collected = sum(
                    (self.project.tsp.waypoint_points or {}).get(i, 100.0)
                    for i in result.route
                )
                return f"{result.total_distance:.2f} ({len(result.route)} wps, {collected:g} pts)"
            self.main_window.status_bar.showMessage(
                f"Gather greedy: {_fmt_gather(greedy_result)}  |  "
                f"optimal: {_fmt_gather(optimal_result)}"
            )
            return

        # Shortest-path mode: Dijkstra, no exhaustive TSP needed
        if mode == "shortest_path":
            try:
                matrix = distance_matrix(self.project, ignore_hidden=ignore_hidden)
                result = shortest_path_between(matrix, start=start, end=end)
            except Exception as exc:
                QMessageBox.critical(self.main_window, "TSP Error", str(exc))
                return
            if result.total_distance == float('inf'):
                QMessageBox.warning(
                    self.main_window, "No Path Found",
                    "No path exists between the selected waypoints.\n"
                    "All routes are blocked by edges exceeding the 100\u202f000-unit distance limit."
                )
                return
            self.canvas.tsp_result_greedy  = None
            self.canvas.tsp_result_optimal = result
            self.canvas.tsp_closed = False
            self._show_solution_after_compute()
            log.info("Shortest path: %.4f (%d hops)", result.total_distance, len(result.route))
            self.main_window.status_bar.showMessage(
                f"Shortest path: {result.total_distance:.2f}  ({len(result.route)} waypoints visited)"
            )
            return

        # Warn if exhaustive search may be slow
        if feasibility_warning(len(wps)):
            reply = QMessageBox.question(
                self.main_window, "Large Route",
                f"{len(wps)} waypoints — exhaustive search may be very slow.\n"
                "Compute anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        try:
            matrix = distance_matrix(self.project, ignore_hidden=ignore_hidden)
            if use_revisiting:
                from tsp_mapper.core.tsp import solve_with_revisiting
                greedy_result, optimal_result = solve_with_revisiting(
                    matrix, mode, start=start, end=end
                )
            else:
                greedy_result  = solve_tsp(matrix, mode=mode, start=start, end=end, method="greedy")
                optimal_result = solve_tsp(matrix, mode=mode, start=start, end=end, method="exhaustive")
        except Exception as exc:
            QMessageBox.critical(self.main_window, "TSP Error", str(exc))
            return

        if greedy_result.total_distance == float('inf') and optimal_result.total_distance == float('inf'):
            QMessageBox.warning(
                self.main_window, "No Valid Route",
                "No complete route exists visiting all waypoints.\n"
                "All routes are blocked by edges exceeding the 100\u202f000-unit distance limit."
            )
            return

        self.canvas.tsp_result_greedy  = greedy_result if greedy_result.total_distance != float('inf') else None
        self.canvas.tsp_result_optimal = optimal_result if optimal_result.total_distance != float('inf') else None
        self.canvas.tsp_closed = (mode == "round_trip")
        self._show_solution_after_compute()
        g_dist = f"{greedy_result.total_distance:.2f}" if greedy_result.total_distance != float('inf') else "inf"
        o_dist = f"{optimal_result.total_distance:.2f}" if optimal_result.total_distance != float('inf') else "inf"
        log.info("TSP done: greedy=%s, optimal=%s (%d waypoints)", g_dist, o_dist, len(wps))
        self.main_window.status_bar.showMessage(
            f"TSP: greedy {g_dist}  |  "
            f"optimal {o_dist}  ({len(wps)} waypoints)"
        )
    
    def _show_solution_after_compute(self) -> None:
        """Auto-enable the Show Solution toggle and repaint after a successful compute."""
        self.canvas.show_solution = True
        self.main_window._action_show_solution.setChecked(True)
        self.canvas.update()

    def _project_base_name(self) -> str:
        """Return the project name derived from the current file path, or 'untitled'."""
        import os
        path = getattr(self, "current_filepath", None) or getattr(self.main_window, "_current_path", None)
        if path:
            return os.path.splitext(os.path.basename(path))[0]
        return "untitled"

    def _export_map(self, export_type: str) -> None:
        """Export the map to a PNG or JPEG file."""
        from tsp_mapper.gui.render import render_to_qimage, RenderOptions

        options = self._build_render_options(export_type)
        if options is None:
            return  # TSP solve failed or was cancelled
        options.upscale_factor = self.export_upscale_factor

        image = render_to_qimage(self.project, options)

        _SUFFIX = {
            "map_only": "only_map",
            "with_legend": "with_legend",
            "with_waypoints": "with_waypoints",
            "with_paths": "with_paths",
            "with_solution": "with_solution",
        }
        default_name = f"{self._project_base_name()}_{_SUFFIX.get(export_type, export_type)}.png"

        path, selected_filter = QFileDialog.getSaveFileName(
            self.main_window,
            "Export Map",
            default_name,
            "PNG Image (*.png);;JPEG Image (*.jpg *.jpeg)",
        )
        if not path:
            return

        fmt = "JPEG" if selected_filter.startswith("JPEG") else "PNG"
        if not image.save(path, fmt):
            log.error("Export failed: %s", path)
            QMessageBox.critical(self.main_window, "Export Failed", f"Could not save image to:\n{path}")
        else:
            log.info("Map exported (%s) to %s", fmt, path)
            self.main_window.status_bar.showMessage(f"Exported to {path}")

    def _export_everything(self) -> None:
        """Export all map variants as PNG files plus distances and solutions CSVs."""
        import os
        import csv
        from tsp_mapper.gui.render import render_to_qimage

        directory = QFileDialog.getExistingDirectory(
            self.main_window,
            "Export Everything — Choose Directory",
            "",
        )
        if not directory:
            return

        base = self._project_base_name()

        _VARIANTS = [
            ("map_only",        f"{base}_only_map.png"),
            ("with_legend",     f"{base}_with_legend.png"),
            ("with_waypoints",  f"{base}_with_waypoints.png"),
            ("with_paths",      f"{base}_with_paths.png"),
            ("with_solution",   f"{base}_with_solution.png"),
        ]

        # If project has any hidden zones, also export a no-hidden-zones solution variant
        if self._project_has_hidden_zones():
            _VARIANTS.append(("with_solution_no_hidden", f"{base}_with_solution_no_hidden.png"))

        saved: list[str] = []
        failed: list[str] = []
        solution_options = None  # captured from with_solution pass for CSV reuse

        for export_type, filename in _VARIANTS:
            options = self._build_render_options(export_type)
            if options is None:
                failed.append(filename)
                continue
            if export_type == "with_solution":
                solution_options = options
            options.upscale_factor = self.export_upscale_factor
            image = render_to_qimage(self.project, options)
            dest = os.path.join(directory, filename)
            if image.save(dest, "PNG"):
                log.info("Export everything: saved %s", dest)
                saved.append(filename)
            else:
                log.error("Export everything: failed to save %s", dest)
                failed.append(filename)

        # --- Distances CSV (hidden-from-players zones affect all distances) ---
        wps = self.project.waypoints
        if len(wps) >= 2:
            dist_file = f"{base}_distances.csv"
            dist_dest = os.path.join(directory, dist_file)
            try:
                from tsp_mapper.core.distance import distance_matrix
                matrix = distance_matrix(self.project)
                n = len(wps)
                with open(dist_dest, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["IDX_POINT_FROM", "IDX_POINT_TO", "DISTANCE"])
                    for i in range(n):
                        for j in range(n):
                            if i != j:
                                writer.writerow([i, j, matrix[i][j]])
                log.info("Export everything: saved %s", dist_dest)
                saved.append(dist_file)
            except Exception as exc:
                log.error("Export everything: distances CSV failed: %s", exc)
                failed.append(dist_file)

        # --- Solutions CSV (reuse TSP results computed for with_solution image) ---
        if solution_options is not None:
            greedy  = solution_options.tsp_result_greedy
            optimal = solution_options.tsp_result_optimal
            if greedy is not None or optimal is not None:
                sols_file = f"{base}_solutions.csv"
                sols_dest = os.path.join(directory, sols_file)
                _RANK_LABELS = [
                    "Optimal",
                    "2nd Fastest", "3rd Fastest", "4th Fastest", "5th Fastest",
                    "6th Fastest", "7th Fastest", "8th Fastest", "9th Fastest",
                ]

                def _route_str(route: list[int]) -> str:
                    return "\u2192".join(str(i + 1) for i in route)

                rows: list[tuple[str, str, float]] = []
                if greedy is not None:
                    rows.append(("Greedy", _route_str(greedy.route), greedy.total_distance))
                if optimal is not None:
                    top_routes = optimal.top_routes or [optimal]
                    for rank_idx, result in enumerate(top_routes):
                        label = _RANK_LABELS[rank_idx] if rank_idx < len(_RANK_LABELS) else f"#{rank_idx + 1}"
                        rows.append((label, _route_str(result.route), result.total_distance))
                try:
                    with open(sols_dest, "w", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow(["NAME", "ROUTE", "DISTANCE"])
                        for name, route, dist in rows:
                            writer.writerow([name, route, dist])
                    log.info("Export everything: saved %s", sols_dest)
                    saved.append(sols_file)
                except Exception as exc:
                    log.error("Export everything: solutions CSV failed: %s", exc)
                    failed.append(sols_file)

        if saved:
            self.main_window.status_bar.showMessage(
                f"Exported {len(saved)} file(s) to {directory}"
            )
        if failed:
            QMessageBox.warning(
                self.main_window,
                "Export Everything",
                "Some files could not be saved:\n" + "\n".join(failed),
            )

    def _build_render_options(self, render_type: str):
        """Build RenderOptions for a given export/print type. Returns None on failure."""
        from tsp_mapper.gui.render import RenderOptions

        if render_type == "map_only":
            return RenderOptions()

        if render_type == "with_legend":
            return RenderOptions(show_legend=True)

        if render_type == "with_waypoints":
            return RenderOptions(show_waypoints=True, show_legend=True)

        if render_type == "with_paths":
            return RenderOptions(
                show_waypoints=True,
                show_paths=True,
                show_path_distances=True,
                show_legend=True,
                show_hidden=True,
            )

        if render_type == "with_solution":
            return self._build_solution_options()

        if render_type == "with_solution_no_hidden":
            return self._build_solution_options(ignore_hidden=True)

        return RenderOptions()

    def _build_solution_options(self, ignore_hidden: bool = False):
        """Compute TSP and build RenderOptions for the solution overlay."""
        from tsp_mapper.gui.render import RenderOptions
        from tsp_mapper.core.distance import distance_matrix
        from tsp_mapper.core.tsp import solve_tsp

        wps = self.project.waypoints
        if len(wps) < 2:
            QMessageBox.information(
                self.main_window, "No Solution",
                "Add at least 2 waypoints before exporting the solution."
            )
            return None

        use_revisiting = self.main_window._action_enable_revisiting.isChecked()

        try:
            matrix = distance_matrix(self.project, ignore_hidden=ignore_hidden)
            tsp = self.project.tsp
            mode = tsp.mode
            n = len(wps)
            start = tsp.start_idx if tsp.start_idx is not None else 0
            end = tsp.end_idx

            if mode == "shortest_path":
                from tsp_mapper.core.tsp import shortest_path_between
                if end is None:
                    end = n - 1
                sp_result = shortest_path_between(matrix, start=start, end=end)
                greedy_result  = None
                optimal_result = sp_result
            elif use_revisiting:
                from tsp_mapper.core.tsp import solve_with_revisiting
                wp_points_map = tsp.waypoint_points or {}
                pts_list = [wp_points_map.get(i, 100.0) for i in range(n)]
                greedy_result, optimal_result = solve_with_revisiting(
                    matrix, mode, start=start, end=end,
                    points=pts_list, threshold=tsp.gather_threshold,
                )
            else:
                if mode == "open_fixed" and end is None:
                    end = n - 1
                greedy_result  = solve_tsp(matrix, mode=mode, start=start, end=end, method="greedy")
                optimal_result = solve_tsp(matrix, mode=mode, start=start, end=end, method="exhaustive")
        except Exception as exc:
            QMessageBox.critical(self.main_window, "TSP Error", str(exc))
            return None

        # Suppress inf results — no valid route through blocked edges
        if greedy_result is not None and greedy_result.total_distance == float('inf'):
            greedy_result = None
        if optimal_result is not None and optimal_result.total_distance == float('inf'):
            optimal_result = None

        if greedy_result is None and optimal_result is None:
            QMessageBox.warning(
                self.main_window, "No Valid Route",
                "No complete route exists — all paths are blocked by edges exceeding "
                "the 100\u202f000-unit distance limit."
            )
            return None

        closed = (mode == "round_trip")
        return RenderOptions(
            show_waypoints=True,
            show_paths=True,
            show_path_distances=True,
            tsp_result_greedy=greedy_result,
            tsp_result_optimal=optimal_result,
            tsp_closed=closed,
            suboptimal_display_index=self.canvas.suboptimal_display_index,
            show_legend=True,
            show_hidden=True,
        )
    
    def _refresh_canvas(self) -> None:
        """Refresh the canvas display."""
        self.canvas.update()
        self.main_window.status_bar.showMessage("Ready")

    def _project_has_hidden_zones(self) -> bool:
        """Return True if the current project contains at least one hidden-from-players zone."""
        project = self.project
        hidden_lt_ids = {lt.id for lt in project.land_types if getattr(lt, "hidden_from_players", False)}
        if any(p.land_type_id in hidden_lt_ids for p in project.polygons):
            return True
        hidden_ltype_ids = {lt.id for lt in project.line_types if getattr(lt, "hidden_from_players", False)}
        if any(line.line_type_id in hidden_ltype_ids for line in project.lines):
            return True
        return False

    def _mark_dirty(self) -> None:
        """Mark project as modified."""
        self.dirty = True
        title = self.main_window.windowTitle()
        if not title.endswith("*"):
            self.main_window.setWindowTitle(title + " *")

