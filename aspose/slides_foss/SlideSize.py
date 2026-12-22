from __future__ import annotations
from numbers import Real
from typing import overload, TYPE_CHECKING, Any, Optional
from ._internal.strict_attributes import StrictAttributes
from .ISlideSize import ISlideSize
from .SlideOrientation import SlideOrientation
from .SlideSizeScaleType import SlideSizeScaleType
from .SlideSizeType import SlideSizeType

if TYPE_CHECKING:
    from .Presentation import Presentation
    from ._internal.pptx.presentation_part import PresentationPart

# 1 point = 12700 EMUs
_EMU_PER_POINT = 12700

# Landscape dimensions (EMUs), the p:sldSz/@type value and the
# docProps/app.xml PresentationFormat label of each preset.  WIDESCREEN has no
# ST_SlideSizeType value, so it is written without one and recognised on load
# by its dimensions together with its PresentationFormat label.
_PRESETS = {
    SlideSizeType.ON_SCREEN: (9144000, 6858000, 'screen4x3', 'On-screen Show (4:3)'),
    SlideSizeType.LETTER_PAPER: (9144000, 6858000, 'letter', 'Letter Paper (8.5x11 in)'),
    SlideSizeType.A4_PAPER: (9906000, 6858000, 'A4', 'A4 Paper (210x297 mm)'),
    SlideSizeType.SLIDE_35MM: (10287000, 6858000, '35mm', '35mm Slides'),
    SlideSizeType.OVERHEAD: (9144000, 6858000, 'overhead', 'Overhead'),
    SlideSizeType.BANNER: (7315200, 914400, 'banner', 'Banner'),
    SlideSizeType.LEDGER: (12179300, 9134475, 'ledger', 'Ledger Paper (11x17 in)'),
    SlideSizeType.A3_PAPER: (12801600, 9601200, 'A3', 'A3 Paper (297x420 mm)'),
    SlideSizeType.B4_ISO_PAPER: (10826750, 8120063, 'B4ISO', 'B4 (ISO) Paper (250x353 mm)'),
    SlideSizeType.B5_ISO_PAPER: (7169150, 5376863, 'B5ISO', 'B5 (ISO) Paper (176x250 mm)'),
    SlideSizeType.B4_JIS_PAPER: (10972800, 8229600, 'B4JIS', 'B4 (JIS) Paper (257x364 mm)'),
    SlideSizeType.B5_JIS_PAPER: (7315200, 5486400, 'B5JIS', 'B5 (JIS) Paper (182x257 mm)'),
    SlideSizeType.HAGAKI_CARD: (4572000, 2971800, 'hagakiCard', 'HagakiCard (4x6 in)'),
    SlideSizeType.ON_SCREEN_16X9: (9144000, 5143500, 'screen16x9', 'On-screen Show (16:9)'),
    SlideSizeType.ON_SCREEN_16X10: (9144000, 5715000, 'screen16x10', 'On-screen Show (16:10)'),
    SlideSizeType.WIDESCREEN: (12192000, 6858000, None, 'Widescreen'),
}
_TYPE_BY_ATTR = {attr: t for t, (_, _, attr, _) in _PRESETS.items() if attr is not None}


