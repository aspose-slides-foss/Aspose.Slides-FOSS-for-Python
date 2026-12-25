from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any


class IAudio(ABC):
    """Represents an embedded audio file."""
    @property
    @abstractmethod
    def content_type(self) -> str:
        """Returns a MIME type of an audio, encoded in . Read-only ."""
        ...

    @property
    @abstractmethod
    def binary_data(self) -> list[int]:
        """Returns the copy of an audio's data. In case of large amount of data consider using of method to prevent unnecessary loading of audio's data into memory or even OutOfMemoryException. Read-only []."""
        ...

    @abstractmethod
    def get_stream(self) -> Any:
        ...
