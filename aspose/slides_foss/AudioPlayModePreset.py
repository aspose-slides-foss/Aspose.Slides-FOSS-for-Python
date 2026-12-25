from __future__ import annotations
from enum import Enum


class AudioPlayModePreset(Enum):
    """Constants which define how a sound is played."""
    MIXED = 'Mixed'
    AUTO = 'Auto'  # Play automatically.
    ON_CLICK = 'OnClick'  # Play only when the icon is clicked on.
    ALL_SLIDES = 'AllSlides'  # Play on all slides. Please use property instead. This element is out of date since PowerPoint 2013.
    IN_CLICK_SEQUENCE = 'InClickSequence'  # Play automatically with a click.
