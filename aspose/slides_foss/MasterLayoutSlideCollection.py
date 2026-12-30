from __future__ import annotations
from typing import TYPE_CHECKING, Any
from .LayoutSlideCollection import LayoutSlideCollection
from .IMasterLayoutSlideCollection import IMasterLayoutSlideCollection

if TYPE_CHECKING:
    from .ILayoutSlide import ILayoutSlide

from ._internal.base_collection import BaseCollection
class MasterLayoutSlideCollection(LayoutSlideCollection, IMasterLayoutSlideCollection):
    """Represents a collections of all layout slides of defined master slide. Extends LayoutSlideCollection class with methods for adding/inserting/removing/cloning/reordering layout slides in context of the individual collections of master's layout slides."""

    def _init_internal(self, layouts: list) -> None:
        """Internal initialization with list of layout slides."""
        self._layouts = layouts

    def remove_at(self, index) -> None:
        """
        Removes the layout slide at the specified index.

        Raises:
            IndexError: If the index is negative or past the end.
            RuntimeError: If a slide uses the layout slide.
        """
        if not 0 <= index < len(self._layouts):
            raise IndexError(f"Layout slide index {index} out of range")
        self.remove(self._layouts[index])








    def __len__(self) -> int:
        return len(self._layouts)

    def __iter__(self):
        return iter(self._layouts)

