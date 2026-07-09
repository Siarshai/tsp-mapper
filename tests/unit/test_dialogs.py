"""Tests for dialog components (land types, line types, patterns)."""

import pytest
import uuid
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import Qt
from unittest.mock import MagicMock, patch

from tsp_mapper.core.model import Project, MapSpec, LandType, LineType, FillPattern, StrokePattern
from tsp_mapper.gui.dialogs.land_type import LandTypeDialog
from tsp_mapper.gui.dialogs.line_type import LineTypeDialog


@pytest.fixture
def project():
    """Create a project with sample types."""
    spec = MapSpec(width=800, height=600, px_per_unit=100.0)
    proj = Project(map_spec=spec)
    
    # Add a default land type
    lt = LandType(
        id=str(uuid.uuid4()),
        name="Forest",
        color=(34, 139, 34, 255),
        pattern=FillPattern.HATCH_H,
        multiplier=0.5
    )
    proj.land_types.append(lt)
    
    # Add a default line type
    line_t = LineType(
        id=str(uuid.uuid4()),
        name="Road",
        color=(255, 0, 0, 255),
        pattern=StrokePattern.SOLID,
        overhead=1.5
    )
    proj.line_types.append(line_t)
    
    return proj


class TestLandTypeDialog:
    """Tests for land type creation and editing dialog."""
    
    def test_dialog_creation(self, qapp, project):
        """Land type dialog can be created."""
        dialog = LandTypeDialog(project, mode="add")
        assert dialog is not None
        dialog.close()
    
    def test_dialog_add_mode_fields(self, qapp, project):
        """Add mode dialog has all required fields."""
        dialog = LandTypeDialog(project, mode="add")
        assert hasattr(dialog, 'name_input')
        assert hasattr(dialog, 'pattern_combo')
        assert hasattr(dialog, 'color_button')
        assert hasattr(dialog, 'multiplier_input')
        dialog.close()
    
    def test_dialog_edit_mode_fields(self, qapp, project):
        """Edit mode dialog has all required fields."""
        land_type = project.land_types[0]
        dialog = LandTypeDialog(project, mode="edit", land_type=land_type)
        assert hasattr(dialog, 'name_input')
        assert hasattr(dialog, 'pattern_combo')
        assert hasattr(dialog, 'color_button')
        assert hasattr(dialog, 'multiplier_input')
        dialog.close()
    
    def test_add_new_land_type(self, qapp, project):
        """Can add a new land type with valid data."""
        dialog = LandTypeDialog(project, mode="add")
        
        # Set fields
        dialog.name_input.setText("Grassland")
        dialog.multiplier_input.setText("0.8")
        dialog.pattern_combo.setCurrentIndex(0)  # SOLID
        
        # Accept dialog
        result = dialog.get_data()
        assert result is not None
        assert result['name'] == "Grassland"
        assert result['multiplier'] == 0.8
        assert result['pattern'] == FillPattern.SOLID
        
        dialog.close()
    
    def test_edit_land_type(self, qapp, project):
        """Can edit an existing land type."""
        land_type = project.land_types[0]
        dialog = LandTypeDialog(project, mode="edit", land_type=land_type)
        
        # Check initial values are loaded
        assert dialog.name_input.text() == land_type.name
        assert dialog.multiplier_input.text() == str(land_type.multiplier)
        
        # Modify
        dialog.name_input.setText("Modified Forest")
        dialog.multiplier_input.setText("0.6")
        
        result = dialog.get_data()
        assert result['name'] == "Modified Forest"
        assert result['multiplier'] == 0.6
        
        dialog.close()
    
    def test_multiplier_validation(self, qapp, project):
        """Multiplier must be a valid positive float."""
        dialog = LandTypeDialog(project, mode="add")
        dialog.name_input.setText("Valid")
        
        # Test invalid multiplier
        dialog.multiplier_input.setText("invalid")
        with pytest.raises(ValueError):
            dialog.get_data()
        
        # Test negative multiplier
        dialog.multiplier_input.setText("-0.5")
        with pytest.raises(ValueError):
            dialog.get_data()
        
        # Test valid multiplier
        dialog.multiplier_input.setText("0.75")
        result = dialog.get_data()
        assert result['multiplier'] == 0.75
        
        dialog.close()
    
    def test_name_required(self, qapp, project):
        """Land type name cannot be empty."""
        dialog = LandTypeDialog(project, mode="add")
        dialog.name_input.setText("")
        dialog.multiplier_input.setText("1.0")
        
        with pytest.raises(ValueError):
            dialog.get_data()
        
        dialog.close()
    
    def test_pattern_picker_shows_all_patterns(self, qapp, project):
        """Pattern picker includes all FillPattern values."""
        dialog = LandTypeDialog(project, mode="add")
        combo = dialog.pattern_combo
        
        # Check that all patterns are available
        assert combo.count() >= 6  # At least 6 patterns
        dialog.close()
    
    def test_color_picker_integration(self, qapp, project):
        """Color picker can be opened and color extracted."""
        dialog = LandTypeDialog(project, mode="add")
        dialog.name_input.setText("Test")
        dialog.multiplier_input.setText("1.0")
        
        # Mock the color dialog
        with patch('PyQt6.QtWidgets.QColorDialog.getColor') as mock_color:
            mock_color.return_value = QColor(255, 0, 0, 255)
            dialog.color_button.click()
        
        result = dialog.get_data()
        assert result['color'] is not None
        
        dialog.close()


