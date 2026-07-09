"""Panel widgets for type and polygon list management."""

import uuid
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
    QMessageBox, QInputDialog, QMenu
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from typing import Optional

from tsp_mapper.core.model import Project, LandType, LineType
from tsp_mapper.core.commands import (
    UndoStack, AddLandTypeCommand, DeleteLandTypeCommand,
    AddLineTypeCommand, DeleteLineTypeCommand, MovePolygonCommand,
    UpdateLandTypeCommand, UpdateLineTypeCommand, DeleteWaypointCommand,
    DeletePolygonCommand, DeleteLineCommand,
    RenamePolygonCommand, RenameLineCommand, RenameWaypointCommand,
)
from tsp_mapper.core.model import DEFAULT_LAND_TYPE_ID
from tsp_mapper.gui.dialogs.land_type import LandTypeDialog
from tsp_mapper.gui.dialogs.line_type import LineTypeDialog


class PolygonListPanel(QWidget):
    """Reorderable polygon list with drag support."""
    
    polygon_selected = pyqtSignal(str)  # Emits polygon ID
    polygon_changed = pyqtSignal()      # Emits after any mutation
    add_polygon_requested = pyqtSignal()    # Emits when Add button clicked
    edit_vertices_requested = pyqtSignal()  # Emits when Edit button clicked

    def __init__(self, project: Project, undo_stack: UndoStack):
        super().__init__()
        self.project = project
        self.undo_stack = undo_stack
        self._updating_list = False

        self.setWindowTitle("Polygons")
        self._setup_ui()
        self._populate_list()

    def _setup_ui(self):
        """Set up the UI."""
        layout = QVBoxLayout()
        
        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(24, 24))
        self.list_widget.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list_widget.itemSelectionChanged.connect(self._on_selection_changed)
        self.list_widget.itemDoubleClicked.connect(self._rename_selected)
        self.list_widget.model().rowsMoved.connect(self._on_reorder)
        self.list_widget.model().rowsInserted.connect(self._on_reorder)
        self.list_widget.model().rowsRemoved.connect(self._on_reorder)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self.list_widget)

        self.setLayout(layout)

    def _request_add(self) -> None:
        self.add_polygon_requested.emit()

    def _populate_list(self):
        """Populate the list with current polygons."""
        self._updating_list = True
        self.list_widget.clear()
        for i, polygon in enumerate(self.project.polygons):
            land_type = self.project.get_land_type(polygon.land_type_id)
            display_name = polygon.name if polygon.name else f"Polygon {i+1}"
            lt_name = land_type.name if land_type else "Unknown"
            mult_str = f" \u00d7{land_type.multiplier:g}" if land_type else ""
            label = f"{display_name} ({lt_name}{mult_str})"
            item = QListWidgetItem(label)
            if land_type:
                item.setIcon(_land_type_swatch(land_type))
            item.setData(Qt.ItemDataRole.UserRole, id(polygon))
            self.list_widget.addItem(item)
        self._updating_list = False

    def _list_order(self) -> list[int]:
        """Return current polygon identity order from the list."""
        order = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            order.append(item.data(Qt.ItemDataRole.UserRole))
        return order

    def _project_order(self) -> list[int]:
        """Return current polygon identity order from project state."""
        return [id(poly) for poly in self.project.polygons]

    def _find_move(self, old_order: list[int], new_order: list[int]) -> tuple[int, int] | tuple[None, None]:
        """Find a single move transforming old order into new order."""
        if old_order == new_order:
            return (None, None)
        n = len(old_order)
        for from_index in range(n):
            for to_index in range(n):
                trial = list(old_order)
                moved = trial.pop(from_index)
                trial.insert(to_index, moved)
                if trial == new_order:
                    return (from_index, to_index)
        return (None, None)
    
    def _delete_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.project.polygons):
            return
        poly = self.project.polygons[row]
        cmd = DeletePolygonCommand(row, poly)
        self.undo_stack.push_and_execute(cmd, self.project)
        self._populate_list()
        self.polygon_changed.emit()

    def _rename_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.project.polygons):
            return
        poly = self.project.polygons[row]
        current_name = poly.name if poly.name else f"Polygon {row + 1}"
        new_name, ok = QInputDialog.getText(
            self, "Rename Polygon", "Name:", text=current_name
        )
        if ok and new_name.strip() != current_name:
            cmd = RenamePolygonCommand(row, poly.name, new_name.strip())
            self.undo_stack.push_and_execute(cmd, self.project)
            self._populate_list()
            self.polygon_changed.emit()

    def _edit_vertices(self) -> None:
        self.edit_vertices_requested.emit()

    def _show_context_menu(self, pos) -> None:
        if self.list_widget.itemAt(pos) is None:
            return
        menu = QMenu(self)
        menu.addAction("Rename", self._rename_selected)
        menu.addAction("Delete", self._delete_selected)
        menu.exec(self.list_widget.viewport().mapToGlobal(pos))

    def _on_selection_changed(self):
        current_row = self.list_widget.currentRow()
        if current_row >= 0:
            self.polygon_selected.emit(str(current_row))
    
    def _on_reorder(self):
        """Handle polygon reordering via drag-drop."""
        if self._updating_list:
            return

        if self.list_widget.count() != len(self.project.polygons):
            return

        current_order = self._project_order()
        desired_order = self._list_order()

        if sorted(current_order) != sorted(desired_order):
            return

        from_index, to_index = self._find_move(current_order, desired_order)
        if from_index is None or to_index is None:
            return

        cmd = MovePolygonCommand(from_index, to_index)
        self.undo_stack.push_and_execute(cmd, self.project)
        self._populate_list()
        self.polygon_changed.emit()


