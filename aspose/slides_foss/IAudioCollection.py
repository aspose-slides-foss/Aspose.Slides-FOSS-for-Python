from __future__ import annotations
from abc import ABC, abstractmethod
from typing import overload, TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .IAudio import IAudio


class IAudioCollection(ABC):
    """Represents a collection of embedded audio files."""
    @property
    @abstractmethod
    def as_i_collection(self) -> list:
        ...

    @property
    @abstractmethod
    def as_i_enumerable(self) -> Any:
        ...

    @overload
    def add_audio(self, audio) -> IAudio:
        ...

    @overload
    def add_audio(self, stream) -> IAudio:
        ...

    @overload
    def add_audio(self, stream, loading_stream_behavior) -> IAudio:
        ...

    @overload
    def add_audio(self, audio_data) -> IAudio:
        ...

    @abstractmethod
    def add_audio(self, *args, **kwargs) -> IAudio:
        ...

    @abstractmethod
    def __getitem__(self, index: int) -> IAudio:
        ...
