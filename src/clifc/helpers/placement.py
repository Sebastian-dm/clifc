from typing import Optional, Tuple

from ifcopenshell.util import placement as ifc_placement
from ifcopenshell.util import unit as ifc_unit


def length_unit_scale(model) -> float:
    """Metres per model length unit (1.0 for a metre model, 0.001 for millimetres)."""
    try:
        return float(ifc_unit.calculate_unit_scale(model))
    except (RuntimeError, ValueError, AttributeError):
        return 1.0


def placement_world_xy(obj, unit_scale: float = 1.0) -> Optional[Tuple[float, float]]:
    """World XY of an object's placement origin in metres, or None when it has no placement."""
    if getattr(obj, "ObjectPlacement", None) is None:
        return None
    try:
        matrix = ifc_placement.get_local_placement(obj.ObjectPlacement)
    except (RuntimeError, ValueError, AttributeError, IndexError):
        return None
    return float(matrix[0][3]) * unit_scale, float(matrix[1][3]) * unit_scale