class TestLineTypeDialog:
    """Tests for line type creation and editing dialog."""
    
    def test_dialog_creation(self, qapp, project):
        """Line type dialog can be created."""
        dialog = LineTypeDialog(project, mode="add")
        assert dialog is not None
        dialog.close()
    
    def test_dialog_add_mode_fields(self, qapp, project):
        """Add mode dialog has all required fields."""
        dialog = LineTypeDialog(project, mode="add")
        assert hasattr(dialog, 'name_input')
        assert hasattr(dialog, 'pattern_combo')
        assert hasattr(dialog, 'color_button')
        assert hasattr(dialog, 'overhead_input')
        dialog.close()
    
    def test_dialog_edit_mode_fields(self, qapp, project):
        """Edit mode dialog has all required fields."""
        line_type = project.line_types[0]
        dialog = LineTypeDialog(project, mode="edit", line_type=line_type)
        assert hasattr(dialog, 'name_input')
        assert hasattr(dialog, 'pattern_combo')
        assert hasattr(dialog, 'color_button')
        assert hasattr(dialog, 'overhead_input')
        dialog.close()
    
    def test_add_new_line_type(self, qapp, project):
        """Can add a new line type with valid data."""
        dialog = LineTypeDialog(project, mode="add")
        
        # Set fields
        dialog.name_input.setText("Trail")
        dialog.overhead_input.setText("0.5")
        dialog.pattern_combo.setCurrentIndex(0)  # SOLID
        
        # Accept dialog
        result = dialog.get_data()
        assert result is not None
        assert result['name'] == "Trail"
        assert result['overhead'] == 0.5
        assert result['pattern'] == StrokePattern.SOLID
        
        dialog.close()
    
    def test_edit_line_type(self, qapp, project):
        """Can edit an existing line type."""
        line_type = project.line_types[0]
        dialog = LineTypeDialog(project, mode="edit", line_type=line_type)
        
        # Check initial values are loaded
        assert dialog.name_input.text() == line_type.name
        assert dialog.overhead_input.text() == str(line_type.overhead)
        
        # Modify
        dialog.name_input.setText("Modified Road")
        dialog.overhead_input.setText("2.0")
        
        result = dialog.get_data()
        assert result['name'] == "Modified Road"
        assert result['overhead'] == 2.0
        
        dialog.close()
    
    def test_overhead_validation(self, qapp, project):
        """Overhead must be a valid positive float."""
        dialog = LineTypeDialog(project, mode="add")
        dialog.name_input.setText("Valid")
        
        # Test invalid overhead
        dialog.overhead_input.setText("invalid")
        with pytest.raises(ValueError):
            dialog.get_data()
        
        # Test negative overhead
        dialog.overhead_input.setText("-1.0")
        with pytest.raises(ValueError):
            dialog.get_data()
        
        # Test valid overhead
        dialog.overhead_input.setText("1.5")
        result = dialog.get_data()
        assert result['overhead'] == 1.5
        
        dialog.close()
    
    def test_pattern_picker_shows_all_patterns(self, qapp, project):
        """Pattern picker includes all StrokePattern values."""
        dialog = LineTypeDialog(project, mode="add")
        combo = dialog.pattern_combo
        
        # Check that all patterns are available
        assert combo.count() >= 4  # At least 4 stroke patterns
        dialog.close()
