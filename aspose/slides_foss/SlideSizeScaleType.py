from __future__ import annotations
from enum import Enum

class SlideSizeScaleType(Enum):
    """Represents the scale type of slide content."""
    DO_NOT_SCALE = 'DoNotScale'  # Do not scale.
    ENSURE_FIT = 'EnsureFit'  # Scale to ensure fit.
    MAXIMIZE = 'Maximize'  # Maximize size of content.
