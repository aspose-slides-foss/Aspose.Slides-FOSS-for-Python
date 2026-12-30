from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .ILayoutSlide import ILayoutSlide

class ILayoutSlideCollection(ABC):
    """Represents a base class for collection of a layout slides."""
    @property
    def as_i_collection(self) -> list:
        ...

    @property
    def as_i_enumerable(self) -> Any:
        ...
    def get_by_type(self, type) -> ILayoutSlide:
        ...

    @abstractmethod
    def remove(self, value) -> None:
        """Removes a layout slide from the collection."""
        ...

    @abstractmethod
    def remove_unused(self) -> None:
        """Removes the layout slides that no slide uses."""
        ...

    def __getitem__(self, index: int) -> ILayoutSlide:
        ...

