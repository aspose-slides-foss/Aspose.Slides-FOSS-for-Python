from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .Orientation import Orientation
    from .PlaceholderSize import PlaceholderSize
    from .PlaceholderType import PlaceholderType


class IPlaceholder(ABC):
    """Represents a placeholder on a slide."""

    @property
    @abstractmethod
    def orientation(self) -> Orientation:
        """Gets the orientation of a placeholder. Read-only ."""

    @property
    @abstractmethod
    def size(self) -> PlaceholderSize:
        """Gets the size of a placeholder. Read-only ."""

    @property
    @abstractmethod
    def type(self) -> PlaceholderType:
        """Gets the type of a placeholder. Read-only ."""

    @property
    @abstractmethod
    def index(self) -> int:
        """Gets the index of a placeholder. Read-only ."""
