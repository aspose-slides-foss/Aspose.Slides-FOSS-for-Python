from __future__ import annotations
from abc import ABC, abstractmethod
from typing import overload, TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .SlideOrientation import SlideOrientation
    from .SlideSizeType import SlideSizeType

class ISlideSize(ABC):
    """Represents the size and orientation of a slide."""
    @property
    @abstractmethod
    def size(self) -> Any:
        """Gets the slide dimensions in points."""
        ...

    @property
    @abstractmethod
    def type(self) -> SlideSizeType:
        """Gets the slide size type."""
        ...

    @property
    @abstractmethod
    def orientation(self) -> SlideOrientation:
        """Gets or sets the slide orientation."""
        ...

    @orientation.setter
    @abstractmethod
    def orientation(self, value: SlideOrientation):
        ...

    @overload
    def set_size(self, type, scale_type) -> None:
        ...

    @overload
    def set_size(self, width, height, scale_type) -> None:
        ...

    @abstractmethod
    def set_size(self, *args, **kwargs) -> None:
        ...
