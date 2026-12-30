from __future__ import annotations
from typing import TYPE_CHECKING, Any
from .ILayoutSlideCollection import ILayoutSlideCollection

if TYPE_CHECKING:
    from .ILayoutSlide import ILayoutSlide
    from .LayoutSlide import LayoutSlide

from ._internal.base_collection import BaseCollection
class LayoutSlideCollection(BaseCollection, ILayoutSlideCollection):
    """Represents a base class for collection of a layout slides."""

    _layouts: list[Any]

    @property
    def as_i_collection(self) -> list:
        return list(self._layouts)

    @property
    def as_i_enumerable(self) -> Any:
        return iter(self._layouts)

    def get_by_type(self, type) -> ILayoutSlide:
        for layout in self._layouts:
            if layout.layout_type == type:
                return layout
        return None

    def remove(self, value) -> None:
        """
        Removes a layout slide from the collection.

        A layout slide that is not in the collection is ignored.

        Raises:
            RuntimeError: If a slide uses the layout slide.
        """
        if any(layout is value for layout in self._layouts):
            value._presentation_ref._remove_layout_slide(value)

    def remove_unused(self) -> None:
        """Removes the layout slides of the collection that no slide uses."""
        if not self._layouts:
            return
        presentation = self._layouts[0]._presentation_ref
        used = presentation._used_layout_part_names()
        for layout in list(self._layouts):
            if layout._part_name not in used:
                presentation._remove_layout_slide(layout)



    def __getitem__(self, index: int) -> GlobalLayoutSlide:
        return self._layouts[index]

