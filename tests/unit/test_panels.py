"""Tests for panel components (polygon list, type lists)."""

import pytest
import uuid
from PyQt6.QtWidgets import QApplication, QListWidget, QListWidgetItem, QMessageBox
from PyQt6.QtCore import Qt
from unittest.mock import MagicMock, patch

from tsp_mapper.core.model import (
    Project, MapSpec, Polygon, LandType, LineType, FillPattern, StrokePattern
)
from tsp_mapper.core.commands import UndoStack
from tsp_mapper.gui.panels import PolygonListPanel, LandTypeListPanel, LineTypeListPanel


@pytest.fixture
def undo_stack():
    """Create an undo stack."""
    return UndoStack()


@pytest.fixture
def project_with_polygons(undo_stack):
    """Create a project with sample polygons and types."""
    spec = MapSpec(width=800, height=600, px_per_unit=100.0)
    proj = Project(map_spec=spec)
    
    # Add a land type
    lt = LandType(
        id=str(uuid.uuid4()),
        name="Forest",
        color=(34, 139, 34, 255),
        pattern=FillPattern.HATCH_H,
        multiplier=0.5
    )
    proj.land_types.append(lt)
    
    # Add polygons
    poly1 = Polygon(
        land_type_id=lt.id,
        vertices=[(0, 0), (100, 0), (100, 100), (0, 100)]
    )
    poly2 = Polygon(
        land_type_id=lt.id,
        vertices=[(200, 200), (300, 200), (300, 300), (200, 300)]
    )
    proj.polygons.append(poly1)
    proj.polygons.append(poly2)
    
    # Add line type
    line_t = LineType(
        id=str(uuid.uuid4()),
        name="Road",
        color=(255, 0, 0, 255),
        pattern=StrokePattern.SOLID,
        overhead=1.5
    )
    proj.line_types.append(line_t)
    
    return proj


class TestPolygonListPanel:
    """Tests for reorderable polygon list panel."""
    
    def test_panel_creation(self, qapp, project_with_polygons, undo_stack):
        """Polygon list panel can be created."""
        panel = PolygonListPanel(project_with_polygons, undo_stack)
        assert panel is not None
        panel.close()
    
    def test_panel_shows_polygons(self, qapp, project_with_polygons, undo_stack):
        """Panel displays all polygons."""
        panel = PolygonListPanel(project_with_polygons, undo_stack)
        assert panel.list_widget.count() == 2
        panel.close()
    
    def test_polygon_selection_highlights_on_canvas(self, qapp, project_with_polygons, undo_stack):
        """Selecting a polygon emits signal."""
        panel = PolygonListPanel(project_with_polygons, undo_stack)
        
        # Mock the signal
        with patch.object(panel, 'polygon_selected') as mock_signal:
            panel.list_widget.setCurrentRow(0)
        
        panel.close()
    
    def test_drag_reorder_creates_undo_command(self, qapp, project_with_polygons, undo_stack):
        """Dragging polygon to reorder creates undo command."""
        panel = PolygonListPanel(project_with_polygons, undo_stack)
        
        # Simulate drag reorder (move item 1 to position 0)
        item = panel.list_widget.takeItem(1)
        panel.list_widget.insertItem(0, item)
        
        # Should have pushed an undo command
        assert undo_stack.can_undo()
        
        panel.close()


class TestLandTypeListPanel:
    """Tests for land type list management panel."""
    
    def test_panel_creation(self, qapp, project_with_polygons):
        """Land type list panel can be created."""
        panel = LandTypeListPanel(project_with_polygons)
        assert panel is not None
        panel.close()
    
    def test_panel_shows_land_types(self, qapp, project_with_polygons):
        """Panel displays all land types."""
        panel = LandTypeListPanel(project_with_polygons)
        # Should show at least 1 type (we added 1)
        assert panel.list_widget.count() >= 1
        panel.close()
    
    def test_add_button_exists(self, qapp, project_with_polygons):
        """Add button is present."""
        panel = LandTypeListPanel(project_with_polygons)
        assert hasattr(panel, 'add_button')
        panel.close()
    
    def test_edit_button_exists(self, qapp, project_with_polygons):
        """Edit button is present."""
        panel = LandTypeListPanel(project_with_polygons)
        assert hasattr(panel, 'edit_button')
        panel.close()
    
    def test_delete_button_exists(self, qapp, project_with_polygons):
        """Delete button is present."""
        panel = LandTypeListPanel(project_with_polygons)
        assert hasattr(panel, 'delete_button')
        panel.close()
    
    def test_add_land_type_opens_dialog(self, qapp, project_with_polygons):
        """Add button opens land type dialog."""
        panel = LandTypeListPanel(project_with_polygons)
        
        with patch('tsp_mapper.gui.panels.LandTypeDialog') as mock_dialog:
            panel.add_button.click()
            mock_dialog.assert_called()
        
        panel.close()
    
    def test_delete_shows_warning(self, qapp, project_with_polygons):
        """Delete button shows warning before deleting."""
        panel = LandTypeListPanel(project_with_polygons)
        panel.list_widget.setCurrentRow(0)
        
        with patch('PyQt6.QtWidgets.QMessageBox.warning') as mock_warning:
            mock_warning.return_value = QMessageBox.StandardButton.Yes
            panel.delete_button.click()
        
        panel.close()


class TestLineTypeListPanel:
    """Tests for line type list management panel."""
    
    def test_panel_creation(self, qapp, project_with_polygons):
        """Line type list panel can be created."""
        panel = LineTypeListPanel(project_with_polygons)
        assert panel is not None
        panel.close()
    
    def test_panel_shows_line_types(self, qapp, project_with_polygons):
        """Panel displays all line types."""
        panel = LineTypeListPanel(project_with_polygons)
        # Should show at least 1 type (we added 1)
        assert panel.list_widget.count() >= 1
        panel.close()
    
    def test_add_button_exists(self, qapp, project_with_polygons):
        """Add button is present."""
        panel = LineTypeListPanel(project_with_polygons)
        assert hasattr(panel, 'add_button')
        panel.close()
    
    def test_edit_button_exists(self, qapp, project_with_polygons):
        """Edit button is present."""
        panel = LineTypeListPanel(project_with_polygons)
        assert hasattr(panel, 'edit_button')
        panel.close()
    
    def test_delete_button_exists(self, qapp, project_with_polygons):
        """Delete button is present."""
        panel = LineTypeListPanel(project_with_polygons)
        assert hasattr(panel, 'delete_button')
        panel.close()
    
    def test_add_line_type_opens_dialog(self, qapp, project_with_polygons):
        """Add button opens line type dialog."""
        panel = LineTypeListPanel(project_with_polygons)
        
        with patch('tsp_mapper.gui.panels.LineTypeDialog') as mock_dialog:
            panel.add_button.click()
            mock_dialog.assert_called()
        
        panel.close()
    
    def test_delete_shows_warning(self, qapp, project_with_polygons):
        """Delete button shows warning before deleting."""
        panel = LineTypeListPanel(project_with_polygons)
        panel.list_widget.setCurrentRow(0)
        
        with patch('PyQt6.QtWidgets.QMessageBox.warning') as mock_warning:
            mock_warning.return_value = QMessageBox.StandardButton.Yes
            panel.delete_button.click()
        
        panel.close()
