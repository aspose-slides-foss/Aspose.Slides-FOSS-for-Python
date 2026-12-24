from __future__ import annotations
from abc import ABC, abstractmethod
from typing import overload, TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .IVideo import IVideo


class IVideoCollection(ABC):
    """Represents a collection of Video objects."""
    @property
    @abstractmethod
    def as_i_collection(self) -> list:
        ...

    @property
    @abstractmethod
    def as_i_enumerable(self) -> Any:
        ...

    @overload
    def add_video(self, video) -> IVideo:
        ...

    @overload
    def add_video(self, stream, loading_stream_behavior) -> IVideo:
        ...

    @overload
    def add_video(self, video_data) -> IVideo:
        ...

    @abstractmethod
    def add_video(self, *args, **kwargs) -> IVideo:
        ...

    @abstractmethod
    def __getitem__(self, index: int) -> IVideo:
        ...