def _land_type_swatch(land_type) -> QIcon:
    """Build a small colour/pattern swatch icon for a land type."""
    from tsp_mapper.gui.render import fill_pattern_to_brush
    size = 24
    pix = QPixmap(size, size)
    pix.fill(QColor(255, 255, 255))
    painter = QPainter(pix)
    color = tuple(land_type.color) if not isinstance(land_type.color, tuple) else land_type.color
    painter.fillRect(0, 0, size, size, fill_pattern_to_brush(land_type.pattern.value, color))
    painter.setPen(QColor(0, 0, 0))
    painter.drawRect(0, 0, size - 1, size - 1)
    painter.end()
    return QIcon(pix)


class LandTypeListPanel(QWidget):
    """Land type list management with Add/Edit/Delete."""
    
    land_type_changed = pyqtSignal()
    
    def __init__(self, project: Project, undo_stack: Optional[UndoStack] = None):
        super().__init__()
        self.project = project
        self.undo_stack = undo_stack or UndoStack()
        self._delete_warning_shown = False
        
        self.setWindowTitle("Land Types")
        self._setup_ui()
        self._populate_list()
    
    def _setup_ui(self):
        """Set up the UI."""
        layout = QVBoxLayout()
        
        # List widget
        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(24, 24))
        layout.addWidget(self.list_widget)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.add_button = QPushButton("Add")
        self.add_button.clicked.connect(self._add_land_type)
        button_layout.addWidget(self.add_button)
        
        self.edit_button = QPushButton("Edit")
        self.edit_button.clicked.connect(self._edit_land_type)
        button_layout.addWidget(self.edit_button)
        
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self._delete_land_type)
        button_layout.addWidget(self.delete_button)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
    
    def _populate_list(self):
        """Populate the list with current land types."""
        self.list_widget.clear()
        for land_type in self.project.land_types:
            item = QListWidgetItem(
                _land_type_swatch(land_type),
                f"{land_type.name}  \u00d7{land_type.multiplier:g}",
            )
            item.setData(Qt.ItemDataRole.UserRole, land_type.id)
            self.list_widget.addItem(item)
    
    def _add_land_type(self):
        """Add a new land type."""
        dialog = LandTypeDialog(self.project, mode="add")
        if dialog.exec() == dialog.DialogCode.Accepted:
            try:
                data = dialog.get_data()
            except ValueError as err:
                QMessageBox.warning(self, "Invalid Land Type", str(err))
                return
            
            # Create and add new land type
            new_type = LandType(
                id=str(uuid.uuid4()),
                name=data['name'],
                pattern=data['pattern'],
                color=data['color'],
                multiplier=data['multiplier'],
                hidden_from_players=data.get('hidden_from_players', False),
            )
            
            # Execute add command
            cmd = AddLandTypeCommand(new_type)
            self.undo_stack.push_and_execute(cmd, self.project)
            
            self._populate_list()
            self.land_type_changed.emit()
    
    def _edit_land_type(self):
        """Edit the selected land type."""
        current_item = self.list_widget.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Edit", "Please select a land type to edit")
            return
        
        land_type_id = current_item.data(Qt.ItemDataRole.UserRole)
        land_type = self.project.get_land_type(land_type_id)
        if not land_type:
            return
        
        dialog = LandTypeDialog(self.project, mode="edit", land_type=land_type)
        if dialog.exec() == dialog.DialogCode.Accepted:
            try:
                data = dialog.get_data()
            except ValueError as err:
                QMessageBox.warning(self, "Invalid Land Type", str(err))
                return

            cmd = UpdateLandTypeCommand(
                land_type_id=land_type.id,
                old_values={
                    'name': land_type.name,
                    'pattern': land_type.pattern,
                    'color': land_type.color,
                    'multiplier': land_type.multiplier,
                    'hidden_from_players': getattr(land_type, 'hidden_from_players', False),
                },
                new_values={
                    'name': data['name'],
                    'pattern': data['pattern'],
                    'color': data['color'],
                    'multiplier': data['multiplier'],
                    'hidden_from_players': data.get('hidden_from_players', False),
                },
            )
            self.undo_stack.push_and_execute(cmd, self.project)
            
            self._populate_list()
            self.land_type_changed.emit()

    def _confirm_delete_once(self) -> bool:
        """Show deletion warning once per panel instance."""
        if self._delete_warning_shown:
            return True

        response = QMessageBox.warning(
            self,
            "Delete Land Type",
            "Deleting a land type reassigns affected polygons to the default type.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if response == QMessageBox.StandardButton.Yes:
            self._delete_warning_shown = True
            return True
        return False
    
    def _delete_land_type(self):
        """Delete the selected land type."""
        current_item = self.list_widget.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Delete", "Please select a land type to delete")
            return
        
        land_type_id = current_item.data(Qt.ItemDataRole.UserRole)

        if land_type_id == DEFAULT_LAND_TYPE_ID:
            QMessageBox.warning(self, "Delete", "Cannot delete the default land type")
            return

        if not self._confirm_delete_once():
            return

        land_type = self.project.get_land_type(land_type_id)
        affected_polygons = {
            index: polygon.land_type_id
            for index, polygon in enumerate(self.project.polygons)
            if polygon.land_type_id == land_type_id
        }

        cmd = DeleteLandTypeCommand(land_type_id, land_type, affected_polygons)
        self.undo_stack.push_and_execute(cmd, self.project)

        self._populate_list()
        self.land_type_changed.emit()


class LineTypeListPanel(QWidget):
    """Line type list management with Add/Edit/Delete."""
    
    line_type_changed = pyqtSignal()
    
    def __init__(self, project: Project, undo_stack: Optional[UndoStack] = None):
        super().__init__()
        self.project = project
        self.undo_stack = undo_stack or UndoStack()
        self._delete_warning_shown = False
        
        self.setWindowTitle("Line Types")
        self._setup_ui()
        self._populate_list()
    
    def _setup_ui(self):
        """Set up the UI."""
        layout = QVBoxLayout()
        
        # List widget
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.add_button = QPushButton("Add")
        self.add_button.clicked.connect(self._add_line_type)
        button_layout.addWidget(self.add_button)
        
        self.edit_button = QPushButton("Edit")
        self.edit_button.clicked.connect(self._edit_line_type)
        button_layout.addWidget(self.edit_button)
        
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self._delete_line_type)
        button_layout.addWidget(self.delete_button)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
    
    def _populate_list(self):
        """Populate the list with current line types."""
        self.list_widget.clear()
        for line_type in self.project.line_types:
            item = QListWidgetItem(f"{line_type.name}  +{line_type.overhead:g}")
            item.setData(Qt.ItemDataRole.UserRole, line_type.id)
            self.list_widget.addItem(item)
    
    def _add_line_type(self):
        """Add a new line type."""
        dialog = LineTypeDialog(self.project, mode="add")
        if dialog.exec() == dialog.DialogCode.Accepted:
            try:
                data = dialog.get_data()
            except ValueError as err:
                QMessageBox.warning(self, "Invalid Line Type", str(err))
                return
            
            # Create and add new line type
            new_type = LineType(
                id=str(uuid.uuid4()),
                name=data['name'],
                pattern=data['pattern'],
                color=data['color'],
                overhead=data['overhead'],
                hidden_from_players=data.get('hidden_from_players', False),
            )
            
            # Execute add command
            cmd = AddLineTypeCommand(new_type)
            self.undo_stack.push_and_execute(cmd, self.project)
            
            self._populate_list()
            self.line_type_changed.emit()
    
    def _edit_line_type(self):
        """Edit the selected line type."""
        current_item = self.list_widget.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Edit", "Please select a line type to edit")
            return
        
        line_type_id = current_item.data(Qt.ItemDataRole.UserRole)
        line_type = self.project.get_line_type(line_type_id)
        if not line_type:
            return
        
        dialog = LineTypeDialog(self.project, mode="edit", line_type=line_type)
        if dialog.exec() == dialog.DialogCode.Accepted:
            try:
                data = dialog.get_data()
            except ValueError as err:
                QMessageBox.warning(self, "Invalid Line Type", str(err))
                return

            cmd = UpdateLineTypeCommand(
                line_type_id=line_type.id,
                old_values={
                    'name': line_type.name,
                    'pattern': line_type.pattern,
                    'color': line_type.color,
                    'overhead': line_type.overhead,
                    'hidden_from_players': getattr(line_type, 'hidden_from_players', False),
                },
                new_values={
                    'name': data['name'],
                    'pattern': data['pattern'],
                    'color': data['color'],
                    'overhead': data['overhead'],
                    'hidden_from_players': data.get('hidden_from_players', False),
                },
            )
            self.undo_stack.push_and_execute(cmd, self.project)
            
            self._populate_list()
            self.line_type_changed.emit()

    def _confirm_delete_once(self) -> bool:
        """Show deletion warning once per panel instance."""
        if self._delete_warning_shown:
            return True

        response = QMessageBox.warning(
            self,
            "Delete Line Type",
            "Deleting a line type removes all lines that use it.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if response == QMessageBox.StandardButton.Yes:
            self._delete_warning_shown = True
            return True
        return False
    
    def _delete_line_type(self):
        """Delete the selected line type."""
        current_item = self.list_widget.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Delete", "Please select a line type to delete")
            return
        
        line_type_id = current_item.data(Qt.ItemDataRole.UserRole)

        if not self._confirm_delete_once():
            return

        line_type = self.project.get_line_type(line_type_id)
        if not line_type:
            return

        deleted_lines = {
            index: line
            for index, line in enumerate(self.project.lines)
            if line.line_type_id == line_type_id
        }

        cmd = DeleteLineTypeCommand(line_type_id, line_type, deleted_lines)
        self.undo_stack.push_and_execute(cmd, self.project)

        self._populate_list()
        self.line_type_changed.emit()


class LineListPanel(QWidget):
    """Numbered line list with Delete button."""

    line_changed = pyqtSignal()  # Emits after any mutation
    line_selected = pyqtSignal(int)             # Emits row index when selection changes
    add_line_requested = pyqtSignal()           # Emits when Add button clicked
    edit_vertices_requested = pyqtSignal()  # Emits when Edit button clicked

    def __init__(self, project: Project, undo_stack: UndoStack):
        super().__init__()
        self.project = project
        self.undo_stack = undo_stack
        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout()

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._rename_selected)
        self.list_widget.itemSelectionChanged.connect(self._on_selection_changed)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.list_widget)

        self.setLayout(layout)

    def _on_selection_changed(self) -> None:
        row = self.list_widget.currentRow()
        if row >= 0:
            self.line_selected.emit(row)

    def _request_add(self) -> None:
        self.add_line_requested.emit()

    def refresh(self) -> None:
        """Repopulate list from project.lines."""
        self.list_widget.clear()
        for i, line in enumerate(self.project.lines):
            line_type = self.project.get_line_type(line.line_type_id)
            display_name = line.name if line.name else f"Line {i + 1}"
            lt_name = line_type.name if line_type else "Unknown"
            oh_str = f" +{line_type.overhead:g}" if line_type else ""
            label = f"{display_name} ({lt_name}{oh_str})"
            self.list_widget.addItem(label)

    def _edit_vertices(self) -> None:
        self.edit_vertices_requested.emit()

    def _show_context_menu(self, pos) -> None:
        if self.list_widget.itemAt(pos) is None:
            return
        menu = QMenu(self)
        menu.addAction("Rename", self._rename_selected)
        menu.addAction("Delete", self._delete_selected)
        menu.exec(self.list_widget.viewport().mapToGlobal(pos))

    def _delete_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.project.lines):
            return
        line = self.project.lines[row]
        cmd = DeleteLineCommand(row, line)
        self.undo_stack.push_and_execute(cmd, self.project)
        self.refresh()
        self.line_changed.emit()

    def _rename_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.project.lines):
            return
        line = self.project.lines[row]
        current_name = line.name if line.name else f"Line {row + 1}"
        new_name, ok = QInputDialog.getText(
            self, "Rename Line", "Name:", text=current_name
        )
        if ok and new_name.strip() != current_name:
            cmd = RenameLineCommand(row, line.name, new_name.strip())
            self.undo_stack.push_and_execute(cmd, self.project)
            self.refresh()
            self.line_changed.emit()


