"""Dialog for manually overriding distances between waypoint pairs."""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QDialogButtonBox,
    QHeaderView,
)
from PyQt6.QtCore import Qt

from tsp_mapper.core.model import Project


class OverrideDistancesDialog(QDialog):
    """Popup table for editing manual distance overrides between waypoint pairs.

    Each row is one override: (From node 1-based, To node 1-based, Distance).
    Leaving all three cells blank in a row removes any existing override for
    that pair.  A trailing blank row is always kept so the user can add more.
    """

    _COL_FROM = 0
    _COL_TO = 1
    _COL_DIST = 2
    _HEADERS = ("From Node", "To Node", "Distance")

    def __init__(self, project: Project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Override Distances")
        self.setModal(True)
        self.resize(420, 360)

        layout = QVBoxLayout(self)

        info = QLabel(
            "Enter pairs of waypoint node numbers (1-based) and the distance\n"
            "to use instead of the computed effective distance.\n"
            "Overrides are symmetric: setting From=1, To=2 also applies to 2→1."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        self._table = QTableWidget(0, 3, self)
        self._table.setHorizontalHeaderLabels(list(self._HEADERS))
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        layout.addWidget(self._table)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._populate()
        self._table.itemChanged.connect(self._on_item_changed)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _populate(self) -> None:
        """Fill the table with existing overrides + one blank trailing row."""
        self._table.blockSignals(True)
        overrides = getattr(self.project, "distance_overrides", {}) or {}
        for (i, j), dist in sorted(overrides.items()):
            self._append_row(str(i + 1), str(j + 1), f"{dist:.4g}")
        self._append_row("", "", "")  # blank sentinel row
        self._table.blockSignals(False)

    def _append_row(self, from_val: str, to_val: str, dist_val: str) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        for col, val in enumerate((from_val, to_val, dist_val)):
            item = QTableWidgetItem(val)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, col, item)

    def _row_is_empty(self, row: int) -> bool:
        for col in range(3):
            item = self._table.item(row, col)
            if item and item.text().strip():
                return False
        return True

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        """Add a new blank row when the user types in the last row."""
        last_row = self._table.rowCount() - 1
        if item.row() == last_row and not self._row_is_empty(last_row):
            self._table.blockSignals(True)
            self._append_row("", "", "")
            self._table.blockSignals(False)

    # ------------------------------------------------------------------
    # Accept / validate
    # ------------------------------------------------------------------

    def _on_accept(self) -> None:
        """Parse the table and apply valid overrides to the project."""
        n = len(self.project.waypoints)
        new_overrides: dict = {}
        errors: list[str] = []

        for row in range(self._table.rowCount()):
            if self._row_is_empty(row):
                continue

            from_text = (self._table.item(row, self._COL_FROM) or QTableWidgetItem("")).text().strip()
            to_text   = (self._table.item(row, self._COL_TO)   or QTableWidgetItem("")).text().strip()
            dist_text = (self._table.item(row, self._COL_DIST)  or QTableWidgetItem("")).text().strip()

            try:
                from_idx = int(from_text) - 1  # convert to 0-based
                to_idx   = int(to_text)   - 1
            except ValueError:
                errors.append(f"Row {row + 1}: From/To must be integers.")
                continue

            if from_idx < 0 or from_idx >= n or to_idx < 0 or to_idx >= n:
                errors.append(
                    f"Row {row + 1}: Node indices must be between 1 and {n}."
                )
                continue

            if from_idx == to_idx:
                errors.append(f"Row {row + 1}: From and To must differ.")
                continue

            try:
                dist = float(dist_text)
            except ValueError:
                errors.append(f"Row {row + 1}: Distance must be a number.")
                continue

            if dist < 0:
                errors.append(f"Row {row + 1}: Distance must be non-negative.")
                continue

            key = (min(from_idx, to_idx), max(from_idx, to_idx))
            new_overrides[key] = dist

        if errors:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, "Invalid Input",
                "Please fix the following errors:\n\n" + "\n".join(errors)
            )
            return

        self.project.distance_overrides = new_overrides
        self.accept()
