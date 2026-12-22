from __future__ import annotations
from enum import Enum

class SlideSizeType(Enum):
    """Represents the slide size preset."""
    ON_SCREEN = 'OnScreen'  # On screen 4x3
    LETTER_PAPER = 'LetterPaper'  # Letter
    A4_PAPER = 'A4Paper'  # A4
    SLIDE_35MM = 'Slide35mm'  # Slide 35mm
    OVERHEAD = 'Overhead'  # Overhead
    BANNER = 'Banner'  # Banner
    CUSTOM = 'Custom'  # Custom size
    LEDGER = 'Ledger'  # Ledger
    A3_PAPER = 'A3Paper'  # A3
    B4_ISO_PAPER = 'B4IsoPaper'  # B4 ISO
    B5_ISO_PAPER = 'B5IsoPaper'  # B5 ISO
    B4_JIS_PAPER = 'B4JisPaper'  # B4 JIS
    B5_JIS_PAPER = 'B5JisPaper'  # B5 JIS
    HAGAKI_CARD = 'HagakiCard'  # Hagaki card
    ON_SCREEN_16X9 = 'OnScreen16x9'  # On screen 16x9
    ON_SCREEN_16X10 = 'OnScreen16x10'  # On Screen 16x10
    WIDESCREEN = 'Widescreen'  # Widescreen
