from __future__ import annotations
from enum import Enum


class PlaceholderType(Enum):
    """Represents the type of a placeholder."""
    TITLE = 'Title'  # Title.
    BODY = 'Body'  # Body.
    CENTERED_TITLE = 'CenteredTitle'  # Centered Title.
    SUBTITLE = 'Subtitle'  # Subtitle.
    DATE_AND_TIME = 'DateAndTime'  # Date and Time.
    SLIDE_NUMBER = 'SlideNumber'  # Slide Number.
    FOOTER = 'Footer'  # Footer.
    HEADER = 'Header'  # Header.
    OBJECT = 'Object'  # Object.
    CHART = 'Chart'  # Chart.
    TABLE = 'Table'  # Table.
    CLIP_ART = 'ClipArt'  # Clip Art.
    DIAGRAM = 'Diagram'  # Diagram.
    MEDIA = 'Media'  # Media.
    SLIDE_IMAGE = 'SlideImage'  # Slide Image.
    PICTURE = 'Picture'  # Picture.
