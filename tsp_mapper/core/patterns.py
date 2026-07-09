"""Pattern definitions and Qt rendering utilities for fills and strokes."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QPen, QColor

from tsp_mapper.core.model import FillPattern, StrokePattern


def fill_pattern_to_brush(pattern: FillPattern, color: QColor) -> QBrush:
    """Convert FillPattern enum to QBrush for rendering.
    
    Args:
        pattern: FillPattern enum value
        color: QColor for the pattern
        
    Returns:
        QBrush configured for the pattern and color
    """
    if pattern == FillPattern.SOLID:
        return QBrush(color, Qt.BrushStyle.SolidPattern)
    
    elif pattern == FillPattern.HATCH_H:
        return QBrush(color, Qt.BrushStyle.HorPattern)
    
    elif pattern == FillPattern.HATCH_V:
        return QBrush(color, Qt.BrushStyle.VerPattern)
    
    elif pattern == FillPattern.CROSS:
        return QBrush(color, Qt.BrushStyle.CrossPattern)
    
    elif pattern == FillPattern.HATCH_DIAG:
        # Diagonal lines (forward slash)
        return QBrush(color, Qt.BrushStyle.FDiagPattern)
    
    elif pattern == FillPattern.DOTS:
        # Dense dot pattern
        return QBrush(color, Qt.BrushStyle.Dense6Pattern)
    
    return QBrush(color, Qt.BrushStyle.SolidPattern)


def stroke_pattern_to_pen(pattern: StrokePattern, color: QColor, width: float = 1.0) -> QPen:
    """Convert StrokePattern enum to QPen for rendering.
    
    Args:
        pattern: StrokePattern enum value
        color: QColor for the stroke
        width: Line width in pixels
        
    Returns:
        QPen configured for the pattern and color
    """
    pen = QPen(color)
    pen.setWidthF(width)
    
    if pattern == StrokePattern.SOLID:
        pen.setStyle(Qt.PenStyle.SolidLine)
    
    elif pattern == StrokePattern.DASHED:
        pen.setStyle(Qt.PenStyle.DashLine)
    
    elif pattern == StrokePattern.DOTTED:
        pen.setStyle(Qt.PenStyle.DotLine)
    
    elif pattern == StrokePattern.DASH_DOT:
        pen.setStyle(Qt.PenStyle.DashDotLine)
    
    return pen