class SlideSize(StrictAttributes, ISlideSize):
    """Represents the size and orientation of a slide."""

    # Set by _init_internal, which Presentation calls before handing the object out.
    _presentation: Presentation

    def __init__(self) -> None:
        self._type: SlideSizeType = SlideSizeType.CUSTOM

    def _init_internal(self, presentation: Presentation) -> None:
        """
        Internal initialization.

        Args:
            presentation: The presentation whose p:sldSz this object reads and writes.
        """
        self._presentation = presentation
        self._type = self._type_from_xml()

    # ------------------------------------------------------------------ helpers

    @property
    def _part(self) -> PresentationPart:
        part = self._presentation._presentation_part
        if part is None:
            raise RuntimeError("The presentation has been disposed.")
        return part

    def _type_from_xml(self) -> SlideSizeType:
        """The preset named by p:sldSz/@type, if the stored size really is that preset."""
        cx, cy = self._part.get_slide_size()
        attr = self._part.get_slide_size_type_attr()
        slide_type = _TYPE_BY_ATTR.get(attr) if attr is not None else None
        if slide_type is None:
            label = self._presentation.document_properties.presentation_format
            if label.strip().lower() == 'widescreen':
                slide_type = SlideSizeType.WIDESCREEN
            else:
                return SlideSizeType.CUSTOM
        pw, ph = _PRESETS[slide_type][:2]
        if (cx, cy) in ((pw, ph), (ph, pw)):
            return slide_type
        return SlideSizeType.CUSTOM

    def _presentation_format_label(self) -> Optional[str]:
        """The PresentationFormat label of the current preset; None for a custom size."""
        preset = _PRESETS.get(self._type)
        return preset[3] if preset is not None else None

    def _apply(self, cx: int, cy: int, slide_type: SlideSizeType,
               scale_type: SlideSizeScaleType) -> None:
        old = self._part.get_slide_size()
        type_attr = _PRESETS[slide_type][2] if slide_type in _PRESETS else None
        self._part.set_slide_size(cx, cy, type_attr)
        self._type = slide_type
        if scale_type != SlideSizeScaleType.DO_NOT_SCALE and old != (cx, cy):
            self._presentation._scale_content_to_slide_size(
                old, (cx, cy), scale_type == SlideSizeScaleType.MAXIMIZE)

    # --------------------------------------------------------------- properties

    @property
    def size(self) -> Any:
        """Gets the slide dimensions in points."""
        from .drawing import SizeF
        cx, cy = self._part.get_slide_size()
        return SizeF(width=cx / _EMU_PER_POINT, height=cy / _EMU_PER_POINT)

    @property
    def type(self) -> SlideSizeType:
        """Gets the slide size type."""
        return self._type

    @property
    def orientation(self) -> SlideOrientation:
        """Gets or sets the slide orientation."""
        cx, cy = self._part.get_slide_size()
        return SlideOrientation.PORTRAIT if cy > cx else SlideOrientation.LANDSCAPE

    @orientation.setter
    def orientation(self, value: SlideOrientation):
        if not isinstance(value, SlideOrientation):
            raise TypeError(f"orientation must be a SlideOrientation, not {type(value).__name__}")
        if value == self.orientation:
            return
        cx, cy = self._part.get_slide_size()
        self._apply(cy, cx, self._type, SlideSizeScaleType.ENSURE_FIT)

    # ------------------------------------------------------------------ methods

    @overload
    def set_size(self, type, scale_type) -> None:
        ...

    @overload
    def set_size(self, width, height, scale_type) -> None:
        ...

    def set_size(self, *args, **kwargs) -> None:
        """
        Changes the slide size.

        Overloads:
        - set_size(type, scale_type): Use a preset size, keeping the current orientation.
        - set_size(width, height, scale_type): Use a custom size in points.
        """
        names: tuple[str, ...]
        if 'type' in kwargs or (args and isinstance(args[0], SlideSizeType)):
            names = ('type', 'scale_type')
        else:
            names = ('width', 'height', 'scale_type')
        if len(args) > len(names):
            raise TypeError(f"set_size() takes at most {len(names)} arguments ({len(args)} given)")
        values = dict(zip(names, args))
        for key, val in kwargs.items():
            if key not in names:
                raise TypeError(f"set_size() got an unexpected keyword argument '{key}'")
            if key in values:
                raise TypeError(f"set_size() got multiple values for argument '{key}'")
            values[key] = val
        missing = [n for n in names if n not in values]
        if missing:
            raise TypeError(f"set_size() missing required argument '{missing[0]}'")

        scale_type = values['scale_type']
        if not isinstance(scale_type, SlideSizeScaleType):
            raise TypeError(
                f"scale_type must be a SlideSizeScaleType, not {type(scale_type).__name__}")

        if names[0] == 'type':
            self._set_preset(values['type'], scale_type)
        else:
            self._set_custom(values['width'], values['height'], scale_type)

    def _set_preset(self, slide_type: SlideSizeType, scale_type: SlideSizeScaleType) -> None:
        if not isinstance(slide_type, SlideSizeType):
            raise TypeError(f"type must be a SlideSizeType, not {type(slide_type).__name__}")
        cx, cy = self._part.get_slide_size()
        if slide_type == SlideSizeType.CUSTOM:
            self._apply(cx, cy, slide_type, scale_type)
            return
        pw, ph = _PRESETS[slide_type][:2]
        if self.orientation == SlideOrientation.PORTRAIT:
            pw, ph = ph, pw
        self._apply(pw, ph, slide_type, scale_type)

    def _set_custom(self, width: float, height: float, scale_type: SlideSizeScaleType) -> None:
        for name, value in (('width', width), ('height', height)):
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a number, not {type(value).__name__}")
        if int(width) <= 0 or int(height) <= 0:
            raise ValueError("Slide size dimensions should be positive.")
        cx = int(round(width * _EMU_PER_POINT))
        cy = int(round(height * _EMU_PER_POINT))
        self._apply(cx, cy, SlideSizeType.CUSTOM, scale_type)
