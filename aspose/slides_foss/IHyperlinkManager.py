from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .IHyperlink import IHyperlink

class IHyperlinkManager(ABC):
    """Provide hyperlinks management (adding, removing)."""
    @abstractmethod
    def set_external_hyperlink_click(self, url) -> IHyperlink:
        ...

    @abstractmethod
    def set_internal_hyperlink_click(self, target_slide) -> IHyperlink:
        ...
