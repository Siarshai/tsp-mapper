"""Dialog for configuring the Shortest Path for Gathering Points modes."""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox,
    QTableWidget, QTableWidgetItem, QDialogButtonBox, QHeaderView,
)
from PyQt6.QtCore import Qt

from tsp_mapper.core.model import Project

_DEFAULT_POINTS = 100.0


class GatherPointsDialog(QDialog):
    """Configure threshold and per-waypoint point values for gather modes."""

    _COL_WP = 0
    _COL_PTS = 1
    _HEADERS = ("Waypoint", "Points")

    def __init__(self, project: Project, parent=None) -> None:
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Configure Points Gathering")
        self.setModal(True)
        self.resize(440, 420)

        layout = QVBoxLayout(self)

        # --- Threshold row ---
        threshold_row = QHBoxLayout()
        threshold_row.addWidget(QLabel("Points threshold:"))
        self._threshold_spin = QDoubleSpinBox()
        self._threshold_spin.setDecimals(2)
        self._threshold_spin.setRange(0.0, 1_000_000.0)
        self._threshold_spin.setSingleStep(50.0)
        self._threshold_spin.setValue(project.tsp.gather_threshold)
        threshold_row.addWidget(self._threshold_spin)
        threshold_row.addStretch()
        layout.addLayout(threshold_row)

        # --- Waypoint points table ---
        layout.addWidget(QLabel("Points per waypoint (default 100):"))
        self._table = QTableWidget(0, 2, self)
        self._table.setHorizontalHeaderLabels(list(self._HEADERS))
        self._table.horizontalHeader().setSectionResizeMode(
            self._COL_WP, QHeaderView.ResizeMode.Stretch
        )
        self._table.horizontalHeader().setSectionResizeMode(
            self._COL_PTS, QHeaderView.ResizeMode.ResizeToContents
        )
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self._table)

        # --- Buttons ---
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._populate()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _wp_label(self, index: int) -> str:
        wp = self.project.waypoints[index]
        return wp.name if wp.name else f"W{index + 1}"

    def _populate(self) -> None:
        self._table.blockSignals(True)
        self._table.setRowCount(0)
        wp_points = self.project.tsp.waypoint_points or {}
        for i, _ in enumerate(self.project.waypoints):
            row = self._table.rowCount()
            self._table.insertRow(row)

            # Waypoint name column (read-only)
            name_item = QTableWidgetItem(self._wp_label(i))
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, self._COL_WP, name_item)

            # Points column
            pts_val = wp_points.get(i, _DEFAULT_POINTS)
            pts_item = QTableWidgetItem(f"{pts_val:.4g}")
            pts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, self._COL_PTS, pts_item)

        self._table.blockSignals(False)

    # ------------------------------------------------------------------
    # Accept
    # ------------------------------------------------------------------

    def _on_accept(self) -> None:
        errors: list[str] = []
        new_points: dict[int, float] = {}

        for row in range(self._table.rowCount()):
            pts_item = self._table.item(row, self._COL_PTS)
            text = pts_item.text().strip() if pts_item else ""
            try:
                val = float(text)
            except ValueError:
                errors.append(f"Row {row + 1}: Points must be a number.")
                continue
            new_points[row] = val

        if errors:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, "Invalid Input",
                "Please fix the following errors:\n\n" + "\n".join(errors),
            )
            return

        self.project.tsp.gather_threshold = self._threshold_spin.value()
        self.project.tsp.waypoint_points = new_points
        self.accept()
