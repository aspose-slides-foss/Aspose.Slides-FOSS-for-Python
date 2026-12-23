from __future__ import annotations
from typing import TYPE_CHECKING, Optional
from ._internal.strict_attributes import StrictAttributes
from .IHyperlinkManager import IHyperlinkManager

if TYPE_CHECKING:
    from .IHyperlink import IHyperlink
    from .IHyperlinkContainer import IHyperlinkContainer
    from .ISlide import ISlide

class HyperlinkManager(StrictAttributes, IHyperlinkManager):
    """Provide hyperlinks management (adding, removing)."""

    def __init__(self) -> None:
        self._container: Optional[IHyperlinkContainer] = None

    def _init_internal(self, container: IHyperlinkContainer) -> None:
        """
        Internal initialization.

        Args:
            container: The shape or portion format whose hyperlinks this object sets.
        """
        self._container = container

    def _set_click(self, link: IHyperlink) -> IHyperlink:
        if self._container is None:
            raise RuntimeError("HyperlinkManager is not attached to a shape or portion")
        self._container.hyperlink_click = link
        return link

    def set_external_hyperlink_click(self, url) -> IHyperlink:
        """Sets a hyperlink to an external URL, followed on a mouse click."""
        from .Hyperlink import Hyperlink
        if url is not None and not isinstance(url, str):
            raise TypeError(f"url must be a string, not {type(url).__name__}")
        return self._set_click(Hyperlink(url))

    def set_internal_hyperlink_click(self, target_slide: Optional[ISlide]) -> IHyperlink:
        """Sets a hyperlink to a slide of the same presentation, followed on a mouse click."""
        from .Hyperlink import Hyperlink
        from .Slide import Slide
        if target_slide is None:
            return self._set_click(Hyperlink._no_action_link())
        if not isinstance(target_slide, Slide):
            raise TypeError(f"target_slide must be a Slide, not {type(target_slide).__name__}")
        return self._set_click(Hyperlink(target_slide))