class WaypointListPanel(QWidget):
    """Numbered waypoint list with Delete button."""

    waypoint_changed = pyqtSignal()         # Emits after any mutation
    add_waypoint_requested = pyqtSignal()    # Emits when Add button clicked
    move_waypoint_requested = pyqtSignal()   # Emits when Move button clicked

    def __init__(self, project: Project, undo_stack: UndoStack):
        super().__init__()
        self.project = project
        self.undo_stack = undo_stack
        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout()

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._rename_selected)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.list_widget)

        self.setLayout(layout)

    def _request_add(self) -> None:
        self.add_waypoint_requested.emit()

    def _request_move(self) -> None:
        self.move_waypoint_requested.emit()

    def _show_context_menu(self, pos) -> None:
        if self.list_widget.itemAt(pos) is None:
            return
        menu = QMenu(self)
        menu.addAction("Rename", self._rename_selected)
        menu.addAction("Delete", self._delete_selected)
        menu.exec(self.list_widget.viewport().mapToGlobal(pos))

    def refresh(self) -> None:
        """Repopulate list from project.waypoints."""
        self.list_widget.clear()
        for i, wp in enumerate(self.project.waypoints):
            display_name = wp.name if wp.name else f"WP {i + 1}"
            self.list_widget.addItem(f"{display_name}  ({wp.x:.1f}, {wp.y:.1f})")

    def _delete_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.project.waypoints):
            return
        wp = self.project.waypoints[row]
        cmd = DeleteWaypointCommand(row, wp)
        self.undo_stack.push_and_execute(cmd, self.project)
        self.refresh()
        self.waypoint_changed.emit()

    def _rename_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.project.waypoints):
            return
        wp = self.project.waypoints[row]
        current_name = wp.name if wp.name else f"WP {row + 1}"
        new_name, ok = QInputDialog.getText(
            self, "Rename Waypoint", "Name:", text=current_name
        )
        if ok and new_name.strip() != current_name:
            cmd = RenameWaypointCommand(row, wp.name, new_name.strip())
            self.undo_stack.push_and_execute(cmd, self.project)
            self.refresh()
            self.waypoint_changed.emit()


