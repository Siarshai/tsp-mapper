"""Line type creation and editing dialog."""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QColorDialog, QCheckBox
)
from PyQt6.QtGui import QColor

from tsp_mapper.core.model import Project, LineType, StrokePattern


class LineTypeDialog(QDialog):
    """Dialog for adding or editing a line type."""
    
    def __init__(self, project: Project, mode: str = "add", line_type: LineType = None):
        super().__init__()
        self.project = project
        self.mode = mode
        self.line_type = line_type
        self.current_color = None
        
        self.setWindowTitle(f"{'Add' if mode == 'add' else 'Edit'} Line Type")
        self.setModal(True)
        self.setMinimumWidth(400)
        
        self._setup_ui()
        
        if mode == "edit" and line_type:
            self._load_data()
    
    def _setup_ui(self):
        """Set up the dialog UI."""
        layout = QVBoxLayout()
        
        # Name field
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Name:"))
        self.name_input = QLineEdit()
        name_layout.addWidget(self.name_input)
        layout.addLayout(name_layout)
        
        # Pattern picker
        pattern_layout = QHBoxLayout()
        pattern_layout.addWidget(QLabel("Pattern:"))
        self.pattern_combo = QComboBox()
        for pattern in StrokePattern:
            self.pattern_combo.addItem(pattern.value, pattern)
        pattern_layout.addWidget(self.pattern_combo)
        layout.addLayout(pattern_layout)
        
        # Color picker
        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("Color:"))
        self.color_button = QPushButton("Choose Color")
        self.color_button.clicked.connect(self._pick_color)
        self.current_color = QColor(0, 0, 0, 255)
        self._update_color_display()
        color_layout.addWidget(self.color_button)
        layout.addLayout(color_layout)
        
        # Overhead field
        overhead_layout = QHBoxLayout()
        overhead_layout.addWidget(QLabel("Overhead per crossing:"))
        self.overhead_input = QLineEdit()
        self.overhead_input.setText("1.0")
        self.overhead_input.setPlaceholderText("e.g., 1.5")
        overhead_layout.addWidget(self.overhead_input)
        layout.addLayout(overhead_layout)

        # Hidden from players checkbox
        self.hidden_checkbox = QCheckBox("Hidden from players")
        self.hidden_checkbox.setToolTip(
            "Hidden line types are invisible on player maps but\n"
            "still add their crossing overhead to route distances."
        )
        layout.addWidget(self.hidden_checkbox)
        
        # Buttons
        button_layout = QHBoxLayout()
        ok_button = QPushButton("OK")
        cancel_button = QPushButton("Cancel")
        ok_button.clicked.connect(self.accept)
        cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(ok_button)
        button_layout.addWidget(cancel_button)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def _pick_color(self):
        """Open color picker dialog."""
        color = QColorDialog.getColor(self.current_color, self, "Choose Color")
        if color.isValid():
            self.current_color = color
            self._update_color_display()
    
    def _update_color_display(self):
        """Update color button display."""
        if self.current_color:
            style = f"background-color: rgb({self.current_color.red()}, {self.current_color.green()}, {self.current_color.blue()})"
            self.color_button.setStyleSheet(style)
    
    def _load_data(self):
        """Load existing line type data into form."""
        if not self.line_type:
            return
        
        self.name_input.setText(self.line_type.name)
        self.overhead_input.setText(str(self.line_type.overhead))
        self.hidden_checkbox.setChecked(getattr(self.line_type, 'hidden_from_players', False))
        
        # Set pattern
        for i in range(self.pattern_combo.count()):
            if self.pattern_combo.itemData(i) == self.line_type.pattern:
                self.pattern_combo.setCurrentIndex(i)
                break
        
        # Set color
        r, g, b, a = self.line_type.color
        self.current_color = QColor(r, g, b, a)
        self._update_color_display()
    
    def get_data(self) -> dict:
        """Get the entered data as a dictionary.
        
        Returns:
            Dictionary with keys: name, pattern, color, overhead
            
        Raises:
            ValueError: If validation fails
        """
        name = self.name_input.text().strip()
        if not name:
            raise ValueError("Name cannot be empty")
        
        pattern = self.pattern_combo.currentData()
        
        color = (
            self.current_color.red(),
            self.current_color.green(),
            self.current_color.blue(),
            self.current_color.alpha()
        )
        
        try:
            overhead = float(self.overhead_input.text())
            if overhead <= 0:
                raise ValueError("Overhead must be positive")
        except ValueError as e:
            raise ValueError(f"Invalid overhead: {e}")
        
        return {
            'name': name,
            'pattern': pattern,
            'color': color,
            'overhead': overhead,
            'hidden_from_players': self.hidden_checkbox.isChecked(),
        }
