from __future__ import annotations
from typing import Any

import lxml.etree as ET

from .IPlaceholder import IPlaceholder
from .Orientation import Orientation
from .PlaceholderSize import PlaceholderSize
from .PlaceholderType import PlaceholderType
from ._internal.strict_attributes import StrictAttributes

# ST_PlaceholderType, ST_Direction and ST_PlaceholderSize (ECMA-376 Part 1,
# 19.7.10, 19.7.2 and 19.7.9) to the public enumerations.
_TYPES = {
    'title': PlaceholderType.TITLE,
    'body': PlaceholderType.BODY,
    'ctrTitle': PlaceholderType.CENTERED_TITLE,
    'subTitle': PlaceholderType.SUBTITLE,
    'dt': PlaceholderType.DATE_AND_TIME,
    'sldNum': PlaceholderType.SLIDE_NUMBER,
    'ftr': PlaceholderType.FOOTER,
    'hdr': PlaceholderType.HEADER,
    'obj': PlaceholderType.OBJECT,
    'chart': PlaceholderType.CHART,
    'tbl': PlaceholderType.TABLE,
    'clipArt': PlaceholderType.CLIP_ART,
    'dgm': PlaceholderType.DIAGRAM,
    'media': PlaceholderType.MEDIA,
    'sldImg': PlaceholderType.SLIDE_IMAGE,
    'pic': PlaceholderType.PICTURE,
}
_ORIENTATIONS = {'horz': Orientation.HORIZONTAL, 'vert': Orientation.VERTICAL}
_SIZES = {'full': PlaceholderSize.FULL, 'half': PlaceholderSize.HALF,
          'quarter': PlaceholderSize.QUARTER}


_TYPE_CODES = {value: code for code, value in _TYPES.items()}
_SIZE_CODES = {value: code for code, value in _SIZES.items()}


class Placeholder(StrictAttributes, IPlaceholder):
    """Represents a placeholder on a slide.

    A placeholder is read from the shape's ``p:ph`` element each time a
    property is asked for. Attributes the element does not carry take the
    schema defaults: an object placeholder, index 0, horizontal, full size.
    A value the schema does not allow reads as that default too.
    """

    _ph: ET._Element

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError('Placeholder has no public constructor; read it from shape.placeholder')

    @classmethod
    def _for_element(cls, ph: ET._Element) -> Placeholder:
        placeholder = cls.__new__(cls)
        placeholder._ph = ph
        return placeholder

    @property
    def orientation(self) -> Orientation:
        """Gets the orientation of a placeholder. Read-only ."""
        return _ORIENTATIONS.get(self._ph.get('orient', 'horz'), Orientation.HORIZONTAL)

    @property
    def size(self) -> PlaceholderSize:
        """Gets the size of a placeholder. Read-only ."""
        return _SIZES.get(self._ph.get('sz', 'full'), PlaceholderSize.FULL)

    @property
    def type(self) -> PlaceholderType:
        """Gets the type of a placeholder. Read-only ."""
        return _TYPES.get(self._ph.get('type', 'obj'), PlaceholderType.OBJECT)

    @property
    def index(self) -> int:
        """Gets the index of a placeholder. Read-only ."""
        # idx is an xsd:unsignedInt; an out-of-range integer wraps into it.
        try:
            return int(self._ph.get('idx', '0')) % 2 ** 32
        except ValueError:
            return 0

    @staticmethod
    def _write(ph: ET._Element, source: IPlaceholder) -> None:
        """Make ``ph`` describe the same placeholder as ``source``.

        The values are those ``source`` reads as, each left out when it is
        the schema default. Other attributes and the children of ``ph`` stay.
        """
        values = [
            ('type', _TYPE_CODES[source.type] if source.type != PlaceholderType.OBJECT else None),
            ('orient', 'vert' if source.orientation == Orientation.VERTICAL else None),
            ('sz', _SIZE_CODES[source.size] if source.size != PlaceholderSize.FULL else None),
            ('idx', str(source.index) if source.index else None),
            ('hasCustomPrompt', '1' if isinstance(source, Placeholder)
             and source._ph.get('hasCustomPrompt') in ('1', 'true') else None),
        ]
        # Values are read before any attribute changes, so ph may be source's own element.
        for name, _ in values:
            ph.attrib.pop(name, None)
        for name, value in values:
            if value is not None:
                ph.set(name, value)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Placeholder):
            return self._ph is other._ph
        return NotImplemented

    def __hash__(self) -> int:
        return id(self._ph)

    def __repr__(self) -> str:
        return 'Placeholder(type=%s, index=%d, orientation=%s, size=%s)' % (
            self.type.name, self.index, self.orientation.name, self.size.name)