_ACTIVE_BTN_STYLE = "background-color: #3a7bd5; color: white;"


class ToolsPanel(QWidget):
    """Compact panel with add/edit tool buttons for polygons, lines, and waypoints."""

    pan_requested           = pyqtSignal()
    delete_requested        = pyqtSignal()
    add_polygon_requested   = pyqtSignal()
    edit_polygon_requested  = pyqtSignal()
    add_line_requested      = pyqtSignal()
    edit_line_requested     = pyqtSignal()
    add_waypoint_requested  = pyqtSignal()
    edit_waypoint_requested = pyqtSignal()
    ruler_add_requested     = pyqtSignal()
    ruler_edit_requested    = pyqtSignal()
    add_vertice_requested    = pyqtSignal()
    remove_vertice_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._buttons: dict = {}
        self._setup_ui()
        self.set_active("pan")

    def _setup_ui(self) -> None:
        from PyQt6.QtWidgets import QGridLayout

        layout = QGridLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(4, 4, 4, 4)

        def _btn(name: str, label: str, tooltip: str) -> QPushButton:
            b = QPushButton(label)
            b.setToolTip(tooltip)
            b.setMinimumWidth(44)
            b.setMinimumHeight(40)
            font = b.font()
            font.setPointSize(14)
            b.setFont(font)
            self._buttons[name] = b
            return b

        btn_pan = _btn("pan",           "\u2934",        "Pan / No Tool  [Esc]")
        btn_del = _btn("delete",        "\u2421",        "Delete (waypoint \u2192 line \u2192 polygon)")
        btn_ap  = _btn("add_polygon",   "+\u2b1f",       "Add Polygon  [A]")
        btn_ep  = _btn("edit_polygon",  "\u270e\u2b1f",  "Edit Polygon Vertices  [E]")
        btn_al  = _btn("add_line",      "+\u254e",       "Add Line  [S]")
        btn_el  = _btn("edit_line",     "\u270e\u254e",  "Edit Line Vertices  [R]")
        btn_aw  = _btn("add_waypoint",  "+\u25ce",       "Add Waypoint  [D]")
        btn_ew  = _btn("edit_waypoint", "\u270e\u25ce",  "Move Waypoint  [T]")
        btn_ra  = _btn("ruler_add",     "+\U0001f4cf",   "Draw Ruler Line  [Y]")
        btn_re  = _btn("ruler_edit",    "\u270e\U0001f4cf", "Edit Ruler Vertices")
        btn_sub = _btn("add_vertice",    "+v",           "Add Vertex \u2014 click a polygon or line edge to insert a vertex")
        btn_crs = _btn("remove_vertice", "\u2212v",       "Remove Vertex \u2014 click a vertex to remove it")

        layout.addWidget(btn_pan, 0, 0)
        layout.addWidget(btn_del, 0, 1)
        layout.addWidget(btn_ap,  1, 0)
        layout.addWidget(btn_ep,  1, 1)
        layout.addWidget(btn_al,  2, 0)
        layout.addWidget(btn_el,  2, 1)
        layout.addWidget(btn_aw,  3, 0)
        layout.addWidget(btn_ew,  3, 1)
        layout.addWidget(btn_ra,  4, 0)
        layout.addWidget(btn_re,  4, 1)
        layout.addWidget(btn_sub, 5, 0)
        layout.addWidget(btn_crs, 5, 1)
        layout.setRowStretch(6, 1)

        btn_pan.clicked.connect(self.pan_requested.emit)
        btn_del.clicked.connect(self.delete_requested.emit)
        btn_ap.clicked.connect(self.add_polygon_requested.emit)
        btn_ep.clicked.connect(self.edit_polygon_requested.emit)
        btn_al.clicked.connect(self.add_line_requested.emit)
        btn_el.clicked.connect(self.edit_line_requested.emit)
        btn_aw.clicked.connect(self.add_waypoint_requested.emit)
        btn_ew.clicked.connect(self.edit_waypoint_requested.emit)
        btn_ra.clicked.connect(self.ruler_add_requested.emit)
        btn_re.clicked.connect(self.ruler_edit_requested.emit)
        btn_sub.clicked.connect(self.add_vertice_requested.emit)
        btn_crs.clicked.connect(self.remove_vertice_requested.emit)

        self.setLayout(layout)

    def set_active(self, name) -> None:
        """Highlight the button matching name; clear all others."""
        for btn_name, btn in self._buttons.items():
            btn.setStyleSheet(_ACTIVE_BTN_STYLE if btn_name == name else "")
