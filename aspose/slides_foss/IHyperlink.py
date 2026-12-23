from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .ISlide import ISlide


class IHyperlink(ABC):
    """Represents a hyperlink."""

    @property
    @abstractmethod
    def external_url(self) -> Optional[str]:
        """Specifies the external URL If this property become not null then property TargetSlide become null. Read-only ."""

    @property
    @abstractmethod
    def target_slide(self) -> Optional[ISlide]:
        """If the HyperlinkEx targets specific slide returns this slide. If the property become not null then property ExternalUrl become null. Read-only ."""

    @property
    @abstractmethod
    def target_frame(self) -> Optional[str]:
        """Returns the frame within the parent HTML frameset for the target of the parent hyperlink when one exists. Read/write ."""

    @target_frame.setter
    @abstractmethod
    def target_frame(self, value: Optional[str]) -> None:
        ...

    @property
    @abstractmethod
    def tooltip(self) -> Optional[str]:
        """Returns the string which may be surfaced in a user interface as associated with the parent hyperlink. Read/write ."""

    @tooltip.setter
    @abstractmethod
    def tooltip(self, value: Optional[str]) -> None:
        ...
