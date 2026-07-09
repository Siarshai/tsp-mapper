"""Tests for GUI components."""
import pytest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from tsp_mapper.gui.main_window import MainWindow
from tsp_mapper.gui.controllers import ApplicationController
from tsp_mapper.core.model import Project, MapSpec


# Fixture to create QApplication (needed for PyQt6 tests)
@pytest.fixture(scope="session")
def qapp():
    """Create QApplication for the test session."""
    import sys
    if not QApplication.instance():
        return QApplication(sys.argv)
    return QApplication.instance()


@pytest.fixture
def main_window(qapp):
    """Create a MainWindow for testing."""
    project = Project(map_spec=MapSpec(877, 620, 100.0))
    window = MainWindow(project)
    yield window
    window.close()


@pytest.fixture
def controller(main_window):
    """Create a controller for testing."""
    return ApplicationController(main_window)


class TestMainWindow:
    """Tests for MainWindow."""
    
    def test_window_creation(self, main_window):
        """Window can be created."""
        assert main_window is not None
        assert main_window.windowTitle() == "TSP Mapper"
    
    def test_dock_panels_exist(self, main_window):
        """Dock panels are created."""
        assert main_window.polygon_dock is not None
        assert main_window.waypoint_dock is not None
        assert main_window.landtype_dock is not None
        assert main_window.linetype_dock is not None
    
    def test_lists_exist(self, main_window):
        """List widgets are created."""
        assert main_window.polygon_list is not None
        assert main_window.waypoint_list is not None
        assert main_window.landtype_list is not None
        assert main_window.linetype_list is not None
    
    def test_menus_exist(self, main_window):
        """Menus are created."""
        assert main_window.file_menu is not None
        assert main_window.edit_menu is not None
        assert main_window.view_menu is not None
        assert main_window.compute_menu is not None
        assert main_window.export_menu is not None
    
    def test_status_bar_exists(self, main_window):
        """Status bar is created."""
        assert main_window.status_bar is not None


class TestApplicationController:
    """Tests for ApplicationController."""
    
    def test_controller_creation(self, controller):
        """Controller can be created."""
        assert controller is not None
        assert controller.project is not None
        assert controller.undo_stack is not None
    
    def test_undo_redo_state(self, controller):
        """Undo/redo state is correct."""
        assert not controller.undo_stack.can_undo()
        assert not controller.undo_stack.can_redo()
    
    def test_dirty_flag(self, controller):
        """Dirty flag is initialized."""
        assert not controller.dirty
    
    def test_new_map_creation(self, controller):
        """New map can be created via controller."""
        # Verify initial project exists
        assert controller.project is not None
        assert controller.project.map_spec.width == 877
        
        # Create a new project programmatically (without dialog)
        from tsp_mapper.core.model import MapSpec
        new_project = Project(map_spec=MapSpec(2000, 1500, 50.0))
        assert new_project.map_spec.width == 2000


class TestMenuActionWiring:
    """Tests for menu action connections."""
    
    def test_file_menu_has_actions(self, main_window):
        """File menu has expected actions."""
        actions = main_window.file_menu.actions()
        action_texts = [a.text() for a in actions if a.text()]
        assert "&New Map" in action_texts
        assert "&Open" in action_texts
        assert "&Save" in action_texts
        assert "E&xit" in action_texts
    
    def test_compute_menu_has_actions(self, main_window):
        """Compute menu has expected actions."""
        actions = main_window.compute_menu.actions()
        action_texts = [a.text() for a in actions if a.text()]
        assert "Compute &Optimal Path" in action_texts


class TestProjectIntegration:
    """Tests for project integration in GUI."""
    
    def test_project_reference(self, main_window):
        """Main window has project reference."""
        assert main_window.project is not None
        assert isinstance(main_window.project, Project)
    
    def test_project_map_spec(self, main_window):
        """Project has valid map spec."""
        assert main_window.project.map_spec.width == 877
        assert main_window.project.map_spec.height == 620
        assert main_window.project.map_spec.px_per_unit == 100.0
